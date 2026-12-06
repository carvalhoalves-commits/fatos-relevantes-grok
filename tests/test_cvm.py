import io
import zipfile
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from fatos_relevantes_grok.cvm import (
    CATEGORIA_FATO_RELEVANTE,
    baixar_ipe,
    carregar_fatos,
    filtrar,
    ler_ipe_csv,
    url_zip,
)
from fatos_relevantes_grok.http import DownloadError

FIXTURE = Path(__file__).parent / "fixtures" / "ipe_ficticio.csv"


class _Resposta:
    def __init__(self, corpo: bytes, status: int = 200) -> None:
        self._corpo = corpo
        self.status = status

    def read(self) -> bytes:
        return self._corpo

    def getcode(self) -> int:
        return self.status

    def __enter__(self) -> "_Resposta":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_url_e_parse_filtro() -> None:
    assert url_zip(2026).endswith("/ipe_cia_aberta_2026.zip")
    registros = ler_ipe_csv(FIXTURE)
    assert len(registros) == 5
    fatos = filtrar(registros, de=date(2026, 3, 1), ate=date(2026, 4, 30))
    assert len(fatos) == 3
    assert all(f.categoria == CATEGORIA_FATO_RELEVANTE for f in fatos)
    aurora = filtrar(
        registros, de=date(2026, 1, 1), ate=date(2026, 12, 31), cnpj="12345678000190"
    )
    assert len(aurora) == 2
    horizonte = filtrar(
        registros, de=date(2026, 3, 1), ate=date(2026, 3, 31), nome="horizonte"
    )
    assert len(horizonte) == 1
    assert "Aquisicao" in horizonte[0].assunto


def test_carregar_de_arquivo() -> None:
    fatos = carregar_fatos(
        arquivo=FIXTURE, de=date(2026, 3, 1), ate=date(2026, 4, 30), nome="Aurora"
    )
    assert [f.assunto for f in fatos] == [
        "Pagamento de Juros sobre Capital Proprio (JCP)",
        "Projecoes para o exercicio de 2026",
    ]


def test_baixar_ipe_com_opener_falso(tmp_path: Path) -> None:
    csv_bytes = FIXTURE.read_bytes()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("ipe_cia_aberta_2026.csv", csv_bytes)
    zip_bytes = buf.getvalue()

    def opener(req: Any, timeout: float) -> _Resposta:
        assert "ipe_cia_aberta_2026.zip" in req.full_url
        return _Resposta(zip_bytes)

    caminho = baixar_ipe(2026, cache_dir=tmp_path, opener=opener, retries=1)
    assert caminho.is_file()
    fatos = filtrar(ler_ipe_csv(caminho), de=date(2026, 3, 1), ate=date(2026, 3, 31))
    assert len(fatos) == 2
    # cache hit: opener não deve ser chamado de novo
    def opener_falha(req: Any, timeout: float) -> _Resposta:
        raise AssertionError("não deveria baixar de novo")

    caminho2 = baixar_ipe(2026, cache_dir=tmp_path, opener=opener_falha, retries=1)
    assert caminho2 == caminho


def test_apenas_cache_sem_arquivo(tmp_path: Path) -> None:
    with pytest.raises(DownloadError, match="cache"):
        carregar_fatos(
            de=date(2026, 1, 1),
            ate=date(2026, 1, 31),
            cache_dir=tmp_path,
            apenas_cache=True,
        )

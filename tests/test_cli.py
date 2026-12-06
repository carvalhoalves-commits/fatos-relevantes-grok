import json
from pathlib import Path

import pytest

from fatos_relevantes_grok.cli import main

FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "ipe-ficticio.csv"


def test_cli_offline_markdown(capsys: pytest.CaptureFixture[str]) -> None:
    codigo = main(
        [
            "resumir",
            "--offline",
            "--sem-documento",
            "--arquivo",
            str(FIXTURE),
            "--de",
            "2026-03-01",
            "--ate",
            "2026-04-30",
            "--empresa",
            "Aurora",
            "--markdown",
        ]
    )
    assert codigo == 0
    saida = capsys.readouterr().out
    assert "AURORA" in saida
    assert "dividendos/JCP" in saida
    assert "não é recomendação de investimento" in saida.lower() or "Não é recomendação" in saida or "não é recomendação" in saida


def test_cli_apenas_json(capsys: pytest.CaptureFixture[str]) -> None:
    codigo = main(
        [
            "resumir",
            "--offline",
            "--sem-documento",
            "--arquivo",
            str(FIXTURE),
            "--de",
            "2026-03-01",
            "--ate",
            "2026-03-31",
            "--cnpj",
            "12.345.678/0001-90",
            "--json",
        ]
    )
    assert codigo == 0
    carga = json.loads(capsys.readouterr().out)
    assert carga["quantidade"] == 1
    assert carga["fatos"][0]["tipo_evento"] == "dividendos/JCP"


def test_cli_ticker_desconhecido(capsys: pytest.CaptureFixture[str]) -> None:
    codigo = main(["resumir", "--offline", "--de", "2026-01-01", "--ticker", "XXXX4"])
    assert codigo == 2
    assert "desconhecido" in capsys.readouterr().err


def test_cli_sem_de(capsys: pytest.CaptureFixture[str]) -> None:
    codigo = main(["resumir", "--offline", "--ticker", "PETR4"])
    assert codigo == 2
    assert "--de" in capsys.readouterr().err


def test_cli_online_sem_chave(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    codigo = main(
        ["resumir", "--arquivo", str(FIXTURE), "--de", "2026-03-01", "--ate", "2026-03-31", "--sem-documento"]
    )
    assert codigo == 2
    assert "XAI_API_KEY" in capsys.readouterr().err


def test_cli_versao(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as ctx:
        main(["--version"])
    assert ctx.value.code == 0
    assert "fatos-relevantes-grok" in capsys.readouterr().out

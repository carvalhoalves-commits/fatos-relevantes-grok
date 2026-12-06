from __future__ import annotations

import io
import json
from typing import Any
from urllib.error import HTTPError, URLError

import pytest

from fatos_relevantes_grok.client import (
    DEFAULT_MODEL,
    GrokAPIError,
    GrokConfigError,
    GrokTimeoutError,
    HttpGrokClient,
    MockGrokClient,
    resumir_heuristicamente,
)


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


def _carga_chat(conteudo: str) -> bytes:
    return json.dumps(
        {"choices": [{"message": {"role": "assistant", "content": conteudo}}]}
    ).encode("utf-8")


def test_http_sucesso_sem_rede() -> None:
    def opener(req: Any, timeout: float) -> _Resposta:
        assert "chat/completions" in req.full_url
        assert req.get_header("Authorization") == "Bearer teste-secreto-xyz"
        corpo = json.loads(req.data.decode("utf-8"))
        assert corpo["model"] == DEFAULT_MODEL
        assert corpo["response_format"] == {"type": "json_object"}
        return _Resposta(_carga_chat('{"resumo": "ok"}'))

    cliente = HttpGrokClient(api_key="teste-secreto-xyz", timeout=15, retries=1, opener=opener)
    assert cliente.completar([{"role": "user", "content": "oi"}]) == '{"resumo": "ok"}'


def test_http_exige_chave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    with pytest.raises(GrokConfigError, match="XAI_API_KEY"):
        HttpGrokClient(api_key="")


def test_retries_em_erro_500() -> None:
    chamadas = {"n": 0}
    pausas: list[float] = []

    def opener(req: Any, timeout: float) -> _Resposta:
        chamadas["n"] += 1
        if chamadas["n"] < 3:
            raise HTTPError(req.full_url, 502, "Bad Gateway", hdrs=None, fp=io.BytesIO(b""))  # type: ignore[arg-type]
        return _Resposta(_carga_chat('{"ok": true}'))

    cliente = HttpGrokClient(api_key="k", retries=3, opener=opener, pausa=pausas.append, timeout=5)
    assert cliente.completar([{"role": "user", "content": "x"}]) == '{"ok": true}'
    assert chamadas["n"] == 3
    assert pausas == [0.5, 1.0]


def test_nao_retenta_erro_401_e_nao_vaza_chave() -> None:
    def opener(req: Any, timeout: float) -> _Resposta:
        corpo = json.dumps({"error": {"message": "invalid key teste-secreto-xyz"}}).encode()
        raise HTTPError(req.full_url, 401, "Unauthorized", hdrs=None, fp=io.BytesIO(corpo))  # type: ignore[arg-type]

    cliente = HttpGrokClient(api_key="teste-secreto-xyz", retries=4, opener=opener, pausa=lambda _: None)
    with pytest.raises(GrokAPIError, match="HTTP 401") as ctx:
        cliente.completar([{"role": "user", "content": "x"}])
    assert "teste-secreto-xyz" not in str(ctx.value)
    assert "[REDACTED]" in str(ctx.value)
    assert ctx.value.status == 401


def test_timeout_vira_erro_proprio() -> None:
    def opener(req: Any, timeout: float) -> _Resposta:
        raise URLError(TimeoutError("timed out"))

    cliente = HttpGrokClient(api_key="k", retries=1, opener=opener, timeout=3)
    with pytest.raises(GrokTimeoutError, match="3s"):
        cliente.completar([{"role": "user", "content": "x"}])


def test_modelo_por_variavel(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XAI_MODEL", "grok-4.5")
    visto: dict[str, str] = {}

    def opener(req: Any, timeout: float) -> _Resposta:
        visto["modelo"] = json.loads(req.data.decode("utf-8"))["model"]
        return _Resposta(_carga_chat("{}"))

    cliente = HttpGrokClient(api_key="k", retries=1, opener=opener)
    cliente.completar([{"role": "user", "content": "x"}])
    assert visto["modelo"] == "grok-4.5"


def test_heuristica_classifica_eventos() -> None:
    jcp = resumir_heuristicamente("Companhia: Aurora\nAssunto: Pagamento de JCP\nData de entrega: 2026-03-11")
    assert jcp["tipo_evento"] == "dividendos/JCP"
    assert "Aurora" in jcp["resumo"]
    ma = resumir_heuristicamente("Assunto: Aquisicao de participacao na Empresa Nova Ltda.")
    assert ma["tipo_evento"] == "M&A"
    guid = resumir_heuristicamente("Assunto: Projecoes para o exercicio de 2026")
    assert guid["tipo_evento"] == "guidance"
    gov = resumir_heuristicamente("Assunto: Eleicao de membros do Conselho de Administracao")
    assert gov["tipo_evento"] == "governança"


def test_mock_resposta_fixa() -> None:
    cliente = MockGrokClient({"resumo": "x", "tipo_evento": "outros", "impacto": "neutro"})
    carga = json.loads(cliente.completar([{"role": "user", "content": "oi"}]))
    assert carga["resumo"] == "x"
    assert len(cliente.chamadas) == 1

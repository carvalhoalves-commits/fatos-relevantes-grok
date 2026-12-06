"""Download HTTP com tempo limite, tentativas e cache em disco."""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

DEFAULT_TIMEOUT = 60.0
DEFAULT_RETRIES = 3
DEFAULT_USER_AGENT = (
    "fatos-relevantes-grok/0.1.0 "
    "(+https://github.com/carvalhoalves-commits/fatos-relevantes-grok)"
)


class DownloadError(Exception):
    """Falha ao baixar um recurso HTTP."""

    def __init__(self, mensagem: str, *, status: int | None = None) -> None:
        super().__init__(mensagem)
        self.status = status


class DownloadTimeoutError(DownloadError):
    """A requisição excedeu o tempo limite."""


def baixar(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    opener: Callable[[urllib.request.Request, float], Any] | None = None,
    pausa: Callable[[float], None] | None = None,
    headers: dict[str, str] | None = None,
    destino: Path | None = None,
) -> bytes:
    """Baixa ``url`` e, se ``destino`` for informado, grava o arquivo."""
    cabecalhos = {"User-Agent": DEFAULT_USER_AGENT}
    if headers:
        cabecalhos.update(headers)
    requisicao = urllib.request.Request(url, headers=cabecalhos, method="GET")
    abrir = opener or (lambda req, limite: urllib.request.urlopen(req, timeout=limite))
    dormir = pausa or time.sleep
    tentativas = max(1, int(retries))
    ultimo: Exception | None = None

    for tentativa in range(1, tentativas + 1):
        try:
            bruto = _uma_chamada(abrir, requisicao, float(timeout))
            if destino is not None:
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(bruto)
            return bruto
        except DownloadTimeoutError as exc:
            ultimo = exc
            if tentativa >= tentativas:
                raise
        except DownloadError as exc:
            ultimo = exc
            if exc.status is not None and exc.status < 500 and exc.status != 429:
                raise
            if tentativa >= tentativas:
                raise
        espera = min(8.0, 0.5 * (2 ** (tentativa - 1)))
        dormir(espera)

    assert ultimo is not None
    raise ultimo


def _uma_chamada(
    abrir: Callable[[urllib.request.Request, float], Any],
    requisicao: urllib.request.Request,
    timeout: float,
) -> bytes:
    try:
        with abrir(requisicao, timeout) as resposta:
            bruto = resposta.read()
            status = getattr(resposta, "status", None) or resposta.getcode()
    except TimeoutError as exc:
        raise DownloadTimeoutError(
            f"O download excedeu {timeout:.0f}s: {requisicao.full_url}"
        ) from exc
    except urllib.error.HTTPError as exc:
        raise DownloadError(
            f"HTTP {exc.code} ao baixar {requisicao.full_url}",
            status=exc.code,
        ) from exc
    except urllib.error.URLError as exc:
        motivo = exc.reason
        if isinstance(motivo, TimeoutError) or "timed out" in str(motivo).lower():
            raise DownloadTimeoutError(
                f"O download excedeu {timeout:.0f}s: {requisicao.full_url}"
            ) from exc
        raise DownloadError(f"Falha de rede ao baixar {requisicao.full_url}: {motivo}") from exc

    if status and int(status) >= 400:
        raise DownloadError(
            f"HTTP {status} ao baixar {requisicao.full_url}",
            status=int(status),
        )
    return bruto

"""Download e extração de texto dos documentos ligados ao IPE."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from fatos_relevantes_grok.http import DEFAULT_RETRIES, DEFAULT_TIMEOUT, baixar
from fatos_relevantes_grok.modelos import FatoRelevante


def _chave_cache(url: str, protocolo: str = "") -> str:
    if protocolo.strip():
        seguro = re.sub(r"[^A-Za-z0-9._-]+", "_", protocolo.strip())
        return seguro[:80]
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:32]


def baixar_documento(
    url: str,
    *,
    cache_dir: str | Path | None = None,
    protocolo: str = "",
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    opener: Callable[..., Any] | None = None,
    pausa: Callable[[float], None] | None = None,
    atualizar: bool = False,
) -> bytes:
    from fatos_relevantes_grok.cvm import diretorio_cache

    destino = diretorio_cache(cache_dir) / "docs" / _chave_cache(url, protocolo)
    if destino.is_file() and not atualizar:
        return destino.read_bytes()
    return baixar(
        url,
        timeout=timeout,
        retries=retries,
        opener=opener,
        pausa=pausa,
        destino=destino,
    )


def _strip_html(bruto: str) -> str:
    sem_script = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", bruto)
    texto = re.sub(r"(?is)<[^>]+>", " ", sem_script)
    return re.sub(r"\s+", " ", texto).strip()


def extrair_texto(conteudo: bytes, nome_arquivo: str | None = None) -> tuple[str, list[str]]:
    """Extrai texto de PDF, HTML ou arquivo de texto. PDF depende do extra ``pypdf``."""
    avisos: list[str] = []
    if not conteudo:
        return "", ["Documento vazio."]
    nome = (nome_arquivo or "").lower()
    if conteudo[:4] == b"%PDF" or nome.endswith(".pdf"):
        try:
            from pypdf import PdfReader  # type: ignore
        except ImportError:
            avisos.append(
                "O documento é um PDF, mas o pacote pypdf não está instalado. "
                "Instale com: pip install 'fatos-relevantes-grok[pdf]'."
            )
            return "", avisos
        try:
            leitor = PdfReader(io_bytes(conteudo))
            paginas = []
            for pagina in leitor.pages:
                paginas.append(pagina.extract_text() or "")
            texto = "\n".join(paginas).strip()
            if not texto:
                avisos.append("Não foi possível extrair texto do PDF (pode ser digitalizado).")
            return texto, avisos
        except Exception as exc:  # noqa: BLE001
            avisos.append(f"Falha ao ler o PDF: {exc}")
            return "", avisos

    if conteudo.lstrip()[:1] == b"<" or nome.endswith((".html", ".htm")):
        try:
            texto = conteudo.decode("utf-8")
        except UnicodeDecodeError:
            texto = conteudo.decode("latin-1", errors="replace")
        return _strip_html(texto), avisos

    for enc in ("utf-8", "latin-1"):
        try:
            return conteudo.decode(enc).strip(), avisos
        except UnicodeDecodeError:
            continue
    avisos.append("Não foi possível decodificar o documento como texto.")
    return "", avisos


def io_bytes(conteudo: bytes):
    import io

    return io.BytesIO(conteudo)


def texto_do_fato(
    fato: FatoRelevante,
    *,
    cache_dir: str | Path | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    opener: Callable[..., Any] | None = None,
    pausa: Callable[[float], None] | None = None,
    atualizar: bool = False,
    baixar_remoto: bool = True,
) -> tuple[str | None, list[str]]:
    if not fato.link_download:
        return None, ["O registro da CVM não informa link para download."]
    if not baixar_remoto:
        return None, ["Download do documento omitido (--sem-documento ou modo offline sem cache)."]
    try:
        bruto = baixar_documento(
            fato.link_download,
            cache_dir=cache_dir,
            protocolo=fato.protocolo_entrega,
            timeout=timeout,
            retries=retries,
            opener=opener,
            pausa=pausa,
            atualizar=atualizar,
        )
    except Exception as exc:  # noqa: BLE001
        return None, [f"Não foi possível baixar o documento: {exc}"]
    nome = Path(urlparse(fato.link_download).path).name
    texto, avisos = extrair_texto(bruto, nome)
    return (texto or None), avisos

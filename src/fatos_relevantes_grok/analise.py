"""Orquestra o resumo de fatos relevantes pela API do Grok (ou pelo mock)."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any, Iterable

from fatos_relevantes_grok.client import _RE_NUMERO, GrokClient
from fatos_relevantes_grok.documento import texto_do_fato
from fatos_relevantes_grok.modelos import HORIZONTES, IMPACTOS, MAGNITUDES, TIPOS_EVENTO, Digest, FatoRelevante, ResumoFato
from fatos_relevantes_grok.prompt import carregar_prompt
from fatos_relevantes_grok.tickers import Empresa

_CERCA_JSON = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)
_LIMITE_TEXTO = 20000


def _extrair_json(texto: str) -> dict[str, Any]:
    bruto = texto.strip()
    cerca = _CERCA_JSON.search(bruto)
    if cerca:
        bruto = cerca.group(1).strip()
    try:
        carga = json.loads(bruto)
    except json.JSONDecodeError as exc:
        raise ValueError("A resposta do modelo não é um JSON válido.") from exc
    if not isinstance(carga, dict):
        raise ValueError("A resposta do modelo não é um objeto JSON.")
    return carga


def _normalizar_tipo(valor: Any) -> tuple[str, str | None]:
    texto = str(valor or "").strip()
    for opcao in TIPOS_EVENTO:
        if texto.casefold() == opcao.casefold():
            return opcao, None
    return "outros", f"Tipo de evento desconhecido ({texto!r}); classificado como 'outros'."


def _normalizar_impacto(valor: Any) -> tuple[str, str | None]:
    texto = str(valor or "").strip().casefold()
    for opcao in IMPACTOS:
        if texto == opcao:
            return opcao, None
    return "incerto", f"Impacto desconhecido ({valor!r}); classificado como 'incerto'."


_SINONIMOS_HORIZONTE = {"medio": "médio", "curto prazo": "curto", "médio prazo": "médio",
                        "medio prazo": "médio", "longo prazo": "longo"}


def _normalizar_horizonte(valor: Any) -> tuple[str, str | None]:
    texto = str(valor or "").strip().casefold()
    texto = _SINONIMOS_HORIZONTE.get(texto, texto)
    if texto in HORIZONTES:
        return texto, None
    if not texto:
        return "indefinido", None
    return "indefinido", f"Horizonte desconhecido ({valor!r}); classificado como 'indefinido'."


def _normalizar_magnitude(valor: Any) -> tuple[str, str | None]:
    texto = str(valor or "").strip().casefold().replace(" ", "_")
    texto = {"media": "média", "nao_quantificavel": "não_quantificável"}.get(texto, texto)
    if texto in MAGNITUDES:
        return texto, None
    if not texto:
        return "não_quantificável", None
    return "não_quantificável", f"Magnitude desconhecida ({valor!r}); classificada como 'não_quantificável'."


def _inicio_resumo(resumo: str, fato: FatoRelevante) -> tuple[str, str | None]:
    """Garante que o resumo comece com o nome da companhia e a data de entrega."""
    nome = fato.nome_companhia.strip()
    data = fato.data_entrega.isoformat() if fato.data_entrega else ""
    if not nome:
        return resumo, None
    primeira = resumo.strip().split("\n", 1)[0].casefold()
    if primeira.startswith(nome.casefold()) and (not data or data in primeira):
        return resumo, None
    prefixo = f"{nome} ({data}): " if data else f"{nome}: "
    return prefixo + resumo.strip(), "Resumo ajustado para começar com o nome da companhia e a data de entrega."


def _compactar(texto: str) -> str:
    texto = texto.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'")
    return re.sub(r"\s+", " ", texto).strip().casefold()


def conferir_evidencia(evidencia: str, texto_documento: str | None) -> bool | None:
    """Confere se a evidência citada pelo modelo aparece literalmente no documento.

    Devolve ``None`` quando não há texto do documento para conferir. A
    comparação ignora espaços, quebras de linha, aspas tipográficas e caixa.
    """
    if not texto_documento or not evidencia.strip():
        return None
    alvo = _compactar(evidencia).strip(' ."\'…')
    return bool(alvo) and alvo in _compactar(texto_documento)


def _lista(valor: Any) -> tuple[str, ...]:
    if valor is None:
        return ()
    if isinstance(valor, str):
        item = valor.strip()
        return (item,) if item else ()
    if isinstance(valor, (list, tuple)):
        return tuple(str(v).strip() for v in valor if str(v).strip())
    return (str(valor).strip(),)


def montar_mensagem_usuario(fato: FatoRelevante, texto_documento: str | None) -> str:
    linhas = [
        f"Companhia: {fato.nome_companhia}",
        f"CNPJ: {fato.cnpj_companhia}",
        f"Código CVM: {fato.codigo_cvm}",
        f"Categoria: {fato.categoria}",
        f"Assunto: {fato.assunto}",
        f"Data de entrega: {fato.data_entrega.isoformat() if fato.data_entrega else ''}",
        f"Data de referência: {fato.data_referencia.isoformat() if fato.data_referencia else ''}",
        f"Tipo de apresentação: {fato.tipo_apresentacao}",
        f"Protocolo: {fato.protocolo_entrega}",
        f"Link: {fato.link_download}",
        "",
    ]
    if texto_documento:
        trecho = texto_documento.strip()
        if len(trecho) > _LIMITE_TEXTO:
            trecho = trecho[:_LIMITE_TEXTO] + "\n[texto truncado]"
        linhas.append("Texto do documento:")
        linhas.append(trecho)
    else:
        linhas.append("Texto do documento: (não disponível; use apenas os metadados.)")
    return "\n".join(linhas)


def resumir_fato(
    fato: FatoRelevante,
    cliente: GrokClient,
    *,
    texto_documento: str | None = None,
    avisos_documento: Iterable[str] = (),
    model: str | None = None,
) -> ResumoFato:
    mensagens = [
        {"role": "system", "content": carregar_prompt()},
        {"role": "user", "content": montar_mensagem_usuario(fato, texto_documento)},
    ]
    bruto = cliente.completar(mensagens, model=model)
    carga = _extrair_json(bruto)
    tipo, aviso_tipo = _normalizar_tipo(carga.get("tipo_evento"))
    impacto, aviso_impacto = _normalizar_impacto(carga.get("impacto"))
    avisos = list(avisos_documento) + list(_lista(carga.get("avisos")))
    if aviso_tipo:
        avisos.append(aviso_tipo)
    if aviso_impacto:
        avisos.append(aviso_impacto)
    horizonte, aviso_horizonte = _normalizar_horizonte(carga.get("horizonte"))
    if aviso_horizonte:
        avisos.append(aviso_horizonte)
    evidencia = str(carga.get("evidencia") or "").strip()
    conferida = conferir_evidencia(evidencia, texto_documento)
    if impacto in ("positivo", "negativo"):
        if not evidencia:
            avisos.append(
                f"Impacto '{impacto}' sem evidência do documento; reclassificado como 'incerto'."
            )
            impacto = "incerto"
        elif conferida is False:
            avisos.append(
                "A evidência citada pelo modelo não foi localizada literalmente no texto do "
                "documento; confira a classificação no original."
            )
    magnitude, aviso_magnitude = _normalizar_magnitude(carga.get("magnitude"))
    if aviso_magnitude:
        avisos.append(aviso_magnitude)
    if magnitude != "não_quantificável" and not (
        conferida is True and _RE_NUMERO.search(evidencia)
    ):
        avisos.append(
            f"Magnitude '{magnitude}' sem número conferido no documento; "
            "reclassificada como 'não_quantificável'."
        )
        magnitude = "não_quantificável"
    resumo, aviso_resumo = _inicio_resumo(str(carga.get("resumo") or "").strip(), fato)
    if aviso_resumo:
        avisos.append(aviso_resumo)
    return ResumoFato(
        fato=fato,
        resumo=resumo,
        tipo_evento=tipo,
        impacto=impacto,
        justificativa_impacto=str(carga.get("justificativa_impacto") or "").strip(),
        horizonte=horizonte,
        magnitude=magnitude,
        evidencia=evidencia,
        evidencia_conferida=conferida,
        pontos_de_atencao=_lista(carga.get("pontos_de_atencao")),
        texto_documento=texto_documento,
        avisos=tuple(avisos),
    )


def resumir_fatos(
    fatos: Iterable[FatoRelevante],
    cliente: GrokClient,
    *,
    de: date | None = None,
    ate: date | None = None,
    filtro: str | None = None,
    model: str | None = None,
    cache_dir: str | Path | None = None,
    baixar_documentos: bool = True,
    timeout: float = 60.0,
    retries: int = 3,
    opener=None,
    limite: int | None = None,
) -> Digest:
    itens: list[ResumoFato] = []
    avisos_gerais: list[str] = []
    selecionados = list(fatos)
    if limite is not None and limite >= 0:
        if len(selecionados) > limite:
            avisos_gerais.append(
                f"Exibindo {limite} de {len(selecionados)} fatos (use --limite 0 para todos)."
            )
            selecionados = selecionados[:limite]
    for fato in selecionados:
        texto, avisos_doc = texto_do_fato(
            fato,
            cache_dir=cache_dir,
            timeout=timeout,
            retries=retries,
            opener=opener,
            baixar_remoto=baixar_documentos,
        )
        itens.append(
            resumir_fato(
                fato,
                cliente,
                texto_documento=texto,
                avisos_documento=avisos_doc,
                model=model,
            )
        )
    return Digest(
        fatos=tuple(itens),
        de=de,
        ate=ate,
        filtro=filtro,
        avisos=tuple(avisos_gerais),
    )


def resumir(
    *,
    cliente: GrokClient,
    de: date | None = None,
    ate: date | None = None,
    empresa: Empresa | None = None,
    cnpj: str | None = None,
    nome: str | None = None,
    arquivo: str | Path | None = None,
    cache_dir: str | Path | None = None,
    model: str | None = None,
    baixar_documentos: bool = True,
    timeout: float = 60.0,
    retries: int = 3,
    opener=None,
    pausa=None,
    atualizar: bool = False,
    apenas_cache: bool = False,
    limite: int | None = 20,
    filtro: str | None = None,
) -> Digest:
    from fatos_relevantes_grok.cvm import carregar_fatos

    fatos = carregar_fatos(
        de=de,
        ate=ate,
        empresa=empresa,
        cnpj=cnpj,
        nome=nome,
        arquivo=arquivo,
        cache_dir=cache_dir,
        timeout=timeout,
        retries=retries,
        opener=opener,
        pausa=pausa,
        atualizar=atualizar,
        apenas_cache=apenas_cache,
    )
    return resumir_fatos(
        fatos,
        cliente,
        de=de,
        ate=ate,
        filtro=filtro,
        model=model,
        cache_dir=cache_dir,
        baixar_documentos=baixar_documentos,
        timeout=timeout,
        retries=retries,
        opener=opener,
        limite=limite,
    )

"""Clientes da API do Grok (xAI) e modo offline.

A API é chamada no endpoint compatível com o OpenAI Chat Completions:
``POST https://api.x.ai/v1/chat/completions``. A chave vem da variável
de ambiente ``XAI_API_KEY`` (ou do parâmetro ``api_key``). O modelo
padrão é ``grok-4.7`` e pode ser trocado por ``XAI_MODEL`` ou pelo
argumento ``model``.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Protocol
from urllib.parse import urljoin

DEFAULT_MODEL = "grok-4.7"
DEFAULT_BASE_URL = "https://api.x.ai/v1"
DEFAULT_TIMEOUT = 60.0
DEFAULT_RETRIES = 3
ENV_API_KEY = "XAI_API_KEY"
ENV_MODEL = "XAI_MODEL"
ENV_BASE_URL = "XAI_API_BASE"


class GrokError(Exception):
    """Erro genérico na comunicação com a API do Grok."""


class GrokConfigError(GrokError):
    """Configuração ausente ou inválida (por exemplo, falta a chave)."""


class GrokTimeoutError(GrokError):
    """A requisição excedeu o tempo limite."""


class GrokAPIError(GrokError):
    """A API recusou a requisição ou devolveu uma resposta inválida."""

    def __init__(self, mensagem: str, *, status: int | None = None) -> None:
        super().__init__(mensagem)
        self.status = status


class GrokClient(Protocol):
    """Contrato mínimo usado pela análise: devolve o conteúdo textual."""

    def completar(self, mensagens: list[dict[str, str]], *, model: str | None = None) -> str:
        """Envia as mensagens e devolve o texto da resposta do modelo."""


def _redigir(texto: str, segredo: str | None) -> str:
    if not segredo:
        return texto
    return texto.replace(segredo, "[REDACTED]")


def _ler_conteudo_chat(carga: dict[str, Any]) -> str:
    escolhas = carga.get("choices") or []
    if not escolhas:
        raise GrokAPIError("A API não devolveu nenhuma escolha de resposta.")
    mensagem = escolhas[0].get("message") or {}
    conteudo = mensagem.get("content")
    if isinstance(conteudo, list):
        partes = []
        for item in conteudo:
            if isinstance(item, dict) and item.get("type") in {"text", "output_text"}:
                partes.append(item.get("text") or "")
            elif isinstance(item, str):
                partes.append(item)
        conteudo = "".join(partes)
    if not isinstance(conteudo, str) or not conteudo.strip():
        raise GrokAPIError("A API devolveu uma resposta sem conteúdo textual.")
    return conteudo


class HttpGrokClient:
    """Cliente HTTP da API Chat Completions da xAI, com tentativas e tempo limite."""

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
        opener: Callable[[urllib.request.Request, float], Any] | None = None,
        pausa: Callable[[float], None] | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.environ.get(ENV_API_KEY, "")
        self.base_url = (
            (base_url or os.environ.get(ENV_BASE_URL) or DEFAULT_BASE_URL).rstrip("/") + "/"
        )
        self.model = model or os.environ.get(ENV_MODEL) or DEFAULT_MODEL
        self.timeout = float(timeout)
        self.retries = max(1, int(retries))
        self._opener = opener
        self._pausa = pausa or time.sleep
        if not self.api_key:
            raise GrokConfigError(
                "Informe a chave da API do Grok pela variável de ambiente "
                "XAI_API_KEY ou pelo parâmetro api_key."
            )

    def completar(self, mensagens: list[dict[str, str]], *, model: str | None = None) -> str:
        corpo = {
            "model": model or self.model,
            "messages": mensagens,
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        url = urljoin(self.base_url, "chat/completions")
        requisicao = urllib.request.Request(
            url,
            data=dados,
            method="POST",
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": "fatos-relevantes-grok/0.1.0",
            },
        )

        ultimo_erro: Exception | None = None
        tentativas = self.retries
        for tentativa in range(1, tentativas + 1):
            try:
                return self._uma_chamada(requisicao)
            except GrokAPIError as exc:
                ultimo_erro = exc
                if exc.status is not None and exc.status < 500 and exc.status != 429:
                    raise
                if tentativa >= tentativas:
                    raise
            except GrokTimeoutError as exc:
                ultimo_erro = exc
                if tentativa >= tentativas:
                    raise
            espera = min(8.0, 0.5 * (2 ** (tentativa - 1)))
            self._pausa(espera)
        assert ultimo_erro is not None
        raise ultimo_erro

    def _uma_chamada(self, requisicao: urllib.request.Request) -> str:
        abrir = self._opener or (lambda req, timeout: urllib.request.urlopen(req, timeout=timeout))
        try:
            with abrir(requisicao, self.timeout) as resposta:
                bruto = resposta.read()
                status = getattr(resposta, "status", None) or resposta.getcode()
        except TimeoutError as exc:
            raise GrokTimeoutError(
                f"A chamada à API do Grok excedeu {self.timeout:.0f}s."
            ) from exc
        except urllib.error.HTTPError as exc:
            detalhe = _redigir(_ler_corpo_erro(exc), self.api_key)
            status = exc.code
            mensagem = f"A API do Grok devolveu HTTP {status}"
            if detalhe:
                mensagem = f"{mensagem}: {detalhe}"
            raise GrokAPIError(mensagem, status=status) from exc
        except urllib.error.URLError as exc:
            motivo = exc.reason
            if isinstance(motivo, TimeoutError) or "timed out" in str(motivo).lower():
                raise GrokTimeoutError(
                    f"A chamada à API do Grok excedeu {self.timeout:.0f}s."
                ) from exc
            raise GrokAPIError(
                _redigir(f"Falha de rede ao chamar a API do Grok: {motivo}", self.api_key)
            ) from exc

        if status and int(status) >= 400:
            raise GrokAPIError(
                _redigir(f"A API do Grok devolveu HTTP {status}", self.api_key),
                status=int(status),
            )
        try:
            carga = json.loads(bruto.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GrokAPIError("A API do Grok devolveu um corpo que não é JSON.") from exc
        if not isinstance(carga, dict):
            raise GrokAPIError("A API do Grok devolveu um JSON inesperado.")
        if carga.get("error"):
            raise GrokAPIError(
                _redigir(f"A API do Grok recusou a requisição: {carga['error']}", self.api_key)
            )
        return _ler_conteudo_chat(carga)


def _ler_corpo_erro(exc: urllib.error.HTTPError) -> str:
    try:
        corpo = exc.read().decode("utf-8", errors="replace")
    except Exception:
        return ""
    corpo = corpo.strip()
    if not corpo:
        return ""
    try:
        carga = json.loads(corpo)
    except json.JSONDecodeError:
        return corpo[:400]
    erro = carga.get("error", carga)
    if isinstance(erro, dict):
        return str(erro.get("message") or erro)[:400]
    return str(erro)[:400]


class MockGrokClient:
    """Cliente offline que não acessa a rede.

    Se ``resposta`` for uma string ou um dicionário, esse valor é
    devolvido. Se for uma função, ela recebe as mensagens e devolve o
    JSON. Se for omitida, o cliente aplica um classificador heurístico
    determinístico, suficiente para os exemplos do repositório e para
    testes sem rede.
    """

    def __init__(self, resposta: str | dict[str, Any] | Callable[..., str] | None = None) -> None:
        self.resposta = resposta
        self.chamadas: list[list[dict[str, str]]] = []

    def completar(self, mensagens: list[dict[str, str]], *, model: str | None = None) -> str:
        del model
        self.chamadas.append(mensagens)
        if callable(self.resposta):
            return self.resposta(mensagens)
        if isinstance(self.resposta, dict):
            return json.dumps(self.resposta, ensure_ascii=False)
        if isinstance(self.resposta, str):
            return self.resposta
        texto_usuario = ""
        for mensagem in reversed(mensagens):
            if mensagem.get("role") == "user":
                texto_usuario = mensagem.get("content") or ""
                break
        return json.dumps(resumir_heuristicamente(texto_usuario), ensure_ascii=False)


_RE_DIVIDENDO = re.compile(
    r"\b(dividendos?|jcp|juros sobre capital|payout|remunera[cç][aã]o(?:\s+complementar)?"
    r"\s+aos\s+acionistas|proventos?)\b",
    re.IGNORECASE,
)
_RE_MA = re.compile(
    r"\b(aquisi[cç][aã]o|fus[aã]o|incorpora[cç][aã]o|cis[aã]o|combina[cç][aã]o\s+de\s+neg[oó]cios|"
    r"oferta p[uú]blica de aquisi[cç][aã]o|\bopa\b|m&a|participa[cç][aã]o na)\b",
    re.IGNORECASE,
)
_RE_GUIDANCE = re.compile(
    r"\b(proje[cç][oõ]es|guidance|outlook|premissas|estimativas?\s+para)\b",
    re.IGNORECASE,
)
_RE_RESULTADO = re.compile(
    r"\b(resultado|lucro|preju[ií]zo|ebitda|demonstra[cç][oõ]es?\s+financeiras?)\b",
    re.IGNORECASE,
)
_RE_GOVERNANCA = re.compile(
    r"\b(elei[cç][aã]o|conselh|diretor|estatuto|governan[cç]a|administra[cç][aã]o|"
    r"assembleia|ren[uú]ncia|destitui[cç][aã]o)\b",
    re.IGNORECASE,
)
_RE_DIVIDA = re.compile(
    r"\b(d[ií]vida|deb[eê]nture|endividamento|emiss[aã]o de notas|bond|cr[eé]dito|"
    r"financiamento|covenants?)\b",
    re.IGNORECASE,
)


def _campo(texto: str, nome: str) -> str:
    padrao = re.compile(
        rf"^{re.escape(nome)}\s*:\s*(.+)$",
        re.IGNORECASE | re.MULTILINE,
    )
    achado = padrao.search(texto)
    return achado.group(1).strip() if achado else ""


_RE_NUMERO = re.compile(r"(R\$\s?[\d.,]+(?:\s?(?:mil|milhões|milhão|bilhões|bilhão|bi|mi))?|\d+(?:,\d+)?\s?%)")
_HORIZONTE_POR_TIPO = {
    "dividendos/JCP": "curto",
    "M&A": "longo",
    "guidance": "médio",
    "resultado": "curto",
    "dívida": "médio",
    "governança": "indefinido",
    "outros": "indefinido",
}


def _texto_documento(texto: str) -> str:
    marcador = "Texto do documento:"
    if marcador not in texto:
        return ""
    corpo = texto.split(marcador, 1)[1].strip()
    if corpo.startswith("(não disponível"):
        return ""
    return corpo


def _evidencia(documento: str, padrao: re.Pattern[str]) -> str:
    """Primeira frase do documento que contém o padrão, de preferência com número."""
    frases = [f.strip() for f in re.split(r"(?<=[.;!?])\s+", " ".join(documento.split())) if f.strip()]
    candidatas = [f for f in frases if padrao.search(f)]
    for frase in candidatas:
        if _RE_NUMERO.search(frase):
            return frase[:300]
    return candidatas[0][:300] if candidatas else ""


_RE_PERCENTUAL = re.compile(r"(\d+(?:,\d+)?)\s?%\s+(?:do|de seu|de sua|da)\s+(?:patrim[oô]nio l[ií]quido|valor de mercado|capital social)", re.IGNORECASE)


def _magnitude(evidencia: str) -> str:
    """Magnitude só quando a evidência traz % do PL, do valor de mercado ou do capital."""
    achado = _RE_PERCENTUAL.search(evidencia or "")
    if not achado:
        return "não_quantificável"
    valor = float(achado.group(1).replace(",", "."))
    if valor <= 1:
        return "baixa"
    if valor <= 5:
        return "média"
    return "alta"


def resumir_heuristicamente(texto: str) -> dict[str, Any]:
    """Classificador local e determinístico, usado apenas no modo offline."""
    assunto = _campo(texto, "Assunto") or _campo(texto, "Assunto (CVM)")
    companhia = _campo(texto, "Companhia") or _campo(texto, "Nome da companhia")
    data = _campo(texto, "Data de entrega") or _campo(texto, "Data")
    base = " ".join(parte for parte in (assunto, texto) if parte)
    documento = _texto_documento(texto)
    padrao = None

    if _RE_DIVIDENDO.search(base):
        padrao = _RE_DIVIDENDO
        tipo = "dividendos/JCP"
        impacto = "positivo"
        justificativa = (
            "O comunicado trata de remuneração a acionistas (dividendos ou JCP). "
            "O impacto efetivo depende do valor, da data e da sustentabilidade do payout; "
            "esta classificação heurística é apenas indicativa."
        )
    elif _RE_MA.search(base):
        padrao = _RE_MA
        tipo = "M&A"
        impacto = "incerto"
        justificativa = (
            "O comunicado menciona operação de combinação de negócios ou aquisição. "
            "O efeito para o acionista depende dos termos, do preço e das sinergias, "
            "que esta leitura automática não avalia."
        )
    elif _RE_GUIDANCE.search(base):
        padrao = _RE_GUIDANCE
        tipo = "guidance"
        impacto = "incerto"
        justificativa = (
            "O comunicado traz projeções ou premissas. Sem comparar com o guidance "
            "anterior e com o consenso, o impacto permanece incerto."
        )
    elif _RE_RESULTADO.search(base):
        padrao = _RE_RESULTADO
        tipo = "resultado"
        impacto = "incerto"
        justificativa = (
            "O comunicado parece relacionado a resultado financeiro. A classificação "
            "automática não julga se o número veio acima ou abaixo do esperado."
        )
    elif _RE_DIVIDA.search(base):
        padrao = _RE_DIVIDA
        tipo = "dívida"
        impacto = "incerto"
        justificativa = (
            "O comunicado trata de endividamento ou emissão de dívida. O impacto "
            "depende de taxas, prazos e uso dos recursos."
        )
    elif _RE_GOVERNANCA.search(base):
        padrao = _RE_GOVERNANCA
        tipo = "governança"
        impacto = "neutro"
        justificativa = (
            "O comunicado trata de organização da administração ou de governança, "
            "em geral sem efeito imediato e mensurável para o acionista."
        )
    else:
        tipo = "outros"
        impacto = "incerto"
        justificativa = (
            "Não foi possível classificar o evento com segurança a partir do assunto "
            "e do texto disponíveis. O impacto permanece incerto."
        )

    evidencia = _evidencia(documento, padrao) if (documento and padrao) else ""
    avisos_extra: list[str] = []
    if evidencia:
        justificativa = f"{justificativa} Trecho do documento: \u201c{evidencia.rstrip('.')}\u201d."
    elif impacto in ("positivo", "negativo"):
        impacto = "incerto"
        justificativa = (
            f"{justificativa} Sem texto do documento para citar, o impacto fica 'incerto'."
        )
        avisos_extra.append("Sem texto do documento: não há trecho para fundamentar o impacto.")
    justificativa += (
        " O impacto refere-se ao valor intrínseco ou ao caixa do acionista, não à reação do preço."
    )

    linhas_resumo = []
    cabecalho = companhia or "A companhia"
    if data:
        cabecalho = f"{cabecalho} ({data})"
    linhas_resumo.append(f"{cabecalho}: divulgou um fato relevante.")
    if assunto:
        linhas_resumo.append(f"Assunto informado: {assunto}.")
    else:
        linhas_resumo.append("O assunto não foi identificado com clareza nos metadados.")
    linhas_resumo.append(
        "Resumo produzido no modo offline, por regras locais, sem consulta à API do Grok."
    )
    linhas_resumo.append(
        "Confira o documento original antes de qualquer decisão; isto não é recomendação de investimento."
    )

    pontos = [
        "Conferir valores, datas e condições no documento original da CVM/B3.",
        "Este resumo offline é heurístico e pode classificar o evento de forma incompleta.",
    ]
    avisos = [
        "Modo offline: o resumo não foi gerado pela API do Grok.",
        *avisos_extra,
    ]
    return {
        "resumo": "\n".join(linhas_resumo[:5]),
        "tipo_evento": tipo,
        "impacto": impacto,
        "magnitude": _magnitude(evidencia),
        "horizonte": _HORIZONTE_POR_TIPO.get(tipo, "indefinido"),
        "evidencia": evidencia,
        "justificativa_impacto": justificativa,
        "pontos_de_atencao": pontos,
        "avisos": avisos,
    }

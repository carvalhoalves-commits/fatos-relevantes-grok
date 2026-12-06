"""Leitura dos dados abertos da CVM (IPE — documentos periódicos e eventuais)."""

from __future__ import annotations

import csv
import io
import os
import zipfile
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Iterable, TextIO

from fatos_relevantes_grok.http import DEFAULT_RETRIES, DEFAULT_TIMEOUT, DownloadError, baixar
from fatos_relevantes_grok.modelos import FatoRelevante
from fatos_relevantes_grok.tickers import Empresa, normalizar_cnpj, normalizar_nome

IPE_BASE_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS"
CATEGORIA_FATO_RELEVANTE = "Fato Relevante"
ENV_CACHE = "FATOS_RELEVANTES_CACHE"
COLUNAS = (
    "CNPJ_Companhia",
    "Nome_Companhia",
    "Codigo_CVM",
    "Data_Referencia",
    "Categoria",
    "Tipo",
    "Especie",
    "Assunto",
    "Data_Entrega",
    "Tipo_Apresentacao",
    "Protocolo_Entrega",
    "Versao",
    "Link_Download",
)


def url_zip(ano: int) -> str:
    return f"{IPE_BASE_URL}/ipe_cia_aberta_{ano}.zip"


def nome_csv(ano: int) -> str:
    return f"ipe_cia_aberta_{ano}.csv"


def diretorio_cache(caminho: str | Path | None = None) -> Path:
    if caminho:
        return Path(caminho).expanduser()
    env = os.environ.get(ENV_CACHE)
    if env:
        return Path(env).expanduser()
    xdg = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg) if xdg else Path.home() / ".cache"
    return base / "fatos-relevantes-grok"


def _parse_data(valor: str) -> date | None:
    texto = (valor or "").strip()
    if not texto:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(texto[:19], fmt).date()
        except ValueError:
            continue
    return None


def _parse_versao(valor: str) -> int | None:
    texto = (valor or "").strip()
    if not texto:
        return None
    try:
        return int(texto)
    except ValueError:
        return None


def registro_de_linha(linha: dict[str, str]) -> FatoRelevante:
    return FatoRelevante(
        cnpj_companhia=(linha.get("CNPJ_Companhia") or "").strip(),
        nome_companhia=(linha.get("Nome_Companhia") or "").strip(),
        codigo_cvm=(linha.get("Codigo_CVM") or "").strip(),
        data_referencia=_parse_data(linha.get("Data_Referencia") or ""),
        categoria=(linha.get("Categoria") or "").strip(),
        tipo=(linha.get("Tipo") or "").strip(),
        especie=(linha.get("Especie") or "").strip(),
        assunto=(linha.get("Assunto") or "").strip(),
        data_entrega=_parse_data(linha.get("Data_Entrega") or ""),
        tipo_apresentacao=(linha.get("Tipo_Apresentacao") or "").strip(),
        protocolo_entrega=(linha.get("Protocolo_Entrega") or "").strip(),
        versao=_parse_versao(linha.get("Versao") or ""),
        link_download=(linha.get("Link_Download") or "").strip(),
    )


def ler_ipe_csv(origem: str | Path | TextIO | bytes) -> list[FatoRelevante]:
    """Lê um CSV IPE (ISO-8859-1, separado por ponto e vírgula)."""
    if isinstance(origem, (bytes, bytearray)):
        texto = bytes(origem).decode("latin-1")
        leitor: TextIO = io.StringIO(texto)
        fechar = False
    elif hasattr(origem, "read"):
        leitor = origem  # type: ignore[assignment]
        fechar = False
    else:
        leitor = Path(origem).open("r", encoding="latin-1", newline="")
        fechar = True
    try:
        reader = csv.DictReader(leitor, delimiter=";")
        return [registro_de_linha(linha) for linha in reader]
    finally:
        if fechar:
            leitor.close()


def filtrar(
    registros: Iterable[FatoRelevante],
    *,
    de: date | None = None,
    ate: date | None = None,
    cnpj: str | None = None,
    nome: str | None = None,
    categoria: str | None = CATEGORIA_FATO_RELEVANTE,
) -> list[FatoRelevante]:
    alvo_cnpj = normalizar_cnpj(cnpj) if cnpj else ""
    alvo_nome = normalizar_nome(nome) if nome else ""
    saida: list[FatoRelevante] = []
    for item in registros:
        if categoria is not None and item.categoria != categoria:
            continue
        data = item.data_entrega
        if de is not None and (data is None or data < de):
            continue
        if ate is not None and (data is None or data > ate):
            continue
        if alvo_cnpj and normalizar_cnpj(item.cnpj_companhia) != alvo_cnpj:
            continue
        if alvo_nome and alvo_nome not in normalizar_nome(item.nome_companhia):
            continue
        saida.append(item)
    return saida


def anos_do_periodo(de: date | None, ate: date | None) -> list[int]:
    hoje = date.today()
    inicio = (de or ate or hoje).year
    fim = (ate or de or hoje).year
    if inicio > fim:
        inicio, fim = fim, inicio
    return list(range(inicio, fim + 1))


def _extrair_csv(zip_bytes: bytes, ano: int, destino: Path) -> Path:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as arquivo:
        nomes = arquivo.namelist()
        esperado = nome_csv(ano)
        escolhido = esperado if esperado in nomes else next(
            (n for n in nomes if n.lower().endswith(".csv")), None
        )
        if not escolhido:
            raise DownloadError(f"O ZIP da CVM ({ano}) não contém CSV.")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(arquivo.read(escolhido))
    return destino


def baixar_ipe(
    ano: int,
    *,
    cache_dir: str | Path | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    opener: Callable[..., Any] | None = None,
    pausa: Callable[[float], None] | None = None,
    atualizar: bool = False,
) -> Path:
    """Baixa (ou reutiliza do cache) o CSV IPE de um ano."""
    raiz = diretorio_cache(cache_dir) / "ipe"
    csv_path = raiz / nome_csv(ano)
    zip_path = raiz / f"ipe_cia_aberta_{ano}.zip"
    if csv_path.is_file() and not atualizar:
        return csv_path
    if zip_path.is_file() and not atualizar:
        return _extrair_csv(zip_path.read_bytes(), ano, csv_path)
    bruto = baixar(
        url_zip(ano),
        timeout=timeout,
        retries=retries,
        opener=opener,
        pausa=pausa,
        destino=zip_path,
    )
    return _extrair_csv(bruto, ano, csv_path)


def carregar_fatos(
    *,
    de: date | None = None,
    ate: date | None = None,
    empresa: Empresa | None = None,
    cnpj: str | None = None,
    nome: str | None = None,
    arquivo: str | Path | None = None,
    cache_dir: str | Path | None = None,
    categoria: str | None = CATEGORIA_FATO_RELEVANTE,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    opener: Callable[..., Any] | None = None,
    pausa: Callable[[float], None] | None = None,
    atualizar: bool = False,
    apenas_cache: bool = False,
) -> list[FatoRelevante]:
    """Carrega e filtra fatos relevantes de um CSV local ou dos ZIPs anuais da CVM."""
    cnpj_filtro = cnpj or (empresa.cnpj if empresa else None)
    nome_filtro = nome if not cnpj_filtro else None
    if arquivo is not None:
        registros = ler_ipe_csv(arquivo)
    else:
        registros = []
        for ano in anos_do_periodo(de, ate):
            raiz = diretorio_cache(cache_dir) / "ipe"
            csv_path = raiz / nome_csv(ano)
            zip_path = raiz / f"ipe_cia_aberta_{ano}.zip"
            if apenas_cache and not csv_path.is_file() and not zip_path.is_file():
                raise DownloadError(
                    f"Modo offline: não há no cache o arquivo IPE de {ano}. "
                    "Informe --arquivo ou rode antes sem --offline para baixar os dados da CVM."
                )
            caminho = baixar_ipe(
                ano,
                cache_dir=cache_dir,
                timeout=timeout,
                retries=retries,
                opener=opener,
                pausa=pausa,
                atualizar=atualizar and not apenas_cache,
            )
            registros.extend(ler_ipe_csv(caminho))
    return filtrar(
        registros,
        de=de,
        ate=ate,
        cnpj=cnpj_filtro,
        nome=nome_filtro,
        categoria=categoria,
    )

"""Interface de linha de comando de ``fatos-relevantes-grok``."""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from fatos_relevantes_grok import __version__
from fatos_relevantes_grok.analise import resumir
from fatos_relevantes_grok.client import (
    DEFAULT_MODEL,
    DEFAULT_RETRIES,
    DEFAULT_TIMEOUT,
    ENV_MODEL,
    GrokConfigError,
    GrokError,
    HttpGrokClient,
    MockGrokClient,
)
from fatos_relevantes_grok.http import DownloadError
from fatos_relevantes_grok.tickers import resolver


def _data(texto: str) -> date:
    try:
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Data inválida {texto!r}. Use o formato AAAA-MM-DD."
        ) from exc


def _montar_analisador() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fatos-relevantes-grok",
        description=(
            "Busca fatos relevantes de companhias abertas nos dados abertos da "
            "CVM (IPE) e pede à API do Grok um resumo, o tipo do evento e o "
            "possível impacto para o acionista. Não é recomendação de investimento."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"fatos-relevantes-grok {__version__}",
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    cmd = sub.add_parser(
        "resumir",
        help="Buscar fatos relevantes e gerar o digest (Markdown e JSON).",
    )
    cmd.add_argument("--de", type=_data, help="Data inicial (AAAA-MM-DD), pela data de entrega na CVM.")
    cmd.add_argument("--ate", type=_data, help="Data final (AAAA-MM-DD). Padrão: hoje, se --de for informado.")
    filtro = cmd.add_mutually_exclusive_group()
    filtro.add_argument("--ticker", help="Ticker da B3 (ex.: PETR4, VALE3, BBAS3, ITUB4).")
    filtro.add_argument("--cnpj", help="CNPJ da companhia, com ou sem pontuação.")
    filtro.add_argument("--empresa", help="Trecho do nome da companhia nos dados da CVM.")
    cmd.add_argument(
        "--arquivo",
        help="CSV IPE local (não baixa o ZIP da CVM). Útil para testes e modo offline.",
    )
    cmd.add_argument(
        "--offline",
        action="store_true",
        help="Não chama a API do Grok (mock local) e não baixa arquivos ausentes do cache.",
    )
    cmd.add_argument(
        "--sem-documento",
        action="store_true",
        help="Não baixa o PDF/texto ligado ao fato; resume só os metadados da CVM.",
    )
    cmd.add_argument("--cache-dir", help="Diretório de cache dos ZIPs e documentos.")
    cmd.add_argument(
        "--atualizar",
        action="store_true",
        help="Ignora o cache e baixa de novo os arquivos da CVM.",
    )
    cmd.add_argument(
        "--limite",
        type=int,
        default=20,
        help="Máximo de fatos a resumir (padrão: 20; use 0 para não limitar).",
    )
    cmd.add_argument(
        "--model",
        default=None,
        help=f"Modelo da API do Grok (padrão: variável {ENV_MODEL} ou {DEFAULT_MODEL}).",
    )
    cmd.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Tempo limite de cada chamada, em segundos (padrão: {DEFAULT_TIMEOUT:.0f}).",
    )
    cmd.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_RETRIES,
        help=f"Tentativas em caso de falha transitória (padrão: {DEFAULT_RETRIES}).",
    )
    saida = cmd.add_mutually_exclusive_group()
    saida.add_argument("--json", action="store_true", help="Imprimir apenas o JSON.")
    saida.add_argument("--markdown", action="store_true", help="Imprimir apenas o Markdown.")
    return parser


def _rotulo_filtro(args: argparse.Namespace, empresa) -> str | None:
    if args.ticker:
        if empresa and empresa.nome:
            return f"ticker {args.ticker.upper()} → {empresa.nome} ({empresa.cnpj})"
        return f"ticker {args.ticker}"
    if args.cnpj:
        return f"CNPJ {args.cnpj}"
    if args.empresa:
        return f"nome contendo {args.empresa!r}"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = _montar_analisador()
    args = parser.parse_args(argv)

    empresa = None
    if args.ticker:
        empresa = resolver(args.ticker)
        if empresa is None:
            print(f"erro: ticker desconhecido: {args.ticker}", file=sys.stderr)
            return 2
    elif args.cnpj:
        empresa = resolver(args.cnpj)

    if not args.arquivo and not args.de:
        print("erro: informe --de ou --arquivo.", file=sys.stderr)
        return 2

    ate = args.ate
    if args.de and ate is None:
        ate = date.today()
    if args.de and ate and args.de > ate:
        print("erro: --de não pode ser posterior a --ate.", file=sys.stderr)
        return 2

    if args.offline:
        cliente: HttpGrokClient | MockGrokClient = MockGrokClient()
    else:
        try:
            cliente = HttpGrokClient(timeout=args.timeout, retries=args.retries, model=args.model)
        except GrokConfigError as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 2

    limite = None if args.limite == 0 else max(0, args.limite)
    try:
        digest = resumir(
            cliente=cliente,
            de=args.de,
            ate=ate,
            empresa=empresa,
            cnpj=None if args.ticker or empresa else args.cnpj,
            nome=args.empresa if not empresa else None,
            arquivo=args.arquivo,
            cache_dir=args.cache_dir,
            model=args.model,
            baixar_documentos=not args.sem_documento and not args.offline,
            timeout=args.timeout,
            retries=args.retries,
            atualizar=args.atualizar,
            apenas_cache=args.offline and not args.arquivo,
            limite=limite,
            filtro=_rotulo_filtro(args, empresa),
        )
    except FileNotFoundError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    except (ValueError, DownloadError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    except GrokError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(digest.json())
    elif args.markdown:
        print(digest.markdown())
    else:
        print(digest.markdown())
        print()
        print(digest.json())
    return 0


if __name__ == "__main__":
    sys.exit(main())

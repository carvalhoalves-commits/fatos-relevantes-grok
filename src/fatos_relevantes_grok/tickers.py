"""Mapeamento resumido de tickers da B3 para CNPJ e nome da companhia na CVM.

A lista é um recorte de companhias líquidas, conferido nos dados abertos da CVM
(IPE 2026). O usuário pode sempre filtrar pelo CNPJ, que é a chave oficial.
Um mesmo CNPJ pode ter mais de um ticker (ON, PN, unit).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass


def normalizar_cnpj(valor: str) -> str:
    """Devolve só os 14 (ou menos) dígitos de um CNPJ."""
    return "".join(ch for ch in valor if ch.isdigit())


def formatar_cnpj(digitos: str) -> str:
    """Formata 14 dígitos como ``00.000.000/0000-00``."""
    d = normalizar_cnpj(digitos).zfill(14)
    if len(d) != 14:
        return digitos
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def _sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(ch for ch in decomposto if not unicodedata.combining(ch))


def normalizar_nome(texto: str) -> str:
    return " ".join(_sem_acento(texto).casefold().split())


@dataclass(frozen=True)
class Empresa:
    """Companhia aberta identificada por CNPJ, com tickers conhecidos."""

    nome: str
    cnpj: str
    codigo_cvm: str = ""
    tickers: tuple[str, ...] = ()

    @property
    def cnpj_digitos(self) -> str:
        return normalizar_cnpj(self.cnpj)


# Tickers e CNPJs conferidos no arquivo IPE 2026 dos dados abertos da CVM.
_EMPRESAS: tuple[Empresa, ...] = (
    Empresa("PETRÓLEO BRASILEIRO S.A. - PETROBRAS", "33.000.167/0001-01", "9512", ("PETR3", "PETR4")),
    Empresa("VALE S.A.", "33.592.510/0001-54", "4170", ("VALE3",)),
    Empresa("BANCO DO BRASIL S.A.", "00.000.000/0001-91", "1023", ("BBAS3",)),
    Empresa("ITAÚ UNIBANCO HOLDING S.A.", "60.872.504/0001-23", "19348", ("ITUB3", "ITUB4")),
    Empresa("BANCO BRADESCO S.A.", "60.746.948/0001-12", "906", ("BBDC3", "BBDC4")),
    Empresa("AMBEV S.A.", "07.526.557/0001-00", "23264", ("ABEV3",)),
    Empresa("WEG SA", "84.429.695/0001-11", "5410", ("WEGE3",)),
    Empresa("MAGAZINE LUIZA SA", "47.960.950/0001-21", "22470", ("MGLU3",)),
    Empresa("B3 S.A. - BRASIL, BOLSA, BALCÃO", "09.346.601/0001-25", "21610", ("B3SA3",)),
    Empresa("SUZANO S.A.", "16.404.287/0001-55", "13986", ("SUZB3",)),
    Empresa("PRIO S.A.", "10.629.105/0001-68", "22187", ("PRIO3",)),
    Empresa("LOCALIZA RENT A CAR SA", "16.670.085/0001-55", "19739", ("RENT3",)),
    Empresa("EQUATORIAL S.A.", "03.220.438/0001-73", "20010", ("EQTL3",)),
    Empresa("GERDAU S.A.", "33.611.500/0001-19", "3980", ("GGBR3", "GGBR4")),
    Empresa("CIA SIDERURGICA NACIONAL", "33.042.730/0001-04", "4030", ("CSNA3",)),
    Empresa("JBS SA", "02.916.265/0001-60", "20575", ("JBSS3",)),
    Empresa("LOJAS RENNER SA", "92.754.738/0001-62", "8133", ("LREN3",)),
    Empresa("TELEFÔNICA BRASIL S.A.", "02.558.157/0001-62", "17671", ("VIVT3",)),
    Empresa("BANCO SANTANDER (BRASIL) S.A.", "90.400.888/0001-42", "20532", ("SANB3", "SANB4", "SANB11")),
    Empresa("BANCO BTG PACTUAL S/A", "30.306.294/0001-45", "22616", ("BPAC11",)),
    Empresa("ITAUSA S.A.", "61.532.644/0001-15", "7617", ("ITSA3", "ITSA4")),
    Empresa("EMBRAER S.A.", "07.689.002/0001-89", "20087", ("EMBR3",)),
    Empresa("RUMO S.A.", "02.387.241/0001-60", "17450", ("RAIL3",)),
    Empresa(
        "MOTIVA INFRAESTRUTURA DE MOBILIDADE S.A.",
        "02.846.056/0001-97",
        "18821",
        ("CCRO3",),
    ),
    Empresa("HYPERA S/A", "02.932.074/0001-91", "21431", ("HYPE3",)),
    Empresa("HAPVIDA PARTICIPAÇÕES E INVESTIMENTOS S.A.", "05.197.443/0001-38", "24392", ("HAPV3",)),
    Empresa("NATURA COSMETICOS SA", "71.673.990/0001-77", "19550", ("NTCO3",)),
    Empresa("KLABIN S.A.", "89.637.490/0001-45", "12653", ("KLBN3", "KLBN4", "KLBN11")),
    Empresa("CIA SANEAMENTO BÁSICO ESTADO SÃO PAULO", "43.776.517/0001-80", "14443", ("SBSP3",)),
    Empresa("CIA ENERG MINAS GERAIS - CEMIG", "17.155.730/0001-64", "2453", ("CMIG3", "CMIG4")),
    Empresa("COMPANHIA PARANAENSE DE ENERGIA COPEL", "76.483.817/0001-20", "14311", ("CPLE3", "CPLE6", "CPLE11")),
    Empresa("TRANSMISSORA ALIANÇA DE ENERGIA ELÉTRICA S.A.", "07.859.971/0001-30", "20257", ("TAEE11", "TAEE3", "TAEE4")),
    Empresa("ENGIE BRASIL ENERGIA S.A.", "02.474.103/0001-19", "17329", ("EGIE3",)),
    Empresa("TIM S.A.", "02.421.421/0001-11", "24929", ("TIMS3",)),
    Empresa("RAIA DROGASIL S.A.", "61.585.865/0001-51", "5258", ("RADL3",)),
    Empresa("COSAN S.A.", "50.746.577/0001-15", "19836", ("CSAN3",)),
    Empresa("ULTRAPAR PARTICIPAÇÕES SA", "33.256.439/0001-39", "18465", ("UGPA3",)),
    Empresa("TOTVS S.A", "53.113.791/0001-22", "19992", ("TOTS3",)),
    Empresa("AZUL S.A.", "09.305.994/0001-29", "24112", ("AZUL4",)),
    Empresa("BB SEGURIDADE PARTICIPAÇÕES S.A.", "17.344.597/0001-94", "23159", ("BBSE3",)),
    Empresa("VIBRA ENERGIA S/A", "34.274.233/0001-02", "24295", ("VBBR3",)),
    Empresa("SENDAS DISTRIBUIDORA S.A.", "06.057.223/0001-71", "25372", ("ASAI3",)),
    Empresa("NEOENERGIA S.A", "01.083.200/0001-18", "15539", ("NEOE3",)),
    Empresa("CPFL ENERGIA SA", "02.429.144/0001-93", "18660", ("CPFE3",)),
    Empresa("BRF S.A.", "01.838.723/0001-27", "16292", ("BRFS3",)),
    Empresa("RAÍZEN S.A.", "33.453.598/0001-23", "25917", ("RAIZ4",)),
)

TICKERS: dict[str, Empresa] = {}
CNPJ_INDEX: dict[str, Empresa] = {}
for _empresa in _EMPRESAS:
    CNPJ_INDEX[_empresa.cnpj_digitos] = _empresa
    for _ticker in _empresa.tickers:
        TICKERS[_ticker] = _empresa


def resolver(identificador: str) -> Empresa | None:
    """Resolve ticker, CNPJ ou nome conhecido para uma ``Empresa``.

    Aceita ``PETR4``, ``petr4``, CNPJ com ou sem pontuação, e o nome da
    companhia (busca por substring, sem acento). Devolve ``None`` se não houver
    correspondência unívoca no mapa embutido. Um CNPJ de 14 dígitos fora do
    mapa ainda é aceito, com o próprio CNPJ e sem nome pré-preenchido.
    """
    if identificador is None:
        return None
    bruto = identificador.strip()
    if not bruto:
        return None

    ticker = bruto.upper().replace(" ", "")
    if ticker in TICKERS:
        return TICKERS[ticker]

    digitos = normalizar_cnpj(bruto)
    if len(digitos) == 14:
        conhecida = CNPJ_INDEX.get(digitos)
        if conhecida is not None:
            return conhecida
        return Empresa(nome="", cnpj=formatar_cnpj(digitos), codigo_cvm="", tickers=())

    alvo = normalizar_nome(bruto)
    if len(alvo) < 3:
        return None
    achados = [emp for emp in _EMPRESAS if alvo in normalizar_nome(emp.nome)]
    if len(achados) == 1:
        return achados[0]
    return None


def descrever_mapa() -> str:
    """Lista curta ticker → companhia, para ajuda da CLI."""
    linhas = []
    for ticker, empresa in sorted(TICKERS.items()):
        linhas.append(f"{ticker}: {empresa.nome} ({empresa.cnpj})")
    return "\n".join(linhas)

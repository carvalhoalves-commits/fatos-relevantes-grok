from fatos_relevantes_grok.tickers import formatar_cnpj, normalizar_cnpj, resolver


def test_tickers_principais() -> None:
    petr = resolver("petr4")
    assert petr is not None
    assert petr.cnpj == "33.000.167/0001-01"
    assert "PETROBRAS" in petr.nome.upper()
    assert resolver("PETR3") is petr
    vale = resolver("VALE3")
    assert vale is not None and vale.cnpj.startswith("33.592.510")
    bb = resolver("BBAS3")
    assert bb is not None and normalizar_cnpj(bb.cnpj) == "00000000000191"
    itub = resolver("ITUB4")
    assert itub is not None and "ITAÚ" in itub.nome.upper() or "ITAU" in itub.nome.upper()


def test_cnpj_conhecido_e_desconhecido() -> None:
    emp = resolver("33.000.167/0001-01")
    assert emp is not None and "PETR4" in emp.tickers
    outro = resolver("00.111.222/0001-33")
    assert outro is not None and outro.nome == ""
    assert formatar_cnpj("00000000000191") == "00.000.000/0001-91"


def test_nome_e_desconhecido() -> None:
    assert resolver("vale") is not None
    assert resolver("xyzzy") is None
    assert resolver("") is None

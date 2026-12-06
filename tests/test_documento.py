from fatos_relevantes_grok.documento import extrair_texto


def test_texto_simples() -> None:
    texto, avisos = extrair_texto("Fato relevante ficticio sobre JCP.".encode("utf-8"))
    assert "JCP" in texto
    assert avisos == []


def test_html() -> None:
    html = b"<html><body><h1>Aviso</h1><p>Pagamento de dividendos</p></body></html>"
    texto, avisos = extrair_texto(html, "x.html")
    assert "Pagamento de dividendos" in texto
    assert "h1" not in texto.lower()
    assert avisos == []


def test_pdf_sem_biblioteca(monkeypatch) -> None:
    import builtins

    real_import = builtins.__import__

    def falso(name, *args, **kwargs):
        if name == "pypdf" or name.startswith("pypdf."):
            raise ImportError("no pypdf")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", falso)
    texto, avisos = extrair_texto(b"%PDF-1.7 ficticio", "doc.pdf")
    assert texto == ""
    assert any("pypdf" in a for a in avisos)

"""Gera, sem rede e sem chave da API, os exemplos com texto do documento.

Uso: python examples/gerar_exemplos_com_documento.py
"""

from datetime import date
from pathlib import Path

from fatos_relevantes_grok import Digest, FatoRelevante, MockGrokClient
from fatos_relevantes_grok.analise import resumir_fato

AQUI = Path(__file__).parent
CASOS = [
    ("aurora-jcp", "Pagamento de Juros sobre Capital Proprio (JCP)", date(2026, 3, 11)),
    ("aurora-dividendos", "Dividendos extraordinarios", date(2026, 4, 20)),
]

for nome, assunto, entrega in CASOS:
    fato = FatoRelevante(
        cnpj_companhia="12.345.678/0001-90",
        nome_companhia="COMPANHIA FICTICIA AURORA S.A.",
        categoria="Fato Relevante",
        assunto=assunto,
        data_entrega=entrega,
        link_download=f"https://example.invalid/doc/{nome}",
    )
    texto = (AQUI / f"{nome}-documento.txt").read_text(encoding="utf-8")
    item = resumir_fato(fato, MockGrokClient(), texto_documento=texto)
    digest = Digest(fatos=(item,), filtro="Aurora (com texto do documento)")
    (AQUI / "output" / f"{nome}-com-documento.md").write_text(digest.markdown(), encoding="utf-8")
    (AQUI / "output" / f"{nome}-com-documento.json").write_text(digest.json() + "\n", encoding="utf-8")
    print(nome, item.impacto, item.horizonte, item.magnitude)

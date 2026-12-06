"""fatos-relevantes-grok: resumo de fatos relevantes da B3 com a API do Grok."""

from fatos_relevantes_grok.analise import resumir, resumir_fatos
from fatos_relevantes_grok.client import HttpGrokClient, MockGrokClient
from fatos_relevantes_grok.modelos import HORIZONTES, IMPACTOS, TIPOS_EVENTO, Digest, FatoRelevante, ResumoFato
from fatos_relevantes_grok.tickers import Empresa, resolver

__version__ = "0.2.0"
__all__ = [
    "Digest",
    "Empresa",
    "FatoRelevante",
    "HORIZONTES",
    "HttpGrokClient",
    "IMPACTOS",
    "MockGrokClient",
    "ResumoFato",
    "TIPOS_EVENTO",
    "resolver",
    "resumir",
    "resumir_fatos",
    "__version__",
]

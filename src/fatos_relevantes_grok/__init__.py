"""fatos-relevantes-grok: resumo de fatos relevantes da B3 com a API do Grok."""

from fatos_relevantes_grok.analise import resumir, resumir_fatos
from fatos_relevantes_grok.client import HttpGrokClient, MockGrokClient
from fatos_relevantes_grok.modelos import HORIZONTES, IMPACTOS, MAGNITUDES, TIPOS_EVENTO, Digest, FatoRelevante, ResumoFato
from fatos_relevantes_grok.tickers import Empresa, resolver

__version__ = "0.3.0"
__all__ = [
    "Digest",
    "Empresa",
    "FatoRelevante",
    "HORIZONTES",
    "HttpGrokClient",
    "IMPACTOS",
    "MAGNITUDES",
    "MockGrokClient",
    "ResumoFato",
    "TIPOS_EVENTO",
    "resolver",
    "resumir",
    "resumir_fatos",
    "__version__",
]

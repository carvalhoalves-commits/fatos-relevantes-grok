"""Carrega o prompt de resumo empacotado com a biblioteca."""

from __future__ import annotations

from importlib import resources


def carregar_prompt() -> str:
    """Devolve o texto do prompt de resumo de fatos relevantes."""
    caminho = resources.files("fatos_relevantes_grok.prompts").joinpath("resumo.txt")
    return caminho.read_text(encoding="utf-8").strip() + "\n"

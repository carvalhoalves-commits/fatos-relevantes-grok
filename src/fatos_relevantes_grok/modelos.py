"""Estruturas de dados dos fatos relevantes e do resumo."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

TIPOS_EVENTO = (
    "dividendos/JCP",
    "M&A",
    "guidance",
    "resultado",
    "governança",
    "dívida",
    "outros",
)

IMPACTOS = ("positivo", "negativo", "neutro", "incerto")
"""Efeito potencial sobre o valor intrínseco por ação ou o caixa do acionista
(não sobre a reação do preço da ação)."""

MAGNITUDES = ("baixa", "média", "alta", "não_quantificável")
"""Tamanho do efeito, ancorado em número do documento (R$ por ação, % do PL ou
do valor de mercado). Sem número, "não_quantificável"."""

HORIZONTES = ("curto", "médio", "longo", "indefinido")
"""Prazo em que o efeito tende a se materializar: curto (até 12 meses),
médio (1 a 3 anos), longo (mais de 3 anos) ou indefinido."""


def _data_iso(valor: date | None) -> str | None:
    return valor.isoformat() if valor else None


@dataclass(frozen=True)
class FatoRelevante:
    """Um registro de fato relevante (ou outro documento IPE) da CVM."""

    cnpj_companhia: str
    nome_companhia: str
    codigo_cvm: str = ""
    data_referencia: date | None = None
    categoria: str = ""
    tipo: str = ""
    especie: str = ""
    assunto: str = ""
    data_entrega: date | None = None
    tipo_apresentacao: str = ""
    protocolo_entrega: str = ""
    versao: int | None = None
    link_download: str = ""

    def para_dicionario(self) -> dict[str, Any]:
        return {
            "cnpj_companhia": self.cnpj_companhia,
            "nome_companhia": self.nome_companhia,
            "codigo_cvm": self.codigo_cvm,
            "data_referencia": _data_iso(self.data_referencia),
            "categoria": self.categoria,
            "tipo": self.tipo,
            "especie": self.especie,
            "assunto": self.assunto,
            "data_entrega": _data_iso(self.data_entrega),
            "tipo_apresentacao": self.tipo_apresentacao,
            "protocolo_entrega": self.protocolo_entrega,
            "versao": self.versao,
            "link_download": self.link_download,
        }


@dataclass(frozen=True)
class ResumoFato:
    """Resumo estruturado de um fato relevante, produzido pelo Grok ou pelo mock."""

    fato: FatoRelevante
    resumo: str = ""
    tipo_evento: str = "outros"
    impacto: str = "incerto"
    justificativa_impacto: str = ""
    horizonte: str = "indefinido"
    magnitude: str = "não_quantificável"
    evidencia: str = ""
    evidencia_conferida: bool | None = None
    pontos_de_atencao: tuple[str, ...] = ()
    texto_documento: str | None = None
    avisos: tuple[str, ...] = field(default_factory=tuple)

    def para_dicionario(self) -> dict[str, Any]:
        return {
            "fato": self.fato.para_dicionario(),
            "resumo": self.resumo,
            "tipo_evento": self.tipo_evento,
            "impacto": self.impacto,
            "justificativa_impacto": self.justificativa_impacto,
            "horizonte": self.horizonte,
            "magnitude": self.magnitude,
            "evidencia": self.evidencia,
            "evidencia_conferida": self.evidencia_conferida,
            "pontos_de_atencao": list(self.pontos_de_atencao),
            "texto_documento_disponivel": bool(self.texto_documento),
            "avisos": list(self.avisos),
        }


@dataclass(frozen=True)
class Digest:
    """Conjunto de resumos de fatos relevantes, em Markdown e em JSON."""

    fatos: tuple[ResumoFato, ...] = ()
    de: date | None = None
    ate: date | None = None
    filtro: str | None = None
    avisos: tuple[str, ...] = field(default_factory=tuple)

    def para_dicionario(self) -> dict[str, Any]:
        return {
            "de": _data_iso(self.de),
            "ate": _data_iso(self.ate),
            "filtro": self.filtro,
            "quantidade": len(self.fatos),
            "fatos": [item.para_dicionario() for item in self.fatos],
            "avisos": list(self.avisos),
            "disclaimer": (
                "Não constitui recomendação de investimento, relatório de análise "
                "ou consultoria nos termos da Resolução CVM nº 20/2021. Confira o "
                "documento original publicado pela companhia."
            ),
        }

    def json(self, *, indent: int = 2) -> str:
        import json

        return json.dumps(self.para_dicionario(), ensure_ascii=False, indent=indent)

    def markdown(self) -> str:
        linhas = [
            "# Digest de fatos relevantes",
            "",
        ]
        if self.de or self.ate:
            inicio = self.de.isoformat() if self.de else "…"
            fim = self.ate.isoformat() if self.ate else "…"
            linhas.append(f"- **Período (data de entrega na CVM):** {inicio} a {fim}")
        if self.filtro:
            linhas.append(f"- **Filtro:** {self.filtro}")
        linhas.append(f"- **Quantidade:** {len(self.fatos)}")
        linhas.append("")
        if not self.fatos:
            linhas.append("Nenhum fato relevante encontrado com os filtros informados.")
        for i, item in enumerate(self.fatos, start=1):
            fato = item.fato
            data = fato.data_entrega.isoformat() if fato.data_entrega else "sem data"
            linhas.extend(
                [
                    f"## {i}. {fato.nome_companhia} — {data}",
                    "",
                    f"- **CNPJ:** {fato.cnpj_companhia}",
                    f"- **Assunto (CVM):** {fato.assunto or 'não informado'}",
                    f"- **Protocolo:** {fato.protocolo_entrega or 'não informado'}",
                    f"- **Tipo do evento:** {item.tipo_evento}",
                    f"- **Possível impacto para o acionista:** {item.impacto} "
                    "(valor intrínseco/caixa, não preço)",
                    f"- **Horizonte:** {item.horizonte}",
                    f"- **Magnitude:** {item.magnitude.replace('_', ' ')}",
                    "",
                    "### Resumo",
                    "",
                    item.resumo.strip() or "_Resumo não disponível._",
                    "",
                    "### Justificativa do impacto",
                    "",
                    item.justificativa_impacto.strip() or "_Não informada._",
                    "",
                ]
            )
            if item.evidencia:
                if item.evidencia_conferida is True:
                    selo = " (trecho conferido no documento)"
                elif item.evidencia_conferida is False:
                    selo = " (**não localizado** no texto do documento; confira)"
                else:
                    selo = ""
                linhas.append(f"**Evidência{selo}:** “{item.evidencia}”")
                linhas.append("")
            if item.pontos_de_atencao:
                linhas.append("### Pontos de atenção")
                linhas.append("")
                for ponto in item.pontos_de_atencao:
                    linhas.append(f"- {ponto}")
                linhas.append("")
            if fato.link_download:
                linhas.append(f"[Documento na CVM]({fato.link_download})")
                linhas.append("")
            if item.avisos:
                linhas.append("Avisos:")
                for aviso in item.avisos:
                    linhas.append(f"- {aviso}")
                linhas.append("")

        if self.avisos:
            linhas.append("## Avisos gerais")
            linhas.append("")
            for aviso in self.avisos:
                linhas.append(f"- {aviso}")
            linhas.append("")

        linhas.extend(
            [
                "---",
                "",
                "**Aviso:** este digest **não é recomendação de investimento**, "
                "relatório de análise nem consultoria prevista na Resolução CVM "
                "nº 20/2021. Os textos são gerados por um modelo de linguagem e "
                "podem conter erros ou omissões. Confira o documento original "
                "publicado pela companhia nos sistemas da CVM/B3 antes de qualquer "
                "decisão. Os metadados vêm dos [dados abertos da CVM]("
                "https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe) (conjunto IPE).",
                "",
            ]
        )
        return "\n".join(linhas)

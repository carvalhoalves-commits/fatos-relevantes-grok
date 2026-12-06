import json
from datetime import date
from pathlib import Path

import pytest

from fatos_relevantes_grok.analise import conferir_evidencia, resumir, resumir_fato
from fatos_relevantes_grok.client import MockGrokClient
from fatos_relevantes_grok.modelos import Digest, FatoRelevante
from fatos_relevantes_grok.prompt import carregar_prompt

FIXTURE = Path(__file__).parent / "fixtures" / "ipe_ficticio.csv"


def test_prompt_empacotado() -> None:
    texto = carregar_prompt()
    assert "JSON" in texto
    assert "tipo_evento" in texto
    assert "pontos_de_atencao" in texto
    assert "Resolução CVM" in texto or "Resolucao CVM" in texto or "CVM nº 20" in texto or "CVM n" in texto


def test_pipeline_com_resposta_injetada() -> None:
    fato = FatoRelevante(
        cnpj_companhia="12.345.678/0001-90",
        nome_companhia="COMPANHIA FICTICIA AURORA S.A.",
        assunto="Pagamento de JCP",
        data_entrega=date(2026, 3, 11),
        categoria="Fato Relevante",
        protocolo_entrega="ABC",
        link_download="https://example.invalid/doc",
    )
    cliente = MockGrokClient(
        {
            "resumo": "A Aurora anunciou o pagamento de JCP.\nValor e datas devem ser conferidos no original.",
            "tipo_evento": "dividendos/JCP",
            "impacto": "positivo",
            "horizonte": "curto",
            "evidencia": "R$ 0,10 por ação",
            "justificativa_impacto": "Distribuição de proventos (\u201cR$ 0,10 por ação\u201d) entra no caixa do acionista.",
            "pontos_de_atencao": ["Conferir valor por ação."],
            "avisos": [],
        }
    )
    texto = "A Aurora pagará JCP no valor de R$ 0,10 por ação."
    resultado = resumir_fato(fato, cliente, texto_documento=texto, avisos_documento=["sem texto"])
    assert resultado.tipo_evento == "dividendos/JCP"
    assert resultado.impacto == "positivo"
    assert resultado.horizonte == "curto"
    assert resultado.evidencia_conferida is True
    assert "sem texto" in resultado.avisos
    assert "system" in {m["role"] for m in cliente.chamadas[0]}
    assert "JCP" in resultado.resumo


def test_json_em_cerca_e_tipo_invalido() -> None:
    fato = FatoRelevante(cnpj_companhia="1", nome_companhia="X", assunto="Y")
    cliente = MockGrokClient(
        '```json\n{"resumo": "ok", "tipo_evento": "desconhecido",'
        ' "impacto": "talvez", "justificativa_impacto": "n/a",'
        ' "pontos_de_atencao": [], "avisos": []}\n```'
    )
    resultado = resumir_fato(fato, cliente)
    assert resultado.resumo == "X: ok"
    assert resultado.tipo_evento == "outros"
    assert resultado.impacto == "incerto"
    assert any("outros" in a for a in resultado.avisos)


def test_digest_offline_do_fixture() -> None:
    digest = resumir(
        cliente=MockGrokClient(),
        arquivo=FIXTURE,
        de=date(2026, 3, 1),
        ate=date(2026, 4, 30),
        nome="Aurora",
        baixar_documentos=False,
        limite=20,
        filtro="Aurora",
    )
    assert len(digest.fatos) == 2
    tipos = {item.tipo_evento for item in digest.fatos}
    assert "dividendos/JCP" in tipos
    assert "guidance" in tipos
    md = digest.markdown()
    assert "AURORA" in md
    assert "não é recomendação de investimento" in md.lower() or "nao e recomendacao" in md.lower() or "não é recomendação" in md
    carga = json.loads(digest.json())
    assert carga["quantidade"] == 2
    assert "Resolução CVM nº 20" in carga["disclaimer"] or "20/2021" in carga["disclaimer"]


def test_limite() -> None:
    digest = resumir(
        cliente=MockGrokClient(),
        arquivo=FIXTURE,
        de=date(2026, 1, 1),
        ate=date(2026, 12, 31),
        baixar_documentos=False,
        limite=1,
    )
    assert len(digest.fatos) == 1
    assert digest.avisos


def test_json_invalido() -> None:
    fato = FatoRelevante(cnpj_companhia="1", nome_companhia="X")
    with pytest.raises(ValueError, match="JSON"):
        resumir_fato(fato, MockGrokClient("isto não é json"))


# --- Melhorias sugeridas pelo @grok (https://x.com/grok/status/2129701505829671206)

FATO = FatoRelevante(cnpj_companhia="1", nome_companhia="COMPANHIA FICTICIA AURORA S.A.", assunto="JCP")
TEXTO_JCP = (Path(__file__).parent / "fixtures" / "aurora_jcp.txt").read_text(encoding="utf-8")


def test_prompt_traz_horizonte_evidencia_e_valor_intrinseco() -> None:
    texto = carregar_prompt()
    assert '"horizonte"' in texto
    for opcao in ("curto", "médio", "longo", "indefinido"):
        assert f'"{opcao}"' in texto
    assert '"evidencia"' in texto and "LITERAL" in texto
    assert "VALOR INTRÍNSECO" in texto
    assert "NÃO se refere à reação" in texto


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [("curto", "curto"), ("Médio", "médio"), ("medio", "médio"), ("longo prazo", "longo"),
     ("", "indefinido"), ("amanhã", "indefinido")],
)
def test_horizonte_normalizado(bruto: str, esperado: str) -> None:
    cliente = MockGrokClient({"resumo": "x", "tipo_evento": "outros", "impacto": "neutro", "horizonte": bruto})
    resultado = resumir_fato(FATO, cliente)
    assert resultado.horizonte == esperado
    if bruto == "amanhã":
        assert any("Horizonte desconhecido" in a for a in resultado.avisos)


def test_impacto_direcional_sem_evidencia_vira_incerto() -> None:
    cliente = MockGrokClient({"resumo": "x", "tipo_evento": "M&A", "impacto": "negativo", "evidencia": ""})
    resultado = resumir_fato(FATO, cliente, texto_documento=TEXTO_JCP)
    assert resultado.impacto == "incerto"
    assert any("sem evidência" in a for a in resultado.avisos)


def test_evidencia_inventada_gera_aviso() -> None:
    cliente = MockGrokClient(
        {"resumo": "x", "tipo_evento": "dividendos/JCP", "impacto": "positivo",
         "evidencia": "R$ 5,00 por ação"}
    )
    resultado = resumir_fato(FATO, cliente, texto_documento=TEXTO_JCP)
    assert resultado.evidencia_conferida is False
    assert any("não foi localizada" in a for a in resultado.avisos)
    assert "não localizado" in Digest(fatos=(resultado,)).markdown()


def test_evidencia_conferida_ignora_quebras_de_linha() -> None:
    assert conferir_evidencia("valor de\nR$ 0,10   por ação", TEXTO_JCP) is True
    assert conferir_evidencia("qualquer coisa", None) is None


def test_mock_offline_cita_trecho_do_documento() -> None:
    resultado = resumir_fato(FATO, MockGrokClient(), texto_documento=TEXTO_JCP)
    assert resultado.tipo_evento == "dividendos/JCP"
    assert resultado.impacto == "positivo"
    assert resultado.horizonte == "curto"
    assert "R$ 0,10" in resultado.evidencia
    assert resultado.evidencia_conferida is True
    assert resultado.evidencia.rstrip('.') in resultado.justificativa_impacto
    assert "não à reação do preço" in resultado.justificativa_impacto
    dados = resultado.para_dicionario()
    assert dados["horizonte"] == "curto" and dados["evidencia_conferida"] is True


def test_mock_offline_sem_documento_nao_afirma_direcao() -> None:
    resultado = resumir_fato(FATO, MockGrokClient(), texto_documento=None)
    assert resultado.impacto == "incerto"
    assert resultado.evidencia == ""


# --- Segunda rodada de sugestões do @grok (https://x.com/grok/status/2129706160299065377)

FATO_DATADO = FatoRelevante(
    cnpj_companhia="1", nome_companhia="COMPANHIA FICTICIA AURORA S.A.", assunto="JCP",
    data_entrega=date(2026, 3, 11),
)
TEXTO_PCT = (
    "A Companhia Fictícia Aurora aprovou dividendos de R$ 120 milhões, equivalentes a "
    "3,5% do patrimônio líquido. Pagamento em 30 dias."
)


def test_prompt_traz_magnitude_e_inicio_do_resumo() -> None:
    texto = carregar_prompt()
    assert '"magnitude"' in texto
    for opcao in ("baixa", "média", "alta", "não_quantificável"):
        assert f'"{opcao}"' in texto
    assert "NOME DA COMPANHIA (AAAA-MM-DD)" in texto
    assert "dispositivo" not in texto  # o typo apontado não existe no prompt


def test_magnitude_ancorada_em_numero_conferido() -> None:
    cliente = MockGrokClient({"resumo": "COMPANHIA FICTICIA AURORA S.A. (2026-03-11): x",
                              "tipo_evento": "dividendos/JCP", "impacto": "positivo",
                              "magnitude": "média", "evidencia": "3,5% do patrimônio líquido"})
    resultado = resumir_fato(FATO_DATADO, cliente, texto_documento=TEXTO_PCT)
    assert resultado.magnitude == "média"
    assert not any("Magnitude" in a for a in resultado.avisos)
    assert resultado.para_dicionario()["magnitude"] == "média"


@pytest.mark.parametrize(
    ("evidencia", "texto"),
    [("dividendos relevantes", TEXTO_PCT),           # sem número
     ("9,9% do patrimônio líquido", TEXTO_PCT),      # número inventado
     ("3,5% do patrimônio líquido", None)],          # sem documento para conferir
)
def test_magnitude_sem_numero_conferido_vira_nao_quantificavel(evidencia, texto) -> None:
    cliente = MockGrokClient({"resumo": "x", "tipo_evento": "dividendos/JCP", "impacto": "neutro",
                              "magnitude": "alta", "evidencia": evidencia})
    resultado = resumir_fato(FATO_DATADO, cliente, texto_documento=texto)
    assert resultado.magnitude == "não_quantificável"
    assert any("Magnitude 'alta'" in a for a in resultado.avisos)


def test_magnitude_desconhecida() -> None:
    cliente = MockGrokClient({"resumo": "x", "tipo_evento": "outros", "impacto": "neutro", "magnitude": "enorme"})
    resultado = resumir_fato(FATO_DATADO, cliente)
    assert resultado.magnitude == "não_quantificável"
    assert any("Magnitude desconhecida" in a for a in resultado.avisos)


def test_resumo_comeca_com_companhia_e_data() -> None:
    cliente = MockGrokClient({"resumo": "Pagará JCP.", "tipo_evento": "dividendos/JCP", "impacto": "neutro"})
    resultado = resumir_fato(FATO_DATADO, cliente)
    assert resultado.resumo.startswith("COMPANHIA FICTICIA AURORA S.A. (2026-03-11): ")
    assert any("Resumo ajustado" in a for a in resultado.avisos)
    ok = MockGrokClient({"resumo": "COMPANHIA FICTICIA AURORA S.A. (2026-03-11): pagará JCP.",
                         "tipo_evento": "dividendos/JCP", "impacto": "neutro"})
    resultado = resumir_fato(FATO_DATADO, ok)
    assert not any("Resumo ajustado" in a for a in resultado.avisos)


def test_mock_offline_magnitude_e_inicio() -> None:
    resultado = resumir_fato(FATO_DATADO, MockGrokClient(), texto_documento=TEXTO_PCT)
    assert resultado.magnitude == "média"
    assert resultado.resumo.startswith("COMPANHIA FICTICIA AURORA S.A. (2026-03-11):")
    sem_pct = resumir_fato(FATO_DATADO, MockGrokClient(), texto_documento=TEXTO_JCP)
    assert sem_pct.magnitude == "não_quantificável"  # R$ por ação sem base de comparação

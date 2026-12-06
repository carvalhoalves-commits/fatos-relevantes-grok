import json
from datetime import date
from pathlib import Path

import pytest

from fatos_relevantes_grok.analise import resumir, resumir_fato
from fatos_relevantes_grok.client import MockGrokClient
from fatos_relevantes_grok.modelos import FatoRelevante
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
            "justificativa_impacto": "Distribuição de proventos tende a favorecer o acionista.",
            "pontos_de_atencao": ["Conferir valor por ação."],
            "avisos": [],
        }
    )
    resultado = resumir_fato(fato, cliente, texto_documento=None, avisos_documento=["sem texto"])
    assert resultado.tipo_evento == "dividendos/JCP"
    assert resultado.impacto == "positivo"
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
    assert resultado.resumo == "ok"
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

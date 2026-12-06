# fatos-relevantes-grok

[![CI](https://github.com/carvalhoalves-commits/fatos-relevantes-grok/actions/workflows/ci.yml/badge.svg)](https://github.com/carvalhoalves-commits/fatos-relevantes-grok/actions/workflows/ci.yml) ![Python](https://img.shields.io/badge/python-3.9%2B-blue) [![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE) ![Built with Grok](https://img.shields.io/badge/built%20with-Grok%20(xAI)-black)

**Turns Brazilian listed companies' material-fact filings (CVM open data) into a structured digest with the Grok API.**

### The problem
Every day, B3-listed companies file *fatos relevantes* (material facts) with the CVM, Brazil's SEC. They are long PDFs in legal Portuguese. Investors and lawyers need to know quickly: what happened, what kind of event it is, and whether it may matter to shareholders.

### How Grok is used
1. Downloads the official **CVM IPE open dataset** (`dados.cvm.gov.br`), filters material facts by ticker (PETR4, VALE3, BBAS3, ITUB4…), CNPJ or company name and date, with local cache and retries.
2. Optionally extracts the filing text (PDF via `pypdf`).
3. Sends it to **Grok (`grok-4.7`) via the xAI Chat Completions API** with `response_format: json_object` and a packaged prompt ([`prompts/resumo.txt`](src/fatos_relevantes_grok/prompts/resumo.txt)) asking for a ≤5-line summary, event type, possible shareholder impact (on **intrinsic value per share or shareholder cash, not price reaction**), a **time horizon** (`curto`/`médio`/`longo`/`indefinido`), a **magnitude** grounded in a number from the filing, the **literal excerpt or number from the filing that supports it**, a justification quoting that evidence, and caveats.
4. **Validates Grok's answer locally:** the cited evidence must appear verbatim in the filing text (whitespace/case-insensitive), otherwise the digest flags it; a `positivo`/`negativo` call with no evidence is downgraded to `incerto`.
5. Outputs a Markdown digest and JSON. An **offline mode** uses a local heuristic classifier so it runs without a key.

### Try it in 30 seconds (no API key needed)
```bash
git clone https://github.com/carvalhoalves-commits/fatos-relevantes-grok.git && cd fatos-relevantes-grok
python -m pip install -e ".[dev]"
fatos-relevantes-grok resumir --offline --sem-documento --arquivo examples/ipe-ficticio.csv \
  --de 2026-03-01 --ate 2026-04-30 --empresa Aurora --markdown
# live data + Grok: export XAI_API_KEY=... && fatos-relevantes-grok resumir --ticker VALE3 --de 2026-11-01
```
Sample digest (fictitious data): [`examples/output/aurora-digest.md`](examples/output/aurora-digest.md) · JSON: [`aurora-digest.json`](examples/output/aurora-digest.json) · with filing text and verified evidence: [`aurora-jcp-com-documento.md`](examples/output/aurora-jcp-com-documento.md) · with magnitude from % of equity: [`aurora-dividendos-com-documento.md`](examples/output/aurora-dividendos-com-documento.md)

### Changelog: improved with feedback from @grok
**v0.3.0** — second round of [suggestions from @grok](https://x.com/grok/status/2129706160299065377):
1. New `magnitude` field: `baixa` | `média` | `alta` | `não_quantificável`. It must be grounded in a number from the filing (R$ per share, % of equity or market value); the code downgrades it to `não_quantificável` unless the cited evidence contains a number found verbatim in the document.
2. The `resumo` now always starts with the company name and the CVM filing date (`NAME (YYYY-MM-DD): …`), enforced by the code.
3. The reported "dispositivo" → "positivo" typo was checked: that word does not appear in the prompt or anywhere in the repo (a test guards it).

**v0.2.0** — I asked [@grok](https://x.com/grok/status/2129701505829671206) on X how to improve the impact prompt. All three suggestions are implemented:
1. New `horizonte` field: `curto` | `médio` | `longo` | `indefinido`.
2. The justification must cite the concrete excerpt or number from the filing (`evidencia`), which the code checks against the document text.
3. `positivo`/`negativo` now explicitly mean the potential effect on intrinsic value or shareholder cash, not the stock-price reaction.

### Built with Grok
Designed, coded, tested and documented together with Grok (Grok Bot).

> **Not investment advice** (CVM Resolution 20/2021). Always read the original filing. Full documentation in Portuguese below.

---

## Português

Biblioteca e ferramenta de linha de comando em Python 3 que busca **fatos
relevantes** de companhias abertas nos [dados abertos da CVM](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe)
(conjunto IPE — Documentos periódicos e eventuais), opcionalmente lê o texto
do documento ligado ao registro e pede à **API do Grok** (xAI) um resumo
estruturado em português: até cinco linhas, tipo do evento, possível impacto
para o acionista (sobre o valor intrínseco ou o caixa, não sobre o preço),
horizonte (curto, médio, longo ou indefinido), magnitude (baixa, média, alta ou
não quantificável, sempre ancorada em número do documento), evidência literal do documento
conferida pelo código, justificativa que cita essa evidência e pontos de
atenção. O resumo sempre começa com o nome da companhia e a data de entrega.
As versões 0.2.0 e 0.3.0 incorporaram sugestões do @grok
([1](https://x.com/grok/status/2129701505829671206), [2](https://x.com/grok/status/2129706160299065377)).

O resultado sai em um digest Markdown e em JSON. O modo `--offline` não chama
a API: usa um classificador local, útil para testes e para o CSV fictício
deste repositório.

**Este programa não é recomendação de investimento.** Não constitui relatório
de análise nem consultoria prevista na Resolução CVM nº 20/2021. Os resumos
são gerados por um modelo de linguagem (ou, no modo offline, por regras
heurísticas) e podem conter erros. Confira o documento original publicado
pela companhia nos sistemas da CVM/B3 antes de qualquer decisão.


## Dados da CVM

Os arquivos anuais estão em:

`https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_YYYY.zip`

Dentro de cada ZIP há o CSV `ipe_cia_aberta_YYYY.csv` (ISO-8859-1, separado
por ponto e vírgula). A ferramenta filtra a categoria `Fato Relevante` e a
**data de entrega** no intervalo pedido. Também aceita CNPJ, nome da
companhia ou um ticker conhecido (PETR4, VALE3, BBAS3, ITUB4 e outros
tickers líquidos mapeados no código). O mapa de tickers é um recorte de
conveniência, conferido no IPE 2026; o CNPJ é a chave oficial.

O download do ZIP e, se pedido, do PDF no `Link_Download` usa cache local,
tempo limite e novas tentativas em erros transitórios. A extração de texto
de PDF é opcional e depende do pacote `pypdf` (`pip install 'fatos-relevantes-grok[pdf]'`).

Metadados: [dicionário IPE](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/META/meta_ipe_cia_aberta.txt).
Os dados da CVM são publicados sob a licença ODbL.

## Instalação

É preciso o Python 3.9 ou superior.

```bash
git clone https://github.com/carvalhoalves-commits/fatos-relevantes-grok.git
cd fatos-relevantes-grok
python -m pip install -e ".[dev]"
# opcional, para ler PDFs:
python -m pip install -e ".[pdf]"
```

Para o modo online, defina a chave da API do Grok (xAI), obtida em
[console.x.ai](https://console.x.ai):

```bash
export XAI_API_KEY="sua-chave"
```

Não grave a chave no repositório. O arquivo `.env` está no `.gitignore`.

O modelo padrão é `grok-4.7`. Para trocar:

```bash
export XAI_MODEL="grok-4.7"
# ou
fatos-relevantes-grok resumir --model grok-4.7 --de 2026-01-01 --ticker PETR4
```

## Uso na linha de comando

```bash
# Fatos de uma companhia no período (chama a API do Grok)
fatos-relevantes-grok resumir --de 2026-01-01 --ate 2026-03-31 --ticker PETR4

# Por CNPJ ou por nome
fatos-relevantes-grok resumir --de 2026-01-01 --cnpj 33.000.167/0001-01
fatos-relevantes-grok resumir --de 2026-01-01 --empresa Petrobras

# Sem baixar o PDF; apenas metadados da CVM
fatos-relevantes-grok resumir --de 2026-01-01 --ticker VALE3 --sem-documento

# CSV local, sem rede (recomendado para o exemplo fictício)
fatos-relevantes-grok resumir --offline --sem-documento \
  --arquivo examples/ipe-ficticio.csv \
  --de 2026-03-01 --ate 2026-04-30 --empresa Aurora --markdown

# Apenas JSON
fatos-relevantes-grok resumir --offline --arquivo examples/ipe-ficticio.csv \
  --de 2026-03-01 --ate 2026-04-30 --json
```

Códigos de saída: `0` sucesso; `2` erro de uso ou de dados; `1` falha na API.
O padrão `--limite 20` evita mandar dezenas de documentos à API de uma vez;
use `--limite 0` para não limitar.

## Uso como biblioteca

```python
import os
from datetime import date
from fatos_relevantes_grok import HttpGrokClient, MockGrokClient, resolver, resumir

# Modo offline, CSV local, sem rede
digest = resumir(
    cliente=MockGrokClient(),
    arquivo="examples/ipe-ficticio.csv",
    de=date(2026, 3, 1),
    ate=date(2026, 4, 30),
    nome="Aurora",
    baixar_documentos=False,
)
print(digest.markdown())
print(digest.json())

# Modo online
empresa = resolver("BBAS3")
cliente = HttpGrokClient(api_key=os.environ["XAI_API_KEY"])
digest = resumir(
    cliente=cliente,
    de=date(2026, 1, 1),
    ate=date(2026, 3, 31),
    empresa=empresa,
)
```

A chamada HTTP vai para `https://api.x.ai/v1/chat/completions`, com
`response_format: json_object`, tentativas em caso de erro transitório
(HTTP 429/5xx ou tempo esgotado) e tempo limite configurável
(`--timeout`, `--retries`).

## Aviso (Resolução CVM nº 20/2021)

O output desta ferramenta **não é recomendação de investimento**, relatório
de análise de valores mobiliários nem consultoria, nos termos da Resolução
CVM nº 20/2021. Não recomenda compra, venda ou manutenção de qualquer valor
mobiliário. Quem utiliza o programa é responsável por conferir o fato
relevante original e, se for o caso, consultar um profissional habilitado.

## Feito com Grok

Este projeto foi desenvolvido com a ajuda do Grok (assistente Grok Bot): a
concepção da ferramenta, o prompt de resumo (refinado na versão 0.2.0 por
[sugestão do @grok](https://x.com/grok/status/2129701505829671206): campo de
horizonte, evidência literal do documento e impacto medido pelo valor
intrínseco ou caixa do acionista, não pelo preço), a integração com a API do Grok
(xAI), a leitura dos dados abertos da CVM, os testes e a documentação foram
elaborados em colaboração com o assistente. Em modo online, a própria
ferramenta consulta a API do Grok para resumir cada fato; a busca e a
filtragem dos registros da CVM são locais. A decisão de investimento, se
houver, permanece exclusivamente com o usuário.

## Licença

[MIT](LICENSE) © 2026 Rafael Carvalho-Alves

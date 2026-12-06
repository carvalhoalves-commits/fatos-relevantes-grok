# Exemplos

O arquivo `ipe-ficticio.csv` contém registros **inteiramente fictícios**
(companhias, CNPJs, protocolos e links inventados). Serve só para demonstrar
o uso da ferramenta, sem acessar a rede da CVM.

```bash
fatos-relevantes-grok resumir --offline --sem-documento \
  --arquivo examples/ipe-ficticio.csv \
  --de 2026-03-01 --ate 2026-04-30 \
  --empresa Aurora --markdown
```

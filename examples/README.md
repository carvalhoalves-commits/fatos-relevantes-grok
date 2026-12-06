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

`aurora-jcp-documento.txt` é o texto (fictício) do comunicado de JCP. O
resultado em [`output/aurora-jcp-com-documento.md`](output/aurora-jcp-com-documento.md)
mostra o horizonte, a evidência literal conferida no documento e o impacto
medido pelo valor intrínseco ou caixa do acionista (versão 0.2.0, por sugestão
do [@grok](https://x.com/grok/status/2129701505829671206)). Sem o texto do
documento, como no digest acima, o impacto fica "incerto".

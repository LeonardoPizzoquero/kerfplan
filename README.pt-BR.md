# kerfplan

[![PyPI](https://img.shields.io/pypi/v/kerfplan)](https://pypi.org/project/kerfplan/)

**Planos de corte de barras, tubos e perfis que desperdiçam menos, para pequenas indústrias e seus agentes de IA.**

[English](README.md) · **Experimente no navegador: [kerfplan.leonardopizzoquero.dev](https://kerfplan.leonardopizzoquero.dev)**

Uma serralheria, vidraçaria ou marcenaria recebe um pedido ("10 peças de 1200
mm, 25 de 850 mm...") e precisa cortar tudo de barras de 6 metros. Quase sempre
o plano é feito à mão ou com o algoritmo mais simples que existe. O kerfplan
planeja com as regras reais da produção:

- **espessura da serra** (o *kerf*): cada corte consome alguns milímetros
- **retalhos que já estão no estoque**, usados primeiro quando dão o mesmo resultado
- **sobras reaproveitáveis**: acima de um tamanho mínimo, voltam ao estoque e não contam como sucata
- **vários tamanhos de barra** ao mesmo tempo
- um **mínimo comprovado**: quando o plano chega nele, a ferramenta avisa que não dá para fazer melhor

## Resultado

Em 19 pedidos de teste, o método mais comum (FFD) usou **42 barras a mais** que
o mínimo comprovado. O kerfplan usou **20**, ou seja, **52% menos barras
desperdiçadas**. A melhoria final foi descoberta com o
[evolab](https://github.com/LeonardoPizzoquero/evolab), num loop de evolução de
algoritmos com IA.

## No navegador

O site [kerfplan.leonardopizzoquero.dev](https://kerfplan.leonardopizzoquero.dev) vem da pasta [`web/`](web/): você informa um pedido de barras ou de chapas e recebe o plano desenhado
em escala, sob uma trena (nas chapas, cada plano de corte com as peças, a serra, o refilo e o
maior retalho), para baixar em CSV ou imprimir para a serra. O cálculo é uma versão
em TypeScript desta biblioteca, e o CI confere que as duas dão exatamente os mesmos planos.
Nada é enviado para servidor.

## Instalação

```bash
pip install "kerfplan[mcp]"   # ou só: pip install kerfplan
```

## Uso

A interface é em inglês. Para a saída em português, use `--lang pt-BR` ou
defina a variável de ambiente `KERFPLAN_LANG=pt-BR`.

```bash
kerfplan plan --stock 6000 --offcut 2400x3 \
  --piece 1200x10:montante --piece 850x25 --piece 430x40 --piece 2300x6 \
  --kerf 3 --min-leftover 300 --lang pt-BR
```

```
Plano de corte: 13 barras, aproveitamento de 95,6%
  Barras usadas: 10 × 6000, 3 × retalho 2400
  Sucata: 776 mm | sobras reaproveitáveis: 1.970 mm | perda na serra: 204 mm
  ...
```

| Opção | Significado |
|---|---|
| `--stock 6000` | barra nova de 6000 mm, sem limite. Use `6000x20` se só houver 20 |
| `--offcut 2400x3` | retalhos em estoque (3 de 2,4 m), usados primeiro |
| `--piece 1200x10:montante` | 10 peças de 1200 mm, com um rótulo opcional |
| `--pieces-csv pedido.csv` | lê o pedido de uma planilha (comprimento; quantidade; rótulo) |
| `--kerf 3` | espessura da serra em mm |
| `--min-leftover 300` | sobras a partir de 300 mm voltam ao estoque |
| `--csv-out plano.csv` | salva o plano para a produção (com `;`, que abre direto no Excel em português) |
| `--json` | saída para integrações e agentes |

## Chapas (2D)

`kerfplan sheets` corta peças retangulares de chapas de MDF, compensado, aço ou vidro, só com
**cortes de guilhotina** (cada corte atravessa a peça inteira, como numa esquadrejadeira),
espessura da serra, refilo das bordas e peças cujo **veio** fixa a orientação.

```bash
kerfplan sheets --sheet 2750x1850 --kerf 4 --trim 10 --lang pt-BR \
  --panel 700x550x8:lateral --panel 760x530x12:prateleira --panel 700x396x8:porta:grain
```

```
Plano de corte: 3 chapas de 2750×1850 mm, aproveitamento de 66,4%
  Mínimo comprovado: 3 chapas (este plano é ótimo)
```

Em 40 pedidos gerados (chapa 2750 × 1850 mm, serra de 4 mm, refilo de 10 mm), o método de
prateleiras das ferramentas simples usou **33** chapas acima do mínimo comprovado; o kerfplan
usou **15**: **55% menos chapas extras**. Rode `python benchmarks/sheets.py` para reproduzir.

## Com agentes de IA (MCP)

```bash
claude mcp add kerfplan -- kerfplan mcp
```

Depois é só pedir: *"Preciso de 10 peças de 1200 e 25 de 850 em tubo de 6 m,
serra de 3 mm, e tenho 3 retalhos de 2,4 m. Como corto?"*

## Contribuindo

Veja o [AGENTS.md](AGENTS.md) (em inglês): configuração, checagens e convenções do projeto.

## Licença

MIT

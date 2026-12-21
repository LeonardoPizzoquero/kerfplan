# cortes

**Planos de corte de barras, tubos e perfis que desperdiçam menos, para pequenas indústrias e seus agentes de IA.**

[English](README.md)

Uma serralheria, vidraçaria ou marcenaria recebe um pedido ("10 peças de 1200
mm, 25 de 850 mm...") e precisa cortar tudo de barras de 6 metros. Quase sempre
o plano é feito à mão ou com o algoritmo mais simples que existe. O cortes
planeja com as regras reais da produção:

- **espessura da serra** (cada corte come alguns milímetros)
- **retalhos que já estão no estoque**, usados primeiro quando dão o mesmo resultado
- **sobras reaproveitáveis**: acima de um tamanho mínimo, voltam ao estoque e não contam como sucata
- **vários tamanhos de barra** ao mesmo tempo
- um **mínimo teórico comprovado**: quando o plano chega nele, a ferramenta avisa que não dá para fazer melhor

## Resultado

Em 19 pedidos de teste, o método mais comum (FFD) usou **42 barras a mais** que o
mínimo comprovado. O cortes usou **20**, ou seja, **52% menos barras
desperdiçadas**. A melhoria final foi descoberta com o
[evolab](https://github.com/LeonardoPizzoquero/evolab), num loop de evolução de algoritmos com IA.

## Instalação

```bash
pip install "cortes[mcp] @ git+https://github.com/LeonardoPizzoquero/cortes"
```

## Uso

```bash
cortes plano --barra 6000 --retalho 2400x3 \
  --peca 1200x10:montante --peca 850x25 --peca 430x40 --peca 2300x6 \
  --serra 3 --sobra-min 300
```

- `--barra 6000`: barra nova, sem limite de quantidade. Use `6000x20` se só houver 20.
- `--retalho 2400x3`: retalhos em estoque (3 de 2,4 m).
- `--peca 1200x10:montante`: 10 peças de 1200 mm, com um rótulo opcional.
- `--serra 3`: espessura da lâmina em mm.
- `--sobra-min 300`: sobras a partir de 300 mm voltam ao estoque.
- `--csv pedido.csv`: lê o pedido de uma planilha (comprimento; quantidade; rótulo).
- `--csv-out plano.csv`: salva o plano para a produção.
- `--json`: saída para integrações e agentes.

## Com agentes de IA (MCP)

```bash
claude mcp add cortes -- cortes mcp
```

Depois é só pedir: *"Preciso de 10 peças de 1200 e 25 de 850 em tubo de 6 m,
serra de 3 mm, e tenho 3 retalhos de 2,4 m. Como corto?"*

## Licença

MIT

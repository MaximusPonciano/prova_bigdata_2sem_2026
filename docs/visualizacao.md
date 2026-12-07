# Visualização de Dados — MercadoFacil

Este documento apresenta os gráficos gerados a partir dos resultados consolidados da Parte A (`dashboard_dataset.csv`) e das medições reais na camada `gold/` em escala no Amazon Athena (Parte B), salvos em `docs/img/`.

---

## Gráfico 1 — Receita e participação por categoria: Amostra vs. Escala (5M)

![Receita e Participação por Categoria: Amostra vs. Escala](img/grafico_receita_categorias.png)

- **Pergunta de negócio respondida:** *Quais categorias concentram o faturamento da MercadoFacil na amostra local e essa concentração se mantém quando o catálogo e os eventos escalam para 5 milhões de registros?*
- **Leitura do resultado:** Na amostra local (`6` compras, total de `R$ 1.816,26`), `livros` (`R$ 885,52`, `48,76%`) e `eletronicos` (`R$ 679,58`, `37,42%`) concentram `86,18%` da receita enquanto `casa` e `esporte` nem aparecem; em escala (`500.338` compras, total de `R$ 127.579.287,65`), todas as 5 categorias convergem para uma divisão equilibrada entre `19,66%` (`esporte`: `R$ 25,08M`) e `20,20%` (`casa`: `R$ 25,77M`).
- **Justificativa técnica do tipo de gráfico:** O gráfico de **barras horizontais pareadas** (dois painéis lado a lado com escalas próprias) facilita a leitura direta dos nomes das categorias sem inclinar rótulos, permite exibir valores monetários e percentuais lado a lado no final de cada barra e evita que a ordem de grandeza da escala (`R$ 25M`) esmague visualmente os valores da amostra (`R$ 885`) — o que aconteceria em um eixo único ou em gráficos de pizza com fatias quase idênticas (`~20%`).

---

## Gráfico 2 — Impacto do particionamento físico no Amazon Athena

![Impacto do Particionamento no Amazon Athena](img/grafico_athena_particao.png)

- **Pergunta de negócio respondida:** *Qual é o ganho real de leitura (e redução direta de custo variável no Athena) ao particionar fisicamente a tabela de eventos da camada `gold/` por mês (`ano_mes`) em comparação a uma tabela Parquet não particionada?*
- **Leitura do resultado:** Para a mesma consulta mensal (`WHERE ano_mes = '2024-06'`, retornando exatamente `43.200` eventos em `5` categorias), a tabela `eventos_por_mes` escaneou apenas **`0,224 MiB` (`235.258 bytes`)**, contra **`2,808 MiB` (`2.944.078 bytes`)** de `eventos_sem_particao` — uma **redução de 92,01% nos bytes lidos (`12,5×` menos leitura)** via *partition pruning*.
- **Justificativa técnica do tipo de gráfico:** O gráfico de **barras verticais com linha de base zero** é a escolha mais precisa para comparar duas grandezas de mesma unidade (`MiB` escaneados) entre exatamente duas configurações experimentais (`sem partição` vs. `particionado por ano_mes`), permitindo ao leitor perceber visualmente a diferença proporcional de 12,5× de forma imediata.

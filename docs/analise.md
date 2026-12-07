# Análise Crítica dos Resultados — Amostra vs. Escala (MercadoFacil)

Este documento consolida os resultados obtidos nos estágios da Parte A (`data/amostra/`) e no volume em escala (`aws-lab/data/escala/`, `5.000.000` de eventos, `seed=42`), avalia criticamente o modelo de Machine Learning frente a uma linha de base e analisa a relação entre sentimento léxico e `rating` nas avaliações.

---

## 1. Comparação de resultados: Amostra vs. Escala

| Dimensão / Estágio | Amostra (`data/amostra/`, 60 eventos) | Escala (`5.000.000` eventos, `seed=42`) | Observação analítica |
|---|---|---|---|
| **Eventos por tipo (`stream` / Athena)** | `view: 40` (66,7%), `add_to_cart: 14` (23,3%), `purchase: 6` (10,0%) | `view: 3.002.011` (60,04%), `add_to_cart: 1.497.651` (29,95%), `purchase: 500.338` (10,01%) | Em escala, os pesos teóricos `6:3:1` de `gerar_dados.py` convergem com precisão de 2 casas decimais (`60% / 30% / 10%`). |
| **Receita total e categorias (`sql` / `gold`)** | **`R$ 1.816,26`** em 3 categorias (`livros`: `885,52`, `eletronicos`: `679,58`, `moda`: `251,16`) | **`R$ 127.579.287,65`** nas 5 categorias (`casa`: `25,77M`, `eletronicos`: `25,75M`, `moda`: `25,67M`, `livros`: `25,32M`, `esporte`: `25,08M`) | A amostra pequena distorce o ranking (`livros` em 1º com `48,76%`, e `casa`/`esporte` ausentes); em escala, todas convergem para `~19,7%–20,2%`. |
| **Catálogo (`nosql`)** | `10` produtos em `3` categorias (`eletronicos: 4`, `livros: 3`, `moda: 3`) | `250.000` produtos nas `5` categorias (`~49.497` a `50.240` por categoria) | Distribuição uniforme do catálogo só se manifesta em escala. |
| **Tokens de títulos (`wordcount`)** | `30` tokens totais, `14` únicos (topo: `premium=4`, `umbrella=4`) | `750.000` tokens totais, `18` únicos (topo: `initech=50.505`, `ultra=50.413`, `premium=50.288`) | Vocabulário controlado de 5 adjetivos + 8 substantivos + 5 marcas (`18` tokens possíveis). |
| **Usuários com receita (`rdd`)** | `6` usuários únicos de `50` possíveis | `50` de `50` usuários (`1000` a `1049`), com ~10 mil compras cada | O domínio fechado de 50 usuários satura rapidamente em escala. |
| **Qualidade na camada `silver/`** | `60` válidos, `0` em quarentena (e `6/6` rejeitados no teste unitário com erros injetados) | `5.000.000` válidos, `0` rejeitados; `raw/` (`938,7 MiB`) comprimiu para `silver/` (`132,9 MiB`) | Redução de **85,8%** no armazenamento ao converter JSONL para Parquet Snappy tipado. |

---

## 2. Estágio `ml`: vazamento de alvo (*data leakage*) e avaliação crítica

### 2.1 Por que `event_type_idx` NÃO pode ser usada como feature

Em `features.parquet`, o rótulo `converteu` é definido diretamente como `1` quando o evento é `purchase` e `0` quando é `view` ou `add_to_cart`. Já a coluna `event_type_idx` codifica exatamente o tipo do evento (`0 = view`, `1 = add_to_cart`, `2 = purchase`).

Incluir `event_type_idx` como variável explicativa gera **vazamento de alvo (*target/data leakage*)**:
1. A relação `event_type_idx == 2 <-> converteu == 1` é determinística (correlação perfeita com o resultado futuro da sessão);
2. Uma árvore de decisão aprende a regra trivial `if event_type_idx > 1.5: predict 1`, alcançando artificialmente **100% de acurácia** nos dados históricos;
3. Em produção, no momento em que um evento está ocorrendo e queremos **prever** se o usuário vai converter, ainda não sabemos se a ação é uma compra concluída — logo a feature não existe no instante da inferência e o modelo falha completamente fora do laboratório.

Por isso o contrato e `src/mercadofacil/ml.py` restringem o treino estritamente a `["price", "price_ratio", "user_bucket"]`.

### 2.2 Avaliação crítica vs. linha de base (*baseline*)

Para avaliar se a `DecisionTreeClassifier(random_state=42)` realmente aprende sinal útil além do desbalanceamento natural dos dados (`10%` de compras e `90%` de não compras), comparamos sua acurácia com a **linha de base da classe majoritária (`DummyClassifier(strategy="most_frequent")`)**, que sempre prevê `converteu = 0`:

| Cenário | Tamanho do teste (30%) | Taxa de positivos (`converteu=1`) | Baseline (`most_frequent`) | `DecisionTreeClassifier` (`rs=42`) | Matriz de confusão `[[TN, FP], [FN, TP]]` |
|---|---:|---:|---:|---:|---|
| **Amostra** (`60` linhas) | `18` | `10,00%` | **`0,8889`** (`16/18`) | **`0,9444`** (`17/18`) | `[[16, 0], [1, 1]]` |
| **Escala** (`5.000.000` linhas) | `1.500.000` | `10,01%` | **`0,9000`** (`~1,35M / 1,50M`) | **`0,8112`** | `[[1.200.281, 149.792], [133.479, 16.448]]` |

**Diagnóstico crítico:**

1. **Ilusão da amostra pequena:** na amostra (`n=18` no teste), a árvore obteve `0,9444` contra `0,8889` da baseline — apenas 1 acerto positivo (`TP=1`) fez parecer que o modelo superava a baseline.
2. **Colapso por *overfitting* em escala:** nos `5.000.000` de eventos, a `DecisionTreeClassifier` sem restrição de profundidade (`max_depth=None`) cresce até memorizar combinações ruidosas de `price`, `price_ratio` e `user_bucket` no treino. No conjunto de teste (`1,5M` de linhas), sua acurácia cai para **`0,8112`** — **pior que a baseline trivial (`0,9000`)**, gerando `149.792` falsos positivos e acertando apenas `16.448` de `149.927` compras reais (revocação positiva de **`10,97%`**).
3. **Explicação de negócio:** os dados sintéticos sorteiam `event_type` independentemente de `price` e `user_bucket`, portanto não há sinal preditivo forte nessas 3 features isoladas. Sem regularização (`max_depth`, `min_samples_leaf`), a árvore perde até para um preditor constante.

---

## 3. Estágio `nlp`: relação entre `sentiment` e `rating` (1 a 5)

### 3.1 Cruzamento medido entre `sentiment` e `rating`

| `rating` | Amostra (`n=15`) — `sentiment` | Escala (`n=1.250.000`) — `sentiment` | Quantidade em escala |
|---:|---|---|---:|
| `1` | `neg` (`5`) | `neg` (`100%`) | `207.701` |
| `2` | `neg` (`5`) | `neg` (`100%`) | `208.883` |
| `3` | `neu` (`3`) | `neu` (`100%`) | `416.760` |
| `4` | `pos` (`2`) | `pos` (`100%`) | `208.363` |
| `5` | `—` (`0` na amostra) | `pos` (`100%`) | `208.293` |

Na base gerada por `gerar_dados.py`, `reviews.jsonl` amostra diretamente de um vocabulário fechado de 9 frases pareadas às faixas de nota (`1–2 -> neg`, `3 -> neu`, `4–5 -> pos`). Por isso, tanto na amostra (`neg=10`, `neu=3`, `pos=2`) quanto em escala (`neg=416.584`, `neu=416.760`, `pos=416.656`), o classificador léxico alinha perfeitamente com as três faixas de `rating`.

### 3.2 Limitações da abordagem por léxico e o que melhorar

Em avaliações reais de e-commerce, essa abordagem por contagem simples de palavras isoladas apresenta falhas críticas:

1. **Insensibilidade à negação e modificadores:** a frase `"nao recomendo"` contém `"nao"` (negativo) e `"recomendo"` (positivo), cancelando parcialmente o escore negativo; da mesma forma, `"nao gostei muito"` somaria `1` negativo (`nao`) contra `2` positivos (`gostei`, `muito`) e seria classificada incorretamente como **`pos`**.
2. **Vocabulário fechado e falta de normalização morfológica:** acentos (`ótima` vs. `otima`), flexões de gênero/número (`excelentes`, `quebraram`, `satisfeita`), gírias e erros de digitação ficam fora dos 23 termos fixos e caem falsamente em `neu`.
3. **Ausência de intensidade e contexto:** não diferencia um review nota `1` (defeito grave) de uma nota `2`, nem trata sarcasmo (*"chegou quebrado, parabéns pela agilidade"*).

### 3.3 Melhorias concretas propostas

- **Curto prazo (baixo custo):** normalizar texto (lowercase + remoção de acentos), usar **bigrams com escopo de negação** (ex.: transformar `"nao recomendo"` em `"NEG_recomendo"`) e atribuir pesos contínuos ao léxico em vez de contagem binária `1/-1`.
- **Médio/longo prazo (produção):** treinar um modelo supervisionado usando `rating` como sinal de supervisão (TF-IDF com n-gramas 1–2 + Regressão Logística com `class_weight="balanced"`, ou *fine-tuning* de um modelo transformer em português como BERTimbau), avaliando F1-macro e matriz de confusão em reviews reais rotulados.

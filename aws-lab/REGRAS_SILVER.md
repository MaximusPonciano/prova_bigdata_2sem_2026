# Regras da Camada Silver e Quarentena (MercadoFacil)

Este documento define o propósito das três camadas do Data Lake (`raw`, `silver` e `gold`) e as regras de tipagem, validação, deduplicação e quarentena aplicadas por `aws-lab/job/etl_mercadofacil.py` (tanto na execução local em disco quanto no AWS Glue 4.0).

## 1. Propósito das camadas

| Camada | Caminho S3 / Local | Formato | Propósito |
|---|---|---|---|
| `raw/` | `s3://<bucket>/raw/` | JSONL / Parquet / JSON originais | Zona imutável de aterrissagem. Recebe o dataset gerado por `gerar_dados.py` sem alterações, permitindo reprocessamento completo se alguma regra de negócio mudar. |
| `silver/` | `s3://<bucket>/silver/` | Parquet (Snappy) | Dados limpos, tipados, validados e deduplicados (`silver/events/` e `silver/products/`), enriquecidos com `event_ts` (timestamp UTC) e `ano_mes` (`yyyy-MM`). |
| `quarentena/` | `s3://<bucket>/quarentena/` | Parquet (Snappy) | Registros rejeitados pelas regras de qualidade (`quarentena/events/` e `quarentena/products/`), preservando os valores originais junto com `motivo_rejeicao` e `processado_em` para auditoria sem perda de rastreabilidade. |
| `gold/` | `s3://<bucket>/gold/` | Parquet (Snappy) | Tabelas analíticas prontas para catalogação pelo Glue Crawler e consulta SQL no Amazon Athena (`receita_por_categoria`, `funil_categoria_mes`, `eventos_sem_particao` e `eventos_por_mes`). |

## 2. Estratégia de leitura na entrada (`raw/`)

Para distinguir **erro de tipo** de **campo originalmente nulo**, `events.jsonl` é lido em modo `PERMISSIVE` com todos os campos inicialmente em `STRING` e captura de linhas malformadas na coluna `_corrupt_record`. Em seguida, cada campo numérico passa por conversão explícita (`BIGINT` ou `DOUBLE`) e validação por expressão regular.

## 3. Regras de validação de `events` (ordem de precedência)

Cada registro de `events.jsonl` é avaliado na ordem abaixo. O primeiro motivo que falhar é gravado em `motivo_rejeicao` e o registro é desviado para `quarentena/events/`:

| Ordem | Regra | Condição de rejeição | `motivo_rejeicao` |
|---:|---|---|---|
| 1 | Integridade JSON | Linha JSON malformada (`_corrupt_record IS NOT NULL`). | `json_corrompido` |
| 2 | Campos obrigatórios não nulos | Qualquer um dos campos `event_id`, `user_id`, `product_id`, `event_type`, `price` ou `ts` nulo ou vazio após `trim`. | `campo_obrigatorio_nulo` |
| 3 | Tipagem válida | `user_id`, `product_id` ou `ts` não é inteiro não negativo (`^[0-9]+$`), ou `price` não converte para `DOUBLE` finito (`NULL` ou `NaN`). | `tipo_invalido` |
| 4 | Domínio de `event_type` | `event_type` fora do domínio fechado `{"view", "add_to_cart", "purchase"}`. | `event_type_invalido` |
| 5 | Preço válido | `price <= 0` ou infinito (`+inf`). | `preco_invalido` |
| 6 | Deduplicação por `event_id` | Entre os registros que passaram nas regras 1 a 5, aplica-se `ROW_NUMBER()` particionado por `event_id` ordenado por `ts ASC` e ordem de leitura; registros com `rn > 1` são descartados. | `duplicata_event_id` |

### Schema final de `silver/events/`

| Coluna | Tipo Parquet | Observação |
|---|---|---|
| `event_id` | `string` | Chave única após deduplicação |
| `user_id` | `bigint` | Inteiro positivo |
| `product_id` | `bigint` | Chave de junção com `silver/products/` |
| `event_type` | `string` | Domínio: `view`, `add_to_cart`, `purchase` |
| `price` | `double` | Arredondado em 2 casas decimais (`> 0`) |
| `ts` | `bigint` | Epoch em segundos (UTC) |
| `event_ts` | `timestamp` | Derivado de `from_unixtime(ts)` em UTC |
| `ano_mes` | `string` | Derivado de `date_format(event_ts, 'yyyy-MM')` |

### Schema final de `quarentena/events/`

Preserva as colunas brutas em `string` (`event_id`, `user_id`, `product_id`, `event_type`, `price`, `ts`, `_corrupt_record`) acrescidas de:

- `motivo_rejeicao` (`string`): um dos 6 códigos da tabela acima;
- `processado_em` (`timestamp`): instante UTC em que o registro foi isolado.

## 4. Regras de validação de `products`

O catálogo (`products.parquet` ou `products.json`) passa por validações equivalentes antes de ir para `silver/products/`:

1. `campo_obrigatorio_nulo`: `product_id`, `category`, `brand`, `price` ou `title` nulo/vazio;
2. `tipo_invalido`: `product_id` não inteiro (`^[0-9]+$`) ou `price` não conversível para `DOUBLE`;
3. `preco_invalido`: `price <= 0` ou infinito;
4. `duplicata_product_id`: manutenção apenas da primeira ocorrência por `product_id`.

Rejeitados são gravados em `quarentena/products/` com `motivo_rejeicao` e `processado_em`.

## 5. Tabelas derivadas na camada `gold/`

A partir de `silver/events/` e `silver/products/`, o job produz 4 tabelas em Parquet (Snappy):

1. **`gold/receita_por_categoria/`**: mesma regra de negócio do estágio `sql` (`INNER JOIN` por `product_id`, filtro `event_type = 'purchase'`, soma em `DECIMAL(18, 2)` arredondada para 2 casas em `revenue` + `qtd_compras`, ordenada por `category`).
2. **`gold/funil_categoria_mes/`**: visão comercial por `ano_mes` e `category` com `qtd_views`, `qtd_add_to_cart`, `qtd_purchases`, `receita_total` e `taxa_conversao_pct`.
3. **`gold/eventos_sem_particao/`**: eventos válidos enriquecidos com `category` e `brand` em Parquet Snappy sem particionamento (base de controle para o experimento físico no Athena).
4. **`gold/eventos_por_mes/`**: exatamente a mesma tabela de `eventos_sem_particao`, particionada fisicamente por `ano_mes` (`repartition("ano_mes").partitionBy("ano_mes")`) para medição de *partition pruning* no Athena.

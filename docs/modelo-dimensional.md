# Modelo Dimensional — Data Warehouse da MercadoFacil

Este documento define o modelo dimensional em **Esquema Estrela (*Star Schema*)** para análise comercial de eventos e receita da MercadoFacil, complementando o estágio `dw` (`top_categories.csv`) e o estágio `viz` (`dashboard_dataset.csv`). O DDL completo e a consulta analítica de negócio estão em [docs/modelo-dimensional.sql](modelo-dimensional.sql).

## 1. Grão da tabela fato

- **Grão definido:** **1 linha por evento validado na camada `silver/events/`** (identificado por `event_id` único).
- **Por que esse grão atômico:** escolher o evento individual como grão (em vez de pré-agregar por dia ou por categoria) preserva 100% da capacidade analítica para responder tanto às métricas de **receita por categoria/marca** (`event_type = 'purchase'`) quanto à **análise completa do funil de conversão** (`view -> add_to_cart -> purchase`), à recorrência por usuário (`user_id` de `1000` a `1049`) e a cortes temporais por hora, dia ou mês (`115` meses em escala). Agregações como `receita_por_categoria` e `funil_categoria_mes` derivam diretamente desse fato sem perda de informação.

## 2. Diagrama lógico (Esquema Estrela)

```mermaid
erDiagram
    FATO_EVENTOS }o--|| DIM_TEMPO : "sk_tempo"
    FATO_EVENTOS }o--|| DIM_PRODUTO : "sk_produto"
    FATO_EVENTOS }o--|| DIM_USUARIO : "sk_usuario"
    FATO_EVENTOS }o--|| DIM_TIPO_EVENTO : "sk_tipo_evento"

    FATO_EVENTOS {
        bigint sk_evento PK
        varchar event_id UK
        int sk_tempo FK
        int sk_produto FK
        int sk_usuario FK
        smallint sk_tipo_evento FK
        decimal price
        decimal receita_realizada
        smallint qtd_eventos
        smallint flag_compra
    }
    DIM_TEMPO {
        int sk_tempo PK
        timestamp event_ts
        date data_calendario
        varchar ano_mes
        smallint ano
        smallint mes
        smallint dia
        smallint hora
    }
    DIM_PRODUTO {
        int sk_produto PK
        bigint product_id UK
        varchar category
        varchar brand
        varchar title
        decimal preco_catalogo
    }
    DIM_USUARIO {
        int sk_usuario PK
        bigint user_id UK
        smallint user_bucket
    }
    DIM_TIPO_EVENTO {
        smallint sk_tipo_evento PK
        varchar event_type UK
        smallint ordem_funil
    }
```

## 3. Tabelas, chaves e medidas

### 3.1 Tabela fato (`fato_eventos`)

- **Chave primária substituta:** `sk_evento` (sequencial/auto-incremental).
- **Chave natural degenerada:** `event_id` (`UNIQUE`), garantindo idempotência e rastreabilidade até a camada `silver/`.
- **Chaves estrangeiras (`FK`):** `sk_tempo`, `sk_produto`, `sk_usuario`, `sk_tipo_evento`.
- **Medidas:**
  - `price` (`DECIMAL(12, 2)`): valor do produto registrado no momento do evento;
  - `receita_realizada` (`DECIMAL(12, 2)`): igual a `price` quando `event_type = 'purchase'`, e `0.00` nos eventos de navegação (`view` e `add_to_cart`) — facilita somas aditivas `SUM(receita_realizada)` sem risco de somar visualizações como receita;
  - `qtd_eventos` (`SMALLINT`, valor fixo `1`): medida aditiva para contagem de interações;
  - `flag_compra` (`SMALLINT`, `1` se `purchase`, `0` caso contrário): indicador aditivo para cálculo direto de taxa de conversão (`SUM(flag_compra) / COUNT(*)`).

### 3.2 Dimensões

| Dimensão | Chave substituta (`PK`) | Chave natural (`UK`) | Atributos descritivos |
|---|---|---|---|
| `dim_tempo` | `sk_tempo` | `data_hora_chave` (`YYYYMMDDHH`) ou `event_ts` | `data_calendario`, `ano_mes` (`yyyy-MM`), `ano`, `mes`, `dia`, `hora`, `dia_semana` |
| `dim_produto` | `sk_produto` | `product_id` | `category` (5 categorias), `brand` (5 marcas), `title`, `preco_catalogo` (SCD Tipo 1 ou 2 em evolução futura) |
| `dim_usuario` | `sk_usuario` | `user_id` | `user_bucket` (segmentação pseudonimizada alinhada a `features.parquet`) |
| `dim_tipo_evento` | `sk_tipo_evento` | `event_type` | `ordem_funil` (`1=view`, `2=add_to_cart`, `3=purchase`), `descricao` |

## 4. Pergunta de negócio respondida pela consulta SQL

No arquivo [docs/modelo-dimensional.sql](modelo-dimensional.sql), a consulta analítica responde à seguinte pergunta de negócio:

> **"Para cada categoria de produto, qual foi o faturamento realizado, o ticket médio por compra, a participação percentual na receita total e a taxa de conversão de visualizações em compras?"**

A consulta realiza o join estrela entre `fato_eventos`, `dim_produto` e `dim_tipo_evento`, utilizando função de janela (`SUM(...) OVER ()`) para calcular `pct_share` alinhado à lógica dos estágios `sql`, `dw` e `viz`.

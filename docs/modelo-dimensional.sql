-- =============================================================================
-- Modelo Dimensional (Esquema Estrela) — Plataforma de Dados MercadoFacil
-- Grao da tabela fato: 1 linha por evento validado (event_id unico)
-- =============================================================================

CREATE TABLE dim_tempo (
    sk_tempo         INTEGER       PRIMARY KEY,
    data_calendario  DATE          NOT NULL,
    ano_mes          VARCHAR(7)    NOT NULL,
    ano              SMALLINT      NOT NULL,
    mes              SMALLINT      NOT NULL,
    dia              SMALLINT      NOT NULL,
    hora             SMALLINT      NOT NULL,
    dia_semana       SMALLINT      NOT NULL
);

CREATE TABLE dim_produto (
    sk_produto       INTEGER        PRIMARY KEY,
    product_id       BIGINT         NOT NULL UNIQUE,
    category         VARCHAR(64)    NOT NULL,
    brand            VARCHAR(64)    NOT NULL,
    title            VARCHAR(255)   NOT NULL,
    preco_catalogo   DECIMAL(12, 2) NOT NULL
);

CREATE TABLE dim_usuario (
    sk_usuario       INTEGER       PRIMARY KEY,
    user_id          BIGINT        NOT NULL UNIQUE,
    user_bucket      SMALLINT      NOT NULL
);

CREATE TABLE dim_tipo_evento (
    sk_tipo_evento   SMALLINT      PRIMARY KEY,
    event_type       VARCHAR(32)   NOT NULL UNIQUE,
    ordem_funil      SMALLINT      NOT NULL,
    descricao        VARCHAR(128)  NOT NULL
);

CREATE TABLE fato_eventos (
    sk_evento          BIGINT         PRIMARY KEY,
    event_id           VARCHAR(64)    NOT NULL UNIQUE,
    sk_tempo           INTEGER        NOT NULL REFERENCES dim_tempo(sk_tempo),
    sk_produto         INTEGER        NOT NULL REFERENCES dim_produto(sk_produto),
    sk_usuario         INTEGER        NOT NULL REFERENCES dim_usuario(sk_usuario),
    sk_tipo_evento     SMALLINT       NOT NULL REFERENCES dim_tipo_evento(sk_tipo_evento),
    price              DECIMAL(12, 2) NOT NULL CHECK (price > 0),
    receita_realizada  DECIMAL(12, 2) NOT NULL CHECK (receita_realizada >= 0),
    qtd_eventos        SMALLINT       NOT NULL DEFAULT 1,
    flag_compra        SMALLINT       NOT NULL CHECK (flag_compra IN (0, 1))
);

CREATE INDEX idx_fato_eventos_tempo   ON fato_eventos (sk_tempo);
CREATE INDEX idx_fato_eventos_produto ON fato_eventos (sk_produto);
CREATE INDEX idx_fato_eventos_usuario ON fato_eventos (sk_usuario);
CREATE INDEX idx_fato_eventos_tipo    ON fato_eventos (sk_tipo_evento);

-- =============================================================================
-- Consulta Analitica de Negocio:
-- "Para cada categoria de produto, qual foi o faturamento realizado,
--  o ticket medio por compra, a participacao percentual na receita total
--  e a taxa de conversao de visualizacoes em compras?"
-- =============================================================================

WITH metricas_categoria AS (
    SELECT
        p.category,
        SUM(CASE WHEN te.event_type = 'view' THEN f.qtd_eventos ELSE 0 END)        AS qtd_views,
        SUM(CASE WHEN te.event_type = 'add_to_cart' THEN f.qtd_eventos ELSE 0 END) AS qtd_add_to_cart,
        SUM(f.flag_compra)                                                         AS qtd_compras,
        CAST(SUM(f.receita_realizada) AS DECIMAL(18, 2))                           AS receita_total
    FROM fato_eventos f
    INNER JOIN dim_produto p
        ON f.sk_produto = p.sk_produto
    INNER JOIN dim_tipo_evento te
        ON f.sk_tipo_evento = te.sk_tipo_evento
    GROUP BY p.category
)
SELECT
    category,
    qtd_views,
    qtd_add_to_cart,
    qtd_compras,
    receita_total,
    ROUND(
        CASE WHEN qtd_compras > 0 THEN receita_total / qtd_compras ELSE 0 END,
        2
    ) AS ticket_medio,
    ROUND(
        CASE WHEN qtd_views > 0 THEN (qtd_compras * 100.0) / qtd_views ELSE 0 END,
        2
    ) AS taxa_conversao_pct,
    ROUND(
        (receita_total * 100.0) / NULLIF(SUM(receita_total) OVER (), 0),
        2
    ) AS pct_share_receita
FROM metricas_categoria
ORDER BY receita_total DESC, category ASC;

-- Modelo dimensional da MercadoFacil (esquema estrela)
-- SQL ANSI; validado no SQLite. No Athena/Redshift, trocar os tipos se necessário.

-- ---------- Dimensões ----------

CREATE TABLE dim_tempo (
    tempo_key      INTEGER PRIMARY KEY,      -- AAAAMMDDHH, ex.: 2024010100
    data           DATE        NOT NULL,
    ano            SMALLINT    NOT NULL,
    mes            SMALLINT    NOT NULL,
    dia            SMALLINT    NOT NULL,
    dia_semana     VARCHAR(10) NOT NULL,     -- segunda ... domingo
    hora           SMALLINT    NOT NULL,
    fim_de_semana  BOOLEAN     NOT NULL
);

CREATE TABLE dim_produto (                   -- SCD tipo 2: uma linha por versão
    produto_key     INTEGER PRIMARY KEY,     -- chave substituta
    product_id      INTEGER       NOT NULL,  -- chave natural (origem)
    titulo          VARCHAR(200)  NOT NULL,
    categoria       VARCHAR(50)   NOT NULL,
    marca           VARCHAR(50)   NOT NULL,
    preco_catalogo  DECIMAL(12,2) NOT NULL,
    valido_de       DATE          NOT NULL,
    valido_ate      DATE,                    -- NULL = versão atual
    atual           BOOLEAN       NOT NULL
);

CREATE TABLE dim_usuario (
    usuario_key  INTEGER PRIMARY KEY,
    user_id      INTEGER  NOT NULL UNIQUE,   -- pseudônimo; sem dado pessoal direto
    user_bucket  SMALLINT NOT NULL           -- faixa do usuário (user_id % 10)
);

CREATE TABLE dim_tipo_evento (
    tipo_evento_key  SMALLINT PRIMARY KEY,
    event_type       VARCHAR(20) NOT NULL UNIQUE,  -- view, add_to_cart, purchase
    etapa_funil      SMALLINT    NOT NULL,         -- 1, 2, 3
    gera_receita     BOOLEAN     NOT NULL
);

-- ---------- Fatos ----------

-- Grão: um evento de navegação.
CREATE TABLE fato_evento (
    event_id          VARCHAR(20)   PRIMARY KEY,   -- dimensão degenerada
    tempo_key         INTEGER       NOT NULL REFERENCES dim_tempo (tempo_key),
    produto_key       INTEGER       NOT NULL REFERENCES dim_produto (produto_key),
    usuario_key       INTEGER       NOT NULL REFERENCES dim_usuario (usuario_key),
    tipo_evento_key   SMALLINT      NOT NULL REFERENCES dim_tipo_evento (tipo_evento_key),
    ts_evento         TIMESTAMP     NOT NULL,
    preco_praticado   DECIMAL(12,2) NOT NULL,      -- preço no momento do evento
    razao_preco       DECIMAL(8,4)  NOT NULL,      -- preco_praticado / preco_catalogo
    qtd_eventos       SMALLINT      NOT NULL DEFAULT 1,
    receita           DECIMAL(12,2) NOT NULL       -- preco_praticado se purchase, senão 0
);

-- Grão: uma review de produto.
CREATE TABLE fato_review (
    review_id     VARCHAR(20) PRIMARY KEY,         -- dimensão degenerada
    produto_key   INTEGER     NOT NULL REFERENCES dim_produto (produto_key),
    rating        SMALLINT    NOT NULL CHECK (rating BETWEEN 1 AND 5),
    qtd_tokens    SMALLINT    NOT NULL,
    sentimento    VARCHAR(3)  NOT NULL             -- pos, neg, neu (estágio nlp)
);

-- ---------- Consulta analítica ----------
-- Pergunta: quais categorias convertem melhor visualizações em compras,
-- e quanto de receita cada uma gera?

SELECT p.categoria,
       SUM(CASE WHEN t.event_type = 'view'        THEN f.qtd_eventos ELSE 0 END) AS visualizacoes,
       SUM(CASE WHEN t.event_type = 'add_to_cart' THEN f.qtd_eventos ELSE 0 END) AS carrinhos,
       SUM(CASE WHEN t.event_type = 'purchase'    THEN f.qtd_eventos ELSE 0 END) AS compras,
       ROUND(100.0 * SUM(CASE WHEN t.event_type = 'purchase' THEN f.qtd_eventos ELSE 0 END)
             / NULLIF(SUM(CASE WHEN t.event_type = 'view' THEN f.qtd_eventos ELSE 0 END), 0), 2)
           AS taxa_conversao_pct,
       ROUND(SUM(f.receita), 2) AS receita
FROM fato_evento f
JOIN dim_produto     p ON p.produto_key     = f.produto_key
JOIN dim_tipo_evento t ON t.tipo_evento_key = f.tipo_evento_key
GROUP BY p.categoria
ORDER BY taxa_conversao_pct DESC, p.categoria;

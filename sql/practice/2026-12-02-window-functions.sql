-- =====================================================================
-- Ritual de SQL — Dia 2 (02/12/2026): window functions
-- Banco: orders (Postgres 17) · rodar com:
--   docker compose exec -T postgres psql -U app -d orders < sql/practice/2026-12-02-window-functions.sql
-- =====================================================================

-- ---------------------------------------------------------------------
-- Aquecimento: window function x GROUP BY
-- A window calcula sobre um grupo de linhas SEM juntar as linhas.
-- Cada pedido continua numa linha, com os números do seu status ao lado.
-- ---------------------------------------------------------------------
SELECT
    order_id,
    status,
    total,
    COUNT(*)   OVER (PARTITION BY status) AS pedidos_no_status,
    AVG(total) OVER (PARTITION BY status) AS ticket_medio_no_status
FROM orders
ORDER BY status, order_id
LIMIT 15;

-- ROW_NUMBER: numeração que recomeça a cada status (PARTITION BY),
-- na ordem de criação (ORDER BY).
SELECT
    order_id,
    status,
    created_at,
    ROW_NUMBER() OVER (PARTITION BY status ORDER BY created_at) AS posicao_no_status
FROM orders
ORDER BY status, posicao_no_status
LIMIT 15;

-- ---------------------------------------------------------------------
-- Exercício 1: top 3 produtos que mais faturam em cada loja
-- Receita: (1) montar a linha com GROUP BY; (2) CTE + window por cima;
--          (3) filtrar do lado de fora, porque o WHERE roda antes da window.
-- ---------------------------------------------------------------------
WITH faturamento_por_produto AS (
    SELECT
        o.store_id,
        oi.product_id,
        sum(oi.quantity * oi.unit_price) AS faturamento
    FROM order_items AS oi
    JOIN orders AS o ON o.order_id = oi.order_id
    WHERE o.status <> 'cancelled'
    GROUP BY o.store_id, oi.product_id
),
ranqueados AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY store_id ORDER BY faturamento DESC) AS posicao
    FROM faturamento_por_produto
)
SELECT *
FROM ranqueados
WHERE posicao <= 3
ORDER BY store_id, posicao;

-- Nota: com RANK() no lugar de ROW_NUMBER(), dois produtos com o mesmo
-- faturamento recebem a mesma posição (ex.: 1, 1, 3), e o top 3 pode
-- trazer mais de 3 linhas. ROW_NUMBER() desempata de forma arbitrária.

-- ---------------------------------------------------------------------
-- Exercício 4a: primeiro pedido de cada cliente (padrão de deduplicação)
-- ---------------------------------------------------------------------
WITH numerados AS (
    SELECT
        customer_id,
        order_id,
        created_at,
        ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY created_at) AS n
    FROM orders
)
SELECT *
FROM numerados
WHERE n = 1
ORDER BY customer_id;

-- ---------------------------------------------------------------------
-- Exercício 4b: último pedido de cada cliente
-- Única mudança: ORDER BY created_at DESC dentro do OVER.
-- ---------------------------------------------------------------------
WITH numerados AS (
    SELECT
        customer_id,
        order_id,
        created_at,
        ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY created_at DESC) AS n
    FROM orders
)
SELECT *
FROM numerados
WHERE n = 1
ORDER BY customer_id;

-- ---------------------------------------------------------------------
-- Pendentes (voltam na semana de window functions, a partir de 07/12):
--   2. Tempo de cada entrega vs. média do entregador (AVG OVER PARTITION BY driver_id)
--   3. Pedidos por minuto: acumulado (SUM OVER) e média móvel (ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
--   4c. Tempo desde o pedido anterior do mesmo cliente (LAG)
--   Bônus: pedidos em que subtotal <> soma dos itens (qualidade de dados)
-- ---------------------------------------------------------------------
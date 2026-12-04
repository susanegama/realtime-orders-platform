-- =====================================================================
-- Ritual de SQL — Dia 3 (04/12/2026): JOINs (INNER e LEFT)
-- Banco: orders (Postgres 17) · rodar com:
--   docker compose exec -T postgres psql -U app -d orders < sql/practice/2026-12-04-joins.sql
-- =====================================================================

-- ---------------------------------------------------------------------
-- Ponto 1: INNER JOIN
-- O JOIN cola as linhas de duas tabelas quando a condição do ON é
-- verdadeira. INNER (ou só JOIN) devolve apenas as linhas que acharam par.
-- Apelidos (o, s) evitam ambiguidade em colunas como name e status.
-- ---------------------------------------------------------------------

-- Exemplo: 10 primeiros pedidos com o nome da loja
SELECT o.order_id,
       s.name   AS store_name,
       o.status,
       o.total
FROM orders o
JOIN stores s ON s.store_id = o.store_id
ORDER BY o.order_id
LIMIT 10;

-- Exemplo: JOIN + agregação. O JOIN acontece antes do GROUP BY.
SELECT s.name        AS store_name,
       COUNT(*)      AS orders,
       SUM(o.total)  AS revenue
FROM orders o
JOIN stores s ON s.store_id = o.store_id
GROUP BY s.name
ORDER BY revenue DESC;

-- Variação: pedidos entregues com o nome do cliente e da loja (dois JOINs)
-- Nota: nomes sem aspas viram minúsculas no Postgres (Client_Name -> client_name).
SELECT o.order_id,
       c.name AS client_name,
       s.name AS store_name
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN stores s    ON o.store_id = s.store_id
WHERE o.status = 'delivered'
ORDER BY o.order_id
LIMIT 10;

-- ---------------------------------------------------------------------
-- Ponto 2: LEFT JOIN
-- Mantém TODAS as linhas da tabela da esquerda. Sem par na direita,
-- as colunas da direita voltam NULL.
-- Regra: o que decide COM QUEM CASAR vai no ON;
--        o que decide QUAIS LINHAS FICAM no resultado vai no WHERE.
-- Filtro na tabela da direita colocado no WHERE transforma LEFT em INNER.
-- ---------------------------------------------------------------------

-- Exemplo: todos os pedidos, com a entrega se ela existir
SELECT o.order_id,
       o.status       AS order_status,
       d.delivery_id,
       d.status       AS delivery_status
FROM orders o
LEFT JOIN deliveries d ON d.order_id = o.order_id
ORDER BY o.order_id DESC
LIMIT 10;

-- Exemplo: anti-join, pedidos SEM entrega ("não achou par" = IS NULL)
SELECT o.status, COUNT(*) AS orders_without_delivery
FROM orders o
LEFT JOIN deliveries d ON d.order_id = o.order_id
WHERE d.order_id IS NULL
GROUP BY o.status;

-- Variação 1: todas as entregas, com o nome do entregador quando houver
SELECT d.delivery_id,
       d.status,
       dv.name AS driver_name
FROM deliveries d
LEFT JOIN drivers dv ON dv.driver_id = d.driver_id;

-- Variação 2: entregas sem entregador, por status
-- CERTO: o filtro decide quais linhas ficam -> WHERE
-- Resultado (04/12): pending 6, cancelled 10 (5 canceladas já tinham entregador)
SELECT d.status,
       COUNT(*) AS deliveries_without_driver
FROM deliveries d
LEFT JOIN drivers dv ON dv.driver_id = d.driver_id
WHERE d.driver_id IS NULL
GROUP BY d.status;

-- ERRADO (guardado para lembrar): condição no ON não tira linhas do LEFT JOIN,
-- então contou TODAS as entregas por status. E a condição
-- "dv.driver_id = d.driver_id AND d.driver_id IS NULL" nunca é verdadeira.
-- SELECT d.status, COUNT(d.status)
-- FROM deliveries d
-- LEFT JOIN drivers dv ON dv.driver_id = d.driver_id AND d.driver_id IS NULL
-- GROUP BY d.status;

-- Mais simples: aqui o JOIN nem é necessário
SELECT status, COUNT(*) AS deliveries_without_driver
FROM deliveries
WHERE driver_id IS NULL
GROUP BY status;

-- Checagem de órfãos (útil em lakehouse, onde não há foreign key):
-- entregas apontando para entregador que não existe
SELECT d.delivery_id, d.driver_id
FROM deliveries d
LEFT JOIN drivers dv ON dv.driver_id = d.driver_id
WHERE d.driver_id IS NOT NULL
  AND dv.driver_id IS NULL;

-- ---------------------------------------------------------------------
-- Ponto 3: exercício do zero
-- Pergunta: para CADA loja (inclusive sem pedidos), mostrar store_name,
-- total_orders e delivered_orders (entregas com status 'delivered').
--
-- Lições:
-- * stores à esquerda + LEFT JOIN garante que toda loja apareça.
-- * GROUP BY define "uma linha por quê": aqui, uma por loja
--   (store_id + name, porque nomes podem se repetir). Agrupar por order_id
--   gera uma linha por pedido e todo COUNT dá 1.
-- * Filtro de status no WHERE cortaria lojas sem pedido e os pedidos
--   não entregues. Para duas contagens diferentes na mesma linha,
--   filtrar no ON ou com contagem condicional (FILTER).
-- * COUNT(*) conta LINHAS; COUNT(coluna) ignora NULL. Uma loja sem pedidos
--   gera 1 linha com o.order_id NULL: COUNT(*) = 1 (errado),
--   COUNT(o.order_id) = 0 (certo). Com LEFT JOIN, contar a chave da direita.
-- * Fan-out: orders x deliveries não duplica porque deliveries.order_id é
--   UNIQUE. Com order_items (vários por pedido), usar COUNT(DISTINCT o.order_id)
--   ou agregar antes de juntar.
-- ---------------------------------------------------------------------

-- Etapa 1: total de pedidos por loja
SELECT s.name             AS store_name,
       COUNT(o.order_id)  AS total_orders
FROM stores s
LEFT JOIN orders o ON o.store_id = s.store_id
GROUP BY s.store_id, s.name
ORDER BY total_orders DESC;

-- Etapa 2, forma A: filtro de status dentro do ON
SELECT s.name                AS store_name,
       COUNT(o.order_id)     AS total_orders,
       COUNT(d.delivery_id)  AS delivered_orders
FROM stores s
LEFT JOIN orders o     ON o.store_id = s.store_id
LEFT JOIN deliveries d ON d.order_id = o.order_id
                      AND d.status = 'delivered'
GROUP BY s.store_id, s.name
ORDER BY total_orders DESC;

-- Etapa 2, forma B: contagem condicional
-- (FILTER existe no Postgres e no Trino; no BigQuery/Snowflake usar
--  COUNTIF(...) ou SUM(CASE WHEN ... THEN 1 ELSE 0 END))
SELECT s.name             AS store_name,
       COUNT(o.order_id)  AS total_orders,
       COUNT(d.delivery_id) FILTER (WHERE d.status = 'delivered') AS delivered_orders
FROM stores s
LEFT JOIN orders o     ON o.store_id = s.store_id
LEFT JOIN deliveries d ON d.order_id = o.order_id
GROUP BY s.store_id, s.name
ORDER BY total_orders DESC;

-- Conferência: a soma de total_orders tem que bater com este número
SELECT COUNT(*) AS total_orders_in_table FROM orders;

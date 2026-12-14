-- =====================================================================
-- Ritual de SQL (14/12/2026): agregações por área (COUNT DISTINCT, FILTER)
-- Banco: orders (Postgres 17) · rodar com:
--   docker compose exec -T postgres psql -U app -d orders < sql/practice/2026-12-14-aggregations.sql
-- =====================================================================

-- ---------------------------------------------------------------------
-- Pergunta: para cada área (stores.area), mostrar
--   1. quantas lojas a área tem
--   2. quantos pedidos essas lojas receberam
--   3. quantos desses pedidos foram cancelados (orders.status = 'cancelled')
--
-- Lições:
-- * GROUP BY = grão do enunciado. "Para cada área" -> GROUP BY s.area.
--   Agrupar por store_id ou order_id muda o grão (uma linha por loja/pedido).
-- * stores à esquerda + LEFT JOIN: áreas cujas lojas não têm pedido
--   (Garças, Jardim Montanhês) aparecem com 0. Com INNER JOIN sumiriam.
-- * Fan-out: depois do JOIN 1:N, cada loja se repete uma vez por pedido.
--   COUNT(s.store_id) contaria pedidos; COUNT(DISTINCT s.store_id) conta lojas.
--   Hoje cada área tem 1 loja, então o erro não apareceria nos dados atuais.
-- * COUNT(o.order_id) ignora NULL: loja sem pedido soma 0 (COUNT(*) daria 1).
-- * Cancelados com FILTER, não com WHERE: o WHERE cortaria os pedidos não
--   cancelados das outras colunas. FILTER vai colado no agregado, não solto.
--   (Snowflake/BigQuery: COUNTIF(...) ou SUM(CASE WHEN ... THEN 1 ELSE 0 END))
-- * ORDER BY pode usar o alias (avaliado depois do SELECT). Desempate por
--   s.area deixa a ordem determinística quando há empate em orders.
-- * Pegadinha: stores e orders têm coluna status. Usar alias (o.status).
-- ---------------------------------------------------------------------

SELECT s.area,
       COUNT(DISTINCT s.store_id)                                  AS stores,
       COUNT(o.order_id)                                           AS orders,
       COUNT(o.order_id) FILTER (WHERE o.status = 'cancelled')     AS orders_cancelled
FROM stores s
LEFT JOIN orders o ON o.store_id = s.store_id
GROUP BY s.area
ORDER BY orders DESC, s.area;

-- Conferência (14/12): as colunas somam 20 lojas, 420 pedidos, 18 cancelados
SELECT SUM(stores) AS stores, SUM(orders) AS orders, SUM(orders_cancelled) AS cancelled
FROM (
    SELECT s.area,
           COUNT(DISTINCT s.store_id)                              AS stores,
           COUNT(o.order_id)                                       AS orders,
           COUNT(o.order_id) FILTER (WHERE o.status = 'cancelled') AS orders_cancelled
    FROM stores s
    LEFT JOIN orders o ON o.store_id = s.store_id
    GROUP BY s.area
) t;

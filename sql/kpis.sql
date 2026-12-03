-- =====================================================================
-- CONSULTAS DE INDICADORES (KPIs) - banco data/logistica.db (SQLite)
-- Cada bloco começa com "-- name: <nome>" e é lido por src/relatorio.py
-- =====================================================================

-- name: resumo_geral
-- Visão consolidada do período inteiro
SELECT
    COUNT(*)                                              AS total_pedidos,
    ROUND(SUM(valor_pedido), 2)                           AS faturamento,
    ROUND(AVG(valor_pedido), 2)                           AS ticket_medio,
    ROUND(100.0 * AVG(CASE WHEN status = 'Entregue' THEN no_prazo END), 1) AS otd_pct,
    ROUND(100.0 * SUM(status = 'Devolvido') / COUNT(*), 2) AS taxa_devolucao_pct,
    ROUND(AVG(CASE WHEN status = 'Entregue' THEN lead_time_dias END), 2) AS lead_time_medio_dias,
    ROUND(100.0 * SUM(custo_frete) / SUM(valor_pedido), 2) AS frete_sobre_faturamento_pct
FROM fato_entregas;

-- name: por_mes
-- Evolução mensal: volume, faturamento e entregas no prazo (OTD)
SELECT
    mes,
    COUNT(*)                                              AS pedidos,
    ROUND(SUM(valor_pedido), 2)                           AS faturamento,
    ROUND(100.0 * AVG(CASE WHEN status = 'Entregue' THEN no_prazo END), 1) AS otd_pct,
    ROUND(SUM(custo_frete), 2)                            AS custo_frete
FROM fato_entregas
GROUP BY mes
ORDER BY mes;

-- name: por_rota
-- Desempenho por rota: onde estão os atrasos e o custo de frete
SELECT
    id_rota,
    nome_rota,
    regiao,
    COUNT(*)                                              AS pedidos,
    ROUND(SUM(valor_pedido), 2)                           AS faturamento,
    ROUND(100.0 * AVG(CASE WHEN status = 'Entregue' THEN no_prazo END), 1) AS otd_pct,
    ROUND(AVG(CASE WHEN status = 'Entregue' AND dias_atraso > 0 THEN dias_atraso END), 1) AS atraso_medio_dias,
    ROUND(100.0 * SUM(custo_frete) / SUM(valor_pedido), 2) AS frete_sobre_faturamento_pct
FROM fato_entregas
GROUP BY id_rota, nome_rota, regiao
ORDER BY otd_pct ASC;

-- name: top_clientes
-- Curva ABC: 20 maiores clientes e participação acumulada no faturamento
WITH fat AS (
    SELECT id_cliente, nome_cliente, cidade, segmento,
           COUNT(*) AS pedidos, SUM(valor_pedido) AS faturamento
    FROM fato_entregas
    GROUP BY id_cliente, nome_cliente, cidade, segmento
),
acum AS (
    SELECT *,
           100.0 * SUM(faturamento) OVER (ORDER BY faturamento DESC)
                 / SUM(faturamento) OVER ()               AS pct_acumulado
    FROM fat
)
SELECT id_cliente, nome_cliente, cidade, segmento, pedidos,
       ROUND(faturamento, 2) AS faturamento,
       ROUND(pct_acumulado, 1) AS pct_acumulado,
       CASE WHEN pct_acumulado <= 80 THEN 'A'
            WHEN pct_acumulado <= 95 THEN 'B' ELSE 'C' END AS classe_abc
FROM acum
ORDER BY faturamento DESC
LIMIT 20;

-- name: por_segmento
SELECT
    segmento,
    COUNT(DISTINCT id_cliente)                            AS clientes,
    COUNT(*)                                              AS pedidos,
    ROUND(SUM(valor_pedido), 2)                           AS faturamento,
    ROUND(AVG(valor_pedido), 2)                           AS ticket_medio
FROM fato_entregas
GROUP BY segmento
ORDER BY faturamento DESC;

-- name: por_veiculo
-- Uso da frota por tipo de veículo
SELECT
    tipo,
    COUNT(*)                                              AS pedidos,
    ROUND(SUM(peso_kg), 0)                                AS peso_total_kg,
    ROUND(SUM(custo_frete), 2)                            AS custo_frete,
    ROUND(SUM(custo_frete) / SUM(peso_kg), 3)             AS custo_por_kg
FROM fato_entregas
GROUP BY tipo
ORDER BY custo_frete DESC;

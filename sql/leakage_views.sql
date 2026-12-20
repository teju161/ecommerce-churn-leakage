DROP VIEW IF EXISTS v_customer_churn;
CREATE VIEW v_customer_churn AS
WITH customer_summary AS (
    SELECT
        customer_id,
        COUNT(*) AS total_orders,
        MAX(order_date) AS last_order_date,
        ROUND(SUM(net_revenue), 2) AS total_net_revenue,
        CAST(julianday('2026-12-01') - julianday(MAX(order_date)) AS INTEGER) AS days_since_last_order
    FROM orders
    GROUP BY customer_id
)
SELECT
    customer_id,
    total_orders,
    last_order_date,
    days_since_last_order,
    total_net_revenue,
    CASE
        WHEN days_since_last_order > 60 THEN 'Churned'
        WHEN days_since_last_order > 30 THEN 'At Risk'
        ELSE 'Active'
    END AS churn_status
FROM customer_summary;

DROP VIEW IF EXISTS v_revenue_leakage;
CREATE VIEW v_revenue_leakage AS
SELECT
    order_id,
    customer_id,
    category,
    channel,
    order_date,
    subtotal,
    discount,
    refund_amt,
    ROUND(subtotal * 0.15, 2) AS expected_sla_refund,
    ROUND(
        CASE
            WHEN sla_breached = 1 AND refund_amt = 0 THEN subtotal * 0.15
            ELSE 0
        END,
        2
    ) AS unlogged_refund_leak
FROM orders
WHERE sla_breached = 1 AND refund_amt = 0;

DROP VIEW IF EXISTS v_category_leakage_summary;
CREATE VIEW v_category_leakage_summary AS
SELECT
    category,
    COUNT(*) AS total_orders,
    ROUND(SUM(subtotal), 2) AS gross_subtotal,
    ROUND(SUM(discount), 2) AS total_discounts,
    ROUND(SUM(net_revenue), 2) AS net_revenue,
    SUM(CASE WHEN sla_breached = 1 AND refund_amt = 0 THEN 1 ELSE 0 END) AS leak_orders,
    ROUND(SUM(CASE WHEN sla_breached = 1 AND refund_amt = 0 THEN subtotal * 0.15 ELSE 0 END), 2) AS estimated_leak
FROM orders
GROUP BY category;
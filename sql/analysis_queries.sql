-- Phase 4: Analytical SQL Queries for Order Fulfillment & Cancellation Analytics
-- Executed directly against database/orders.db by scripts/sql_analysis.py.
-- Each named block starts with `-- [QUERY: <name>]` so both humans and scripts
-- run the exact same SQL statements without duplication.

-- [QUERY: total_orders_and_kpis_by_cohort]
-- Computes Total Orders, Cancelled Orders, Cancellation Rate, Delivered Orders,
-- Delivered Share, Shipped Not Delivered, and Pending/Other Incomplete Orders
-- for both the Full Dataset Cohort and Mature Reporting Cohort (2017-01 to 2018-08).
WITH cohort_rows AS (
    SELECT 'Full Dataset Cohort (2016-09-04 to 2018-10-17)' AS cohort_name, *
    FROM orders
    UNION ALL
    SELECT 'Mature Reporting Cohort (2017-01-01 to 2018-08-31)' AS cohort_name, *
    FROM orders
    WHERE order_purchase_timestamp >= '2017-01-01 00:00:00'
      AND order_purchase_timestamp <= '2018-08-31 23:59:59'
)
SELECT
    cohort_name,
    COUNT(DISTINCT order_id) AS total_distinct_orders,
    COUNT(DISTINCT CASE WHEN order_status = 'canceled' THEN order_id END) AS cancelled_distinct_orders,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN order_status = 'canceled' THEN order_id END)
        / COUNT(DISTINCT order_id),
        4
    ) AS cancellation_rate_pct,
    COUNT(DISTINCT CASE WHEN order_status = 'delivered' THEN order_id END) AS delivered_distinct_orders,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN order_status = 'delivered' THEN order_id END)
        / COUNT(DISTINCT order_id),
        4
    ) AS delivered_share_pct,
    COUNT(DISTINCT CASE WHEN order_status = 'shipped' THEN order_id END) AS shipped_not_delivered_orders,
    COUNT(
        DISTINCT CASE
            WHEN order_status IN ('unavailable', 'invoiced', 'processing', 'created', 'approved')
            THEN order_id
        END
    ) AS pending_and_other_incomplete_orders,
    COUNT(DISTINCT CASE WHEN status_group = 'incomplete' THEN order_id END) AS total_incomplete_orders
FROM cohort_rows
GROUP BY cohort_name
ORDER BY total_distinct_orders DESC;

-- [QUERY: fulfillment_status_distribution]
-- Breakdown across all 8 raw Olist order statuses and grouped status classifications.
SELECT
    order_status,
    status_group,
    COUNT(DISTINCT order_id) AS distinct_orders,
    ROUND(
        100.0 * COUNT(DISTINCT order_id) / (SELECT COUNT(DISTINCT order_id) FROM orders),
        4
    ) AS share_of_total_pct
FROM orders
GROUP BY order_status, status_group
ORDER BY distinct_orders DESC;

-- [QUERY: orders_by_region]
-- 1:1 join between orders and customers on customer_id, grouped by region.
SELECT
    c.customer_region,
    COUNT(DISTINCT o.order_id) AS total_distinct_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'delivered' THEN o.order_id END) AS delivered_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'canceled' THEN o.order_id END) AS cancelled_orders,
    COUNT(DISTINCT CASE WHEN o.status_group = 'incomplete' THEN o.order_id END) AS incomplete_orders,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN o.order_status = 'delivered' THEN o.order_id END)
        / COUNT(DISTINCT o.order_id),
        4
    ) AS fulfillment_rate_pct,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN o.order_status = 'canceled' THEN o.order_id END)
        / COUNT(DISTINCT o.order_id),
        4
    ) AS cancellation_rate_pct,
    ROUND(AVG(o.total_delivery_days_clean), 4) AS avg_total_delivery_days
FROM orders o
INNER JOIN customers c ON o.customer_id = c.customer_id
GROUP BY c.customer_region
ORDER BY total_distinct_orders DESC;

-- [QUERY: orders_by_product_category]
-- 1-to-many join (orders -> order_items -> products) using COUNT(DISTINCT o.order_id)
-- so orders with multiple line items in the same category are NEVER double-counted.
-- Orders with no item rows are retained via LEFT JOIN as 'no_item_records'.
SELECT
    COALESCE(p.product_category_clean, 'no_item_records') AS product_category,
    COUNT(DISTINCT o.order_id) AS distinct_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'delivered' THEN o.order_id END) AS delivered_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'canceled' THEN o.order_id END) AS cancelled_orders,
    COUNT(DISTINCT CASE WHEN o.status_group = 'incomplete' THEN o.order_id END) AS incomplete_orders,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN o.order_status = 'canceled' THEN o.order_id END)
        / COUNT(DISTINCT o.order_id),
        4
    ) AS cancellation_rate_pct,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN o.order_status = 'delivered' THEN o.order_id END)
        / COUNT(DISTINCT o.order_id),
        4
    ) AS fulfillment_rate_pct,
    COUNT(oi.order_item_id) AS total_line_items,
    ROUND(COALESCE(SUM(oi.item_total_value), 0.0), 2) AS total_item_gross_value
FROM orders o
LEFT JOIN order_items oi ON o.order_id = oi.order_id
LEFT JOIN products p ON oi.product_id = p.product_id
GROUP BY COALESCE(p.product_category_clean, 'no_item_records')
ORDER BY distinct_orders DESC, product_category ASC;

-- [QUERY: join_duplication_verification]
-- Proves why naive COUNT(*) over a 1-to-many join inflates order counts, while
-- COUNT(DISTINCT o.order_id) returns exact order counts.
SELECT
    COUNT(*) AS joined_row_count_naive,
    COUNT(DISTINCT o.order_id) AS true_distinct_orders,
    COUNT(*) - COUNT(DISTINCT o.order_id) AS inflated_extra_rows_if_not_distinct
FROM orders o
LEFT JOIN order_items oi ON o.order_id = oi.order_id;

-- [QUERY: weekly_order_trends]
-- Computes Monday-start weeks directly from order_purchase_timestamp in SQLite.
SELECT
    date(o.order_purchase_timestamp, 'weekday 0', '-6 days') AS purchase_week_start,
    COUNT(DISTINCT o.order_id) AS weekly_order_count,
    COUNT(DISTINCT CASE WHEN o.order_status = 'delivered' THEN o.order_id END) AS delivered_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'canceled' THEN o.order_id END) AS cancelled_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'shipped' THEN o.order_id END) AS shipped_not_delivered_orders,
    COUNT(
        DISTINCT CASE
            WHEN o.order_status IN ('unavailable', 'invoiced', 'processing', 'created', 'approved')
            THEN o.order_id
        END
    ) AS pending_other_incomplete_orders,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN o.order_status = 'canceled' THEN o.order_id END)
        / COUNT(DISTINCT o.order_id),
        4
    ) AS weekly_cancellation_rate_pct,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN o.order_status = 'delivered' THEN o.order_id END)
        / COUNT(DISTINCT o.order_id),
        4
    ) AS weekly_delivered_share_pct,
    CASE
        WHEN date(o.order_purchase_timestamp, 'weekday 0', '-6 days') >= '2017-01-02'
         AND date(o.order_purchase_timestamp, 'weekday 0', '-6 days') <= '2018-08-20'
        THEN 1
        ELSE 0
    END AS is_mature_full_week
FROM orders o
GROUP BY date(o.order_purchase_timestamp, 'weekday 0', '-6 days')
ORDER BY purchase_week_start ASC;

-- [QUERY: duration_kpis_summary]
-- Computes valid observation counts and average durations directly in SQLite
-- using julianday() for both cohorts, excluding missing/negative/ineligible rows.
WITH cohort_rows AS (
    SELECT 'Full Dataset Cohort (2016-09-04 to 2018-10-17)' AS cohort_name, *
    FROM orders
    UNION ALL
    SELECT 'Mature Reporting Cohort (2017-01-01 to 2018-08-31)' AS cohort_name, *
    FROM orders
    WHERE order_purchase_timestamp >= '2017-01-01 00:00:00'
      AND order_purchase_timestamp <= '2018-08-31 23:59:59'
)
SELECT
    cohort_name,
    'order_to_ship (delivered+shipped)' AS duration_metric,
    COUNT(*) AS valid_observations,
    ROUND(
        AVG(julianday(order_delivered_carrier_date) - julianday(order_purchase_timestamp)),
        4
    ) AS avg_duration_days
FROM cohort_rows
WHERE order_status IN ('delivered', 'shipped')
  AND order_delivered_carrier_date IS NOT NULL
  AND julianday(order_delivered_carrier_date) >= julianday(order_purchase_timestamp)
GROUP BY cohort_name

UNION ALL

SELECT
    cohort_name,
    'order_to_ship (delivered_only)' AS duration_metric,
    COUNT(*) AS valid_observations,
    ROUND(
        AVG(julianday(order_delivered_carrier_date) - julianday(order_purchase_timestamp)),
        4
    ) AS avg_duration_days
FROM cohort_rows
WHERE order_status = 'delivered'
  AND order_delivered_carrier_date IS NOT NULL
  AND julianday(order_delivered_carrier_date) >= julianday(order_purchase_timestamp)
GROUP BY cohort_name

UNION ALL

SELECT
    cohort_name,
    'ship_to_delivery (delivered)' AS duration_metric,
    COUNT(*) AS valid_observations,
    ROUND(
        AVG(julianday(order_delivered_customer_date) - julianday(order_delivered_carrier_date)),
        4
    ) AS avg_duration_days
FROM cohort_rows
WHERE order_status = 'delivered'
  AND order_delivered_carrier_date IS NOT NULL
  AND order_delivered_customer_date IS NOT NULL
  AND julianday(order_delivered_customer_date) >= julianday(order_delivered_carrier_date)
GROUP BY cohort_name

UNION ALL

SELECT
    cohort_name,
    'total_order_to_delivery (delivered)' AS duration_metric,
    COUNT(*) AS valid_observations,
    ROUND(
        AVG(julianday(order_delivered_customer_date) - julianday(order_purchase_timestamp)),
        4
    ) AS avg_duration_days
FROM cohort_rows
WHERE order_status = 'delivered'
  AND order_delivered_customer_date IS NOT NULL
  AND julianday(order_delivered_customer_date) >= julianday(order_purchase_timestamp)
GROUP BY cohort_name
ORDER BY cohort_name ASC, duration_metric ASC;

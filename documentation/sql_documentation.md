# SQL & SQLite Documentation

This document describes the relational SQLite schema (`database/orders.db`), analytical SQL queries (`sql/analysis_queries.sql`), database loading script (`scripts/sql_analysis.py`), and numeric reconciliation against Phase 3 Python KPIs.

---

## 1. Database Schema (`sql/create_tables.sql`)

`database/orders.db` enforces `PRAGMA foreign_keys = ON;` and organizes the cleaned data into four normalized tables:

```text
customers (customer_id PK)
    └── 1:1 ──▶ orders (order_id PK, customer_id FK UNIQUE)
                    └── 1:many ──▶ order_items (PK: order_id, order_item_id; FKs: order_id, product_id)
                                        ▲
products (product_id PK) ───────────────┘
```

| Table | Primary Key | Foreign Keys | Row Count | Purpose |
|---|---|---|---:|---|
| `customers` | `customer_id` | — | 99,441 | Standardized city, state (`UF`), and 5 Brazilian macro-regions |
| `products` | `product_id` | — | 32,951 | Product dimensions, Portuguese category, English translation, fallback clean category |
| `orders` | `order_id` | `customer_id → customers(customer_id)` | 99,441 | Order status, status flags, ISO-8601 timestamps, audited raw & clean durations, item totals |
| `order_items` | `(order_id, order_item_id)` | `order_id → orders(order_id)`, `product_id → products(product_id)` | 112,650 | Line-item price, freight, shipping limit timestamp, seller ID |

Additional safeguards:
- `CHECK` constraints validate `status_group IN ('delivered', 'canceled', 'incomplete')` and `0/1` boolean columns.
- Nine indexes (`idx_customers_region`, `idx_customers_state`, `idx_products_category`, `idx_orders_status`, `idx_orders_status_group`, `idx_orders_purchase_ts`, `idx_orders_week_start`, `idx_order_items_order_id`, `idx_order_items_product_id`) accelerate filtering and joins.

---

## 2. Analytical Queries (`sql/analysis_queries.sql`)

`sql/analysis_queries.sql` uses named `-- [QUERY: <name>]` sections executed directly by `scripts/sql_analysis.py` so there is no SQL duplication in Python:

1. **`total_orders_and_kpis_by_cohort`**: Computes total distinct orders, cancelled orders, cancellation rate, delivered orders, fulfillment rate, shipped-not-delivered, pending/other incomplete, and total incomplete orders across both the Full Dataset Cohort (`99,441`) and Mature Reporting Cohort (`99,092`).
2. **`fulfillment_status_distribution`**: Order counts and percentage shares across all 8 raw `order_status` values.
3. **`orders_by_region`**: 1:1 `INNER JOIN` between `orders` and `customers` grouped by `customer_region`, returning order counts, status breakdown, fulfillment/cancellation rates, and average total delivery duration.
4. **`orders_by_product_category`**: `LEFT JOIN` from `orders` → `order_items` → `products` using `COUNT(DISTINCT o.order_id)` so multi-item orders in the same category are never double-counted, and orders without items appear under `'no_item_records'`.
5. **`join_duplication_verification`**: Demonstrates that naive `COUNT(*)` over `orders LEFT JOIN order_items` yields `113,425` rows (`13,984` extra rows), whereas `COUNT(DISTINCT o.order_id)` yields the exact `99,441` distinct orders.
6. **`weekly_order_trends`**: Groups by Monday-start week computed directly in SQLite via `date(o.order_purchase_timestamp, 'weekday 0', '-6 days')`.
7. **`duration_kpis_summary`**: Computes `order_to_ship`, `ship_to_delivery`, and `total_order_to_delivery` directly from raw ISO-8601 timestamps via `julianday(end) - julianday(start)`, excluding missing, negative, and non-eligible records.

---

## 3. Running & Reconciling SQL vs. Python

```powershell
.\venv\Scripts\python.exe scripts\sql_analysis.py
```

- Rebuilds `database/orders.db` from `sql/create_tables.sql` and verifies `PRAGMA foreign_key_check;` returns `0` violations.
- Executes every query block from `sql/analysis_queries.sql` and compares all 32 scalar cohort KPIs and 101 weekly rows against `scripts/kpi_calculations.py`.
- Generates [`reports/phase4_sql_vs_python_comparison.md`](../reports/phase4_sql_vs_python_comparison.md), confirming **`abs_diff = 0.0`** across all metrics and weeks.

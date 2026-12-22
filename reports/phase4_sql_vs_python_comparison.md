# Phase 4 SQL & SQLite Verification Report

**Database:** `database/orders.db`  
**Schema Script:** `sql/create_tables.sql`  
**Query Script:** `sql/analysis_queries.sql`

---

## 1. Loaded Table Counts & Referential Integrity

| Table | Primary Key | Row Count | Foreign Key Violations |
|---|---|---:|---:|
| `customers` | `customer_id` | 99,441 | 0 |
| `products` | `product_id` | 32,951 | 0 |
| `orders` | `order_id` | 99,441 | 0 |
| `order_items` | `(order_id, order_item_id)` | 112,650 | 0 |

---

## 2. One-to-Many Join Double-Counting Check

- `orders LEFT JOIN order_items` naive `COUNT(*)`: **113,425** rows
- `COUNT(DISTINCT o.order_id)`: **99,441** distinct orders
- Inflated rows avoided by `DISTINCT`: **13,984** rows

---

## 3. SQL vs. Python KPI Comparison

| Cohort | Metric | Python Value | SQLite Value | Abs Diff | Exact Match |
|---|---|---:|---:|---:|:---:|
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `total_distinct_orders` | 99441.0 | 99441.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `cancelled_distinct_orders` | 625.0 | 625.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `cancellation_rate_pct` | 0.6285 | 0.6285 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `delivered_distinct_orders` | 96478.0 | 96478.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `delivered_share_pct` | 97.0203 | 97.0203 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `shipped_not_delivered_orders` | 1107.0 | 1107.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `pending_and_other_incomplete_orders` | 1231.0 | 1231.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `total_incomplete_orders` | 2338.0 | 2338.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `order_to_ship (delivered+shipped) :: valid_n` | 97417.0 | 97417.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `order_to_ship (delivered+shipped) :: avg_days` | 3.2412 | 3.2412 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `order_to_ship (delivered_only) :: valid_n` | 96311.0 | 96311.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `order_to_ship (delivered_only) :: avg_days` | 3.2349 | 3.2349 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `ship_to_delivery (delivered) :: valid_n` | 96446.0 | 96446.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `ship_to_delivery (delivered) :: avg_days` | 9.3333 | 9.3333 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `total_order_to_delivery (delivered) :: valid_n` | 96470.0 | 96470.0 | 0.0 | Yes |
| Full Dataset Cohort (2016-09-04 to 2018-10-17) | `total_order_to_delivery (delivered) :: avg_days` | 12.5582 | 12.5582 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `total_distinct_orders` | 99092.0 | 99092.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `cancelled_distinct_orders` | 580.0 | 580.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `cancellation_rate_pct` | 0.5853 | 0.5853 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `delivered_distinct_orders` | 96211.0 | 96211.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `delivered_share_pct` | 97.0926 | 97.0926 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `shipped_not_delivered_orders` | 1097.0 | 1097.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `pending_and_other_incomplete_orders` | 1204.0 | 1204.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `total_incomplete_orders` | 2301.0 | 2301.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `order_to_ship (delivered+shipped) :: valid_n` | 97140.0 | 97140.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `order_to_ship (delivered+shipped) :: avg_days` | 3.2097 | 3.2097 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `order_to_ship (delivered_only) :: valid_n` | 96044.0 | 96044.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `order_to_ship (delivered_only) :: avg_days` | 3.205 | 3.205 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `ship_to_delivery (delivered) :: valid_n` | 96183.0 | 96183.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `ship_to_delivery (delivered) :: avg_days` | 9.3429 | 9.3429 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `total_order_to_delivery (delivered) :: valid_n` | 96203.0 | 96203.0 | 0.0 | Yes |
| Mature Reporting Cohort (2017-01-01 to 2018-08-31) | `total_order_to_delivery (delivered) :: avg_days` | 12.5385 | 12.5385 | 0.0 | Yes |

### Weekly Trend Reconciliation (`101` weeks)
- Python weeks: **101** vs. SQLite weeks: **101**
- `weekly_order_count` mismatches: **0**
- `cancelled_orders` mismatches: **0**
- Max absolute difference in `weekly_cancellation_rate_pct`: **0.0** percentage points

### Notes on Any SQL vs. Python Differences
- Max absolute difference across all scalar KPIs (counts, rates, valid sample sizes, and mean durations): **0.0**.
- Duration calculations in SQLite use `julianday(end) - julianday(start)` (IEEE-754 Julian day float) compared against Pandas nanosecond `timedelta.dt.total_seconds() / 86400.0`.
- Any `0.0001` difference (if present) arises solely from tie-breaking differences between SQLite `ROUND(..., 4)` (round half away from zero) and Python `round(..., 4)` (round half to even) or 15-digit IEEE-754 Julian day representation.

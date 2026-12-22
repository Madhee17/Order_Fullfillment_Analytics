# KPI Dictionary — Order Fulfillment & Cancellation Analytics

**Dataset:** Brazilian E-Commerce Public Dataset by Olist (`data/processed/orders_cleaned.csv`)  
**Order Grain Enforced:** `1` row = `1` unique `order_id` (`COUNT(DISTINCT order_id)`).  
**Reference Snapshot Date:** `2018-10-17 17:30:18` (latest observed timestamp across purchase and delivery timestamps).

---

## 1. Reporting Cohort & Reference Date Policy

Two cohorts are reported side by side for complete transparency:

1. **Full Dataset Cohort (`2016-09-04` to `2018-10-17`, `n = 99,441` distinct orders):**  
   Includes every record in the Olist public snapshot.
2. **Mature Complete-Month Reporting Cohort (`2017-01-01` to `2018-08-31`, `n = 99,092` distinct orders):**  
   Recommended baseline for trend comparisons and rate benchmarking. It excludes:
   - **Early 2016 beta ramp-up (`2016-09` to `2016-12`):** `329` sparse orders across partial months (with zero orders in `2016-11`).
   - **Post-cutoff extraction tail (`2018-09-01` to `2018-10-17`):** `20` orders (`19` `canceled`, `1` `shipped`, **`0` `delivered`**). Normal storefront purchase ingestion ended at the end of August 2018 (`last delivered purchase = 2018-08-29 15:00:37`), so including September–October 2018 in weekly rates produces artificial `85.7%–100.0%` cancellation spikes.

All status-rate denominators include **every distinct order in the defined cohort** (delivered + cancelled + shipped + pending/other incomplete orders). Incomplete orders are **never** classified as cancelled.

---

## 2. Core Business KPIs

| # | KPI Name | Formula | Numerator | Denominator | Exclusions & Rules | Business Interpretation |
|---|---|---|---|---|---|---|
| 1 | **Total Distinct Orders** | `COUNT(DISTINCT order_id)` | Distinct `order_id` count in cohort | N/A (absolute count) | None within defined cohort; item-level joins must never multiply rows | Total marketplace order demand volume (`99,441` full; `99,092` mature cohort). |
| 2 | **Cancelled Distinct Orders** | `COUNT(DISTINCT order_id WHERE order_status = 'canceled')` | Distinct `order_id`s with `order_status = 'canceled'` | N/A (absolute count) | Excludes non-delivered incomplete statuses (`shipped`, `unavailable`, `invoiced`, `processing`, `created`, `approved`) | Total orders explicitly marked cancelled (`625` full; `580` mature cohort). |
| 3 | **Cancellation Rate** | `(Cancelled Distinct Orders / Total Distinct Orders) × 100` | Distinct `order_id`s with `order_status = 'canceled'` | All distinct `order_id`s in the defined cohort (including delivered, cancelled, shipped, and incomplete orders) | No status exclusions from denominator within the cohort | Share of placed orders that ended in explicit cancellation (`0.6285%` full; `0.5853%` mature cohort). |
| 4 | **Delivered Distinct Orders** | `COUNT(DISTINCT order_id WHERE order_status = 'delivered')` | Distinct `order_id`s with `order_status = 'delivered'` | N/A (absolute count) | Excludes `canceled` and all `incomplete` statuses | Total orders successfully fulfilled to the end customer (`96,478` full; `96,211` mature cohort). |
| 5 | **Delivered Share of Total Orders (Fulfillment Rate)** | `(Delivered Distinct Orders / Total Distinct Orders) × 100` | Distinct `order_id`s with `order_status = 'delivered'` | All distinct `order_id`s in the defined cohort | No status exclusions from denominator within the cohort | Overall end-to-end fulfillment completion rate (`97.0203%` full; `97.0926%` mature cohort). |
| 6 | **Shipped but Not Delivered Orders** | `COUNT(DISTINCT order_id WHERE order_status = 'shipped')` | Distinct `order_id`s with `order_status = 'shipped'` | N/A (or Total Distinct Orders for share) | Excluded from `canceled` and `delivered` counts | Orders handed over to the logistics carrier that have no recorded customer delivery as of `2018-10-17` (`1,107` full / `1.1132%`; `1,097` mature / `1.1071%`). |
| 7 | **Pending and Other Incomplete Orders** | `COUNT(DISTINCT order_id WHERE order_status IN ('unavailable', 'invoiced', 'processing', 'created', 'approved'))` | Distinct `order_id`s in pre-shipment non-cancelled statuses | N/A (or Total Distinct Orders for share) | Never classified as cancelled; combined with KPI 6 (`1,107 + 1,231 = 2,338`), represents total incomplete orders | Pre-shipment backlog or stock unavailability (`1,231` full / `1.2379%`: `unavailable=609`, `invoiced=314`, `processing=301`, `created=5`, `approved=2`; `1,204` mature / `1.2150%`). |
| 8 | **Average Order-to-Ship Duration** | `MEAN((order_delivered_carrier_date - order_purchase_timestamp) / 86400s)` | Sum of valid non-negative purchase-to-carrier days across eligible orders | Count of eligible observations (`n`) with valid non-null timestamps and duration `>= 0` | Excludes missing timestamps (`1,783` total; `2` in delivered/shipped), `75` `canceled` orders with carrier dates, and `166` negative durations (`carrier < purchase`). Missing timestamps are never treated as `0`. | Measures seller/warehouse handling speed from checkout to carrier handover (`3.2412` days, `n=97,417` full; `3.2097` days, `n=97,140` mature). Delivered-only sensitivity check: `3.2349` days (`n=96,311` full). |
| 9 | **Average Ship-to-Delivery Duration** | `MEAN((order_delivered_customer_date - order_delivered_carrier_date) / 86400s)` | Sum of valid non-negative carrier-to-customer days across delivered orders | Count of eligible delivered observations (`n`) with both timestamps and duration `>= 0` | Restricted to `delivered` orders; excludes `9` delivered orders missing carrier/customer dates, `6` `canceled` orders with delivery dates, and `23` negative durations (`customer < carrier`). | Measures last-mile carrier transit speed (`9.3333` days, `n=96,446` full; `9.3429` days, `n=96,183` mature). |
| 10 | **Average Total Order-to-Delivery Duration** | `MEAN((order_delivered_customer_date - order_purchase_timestamp) / 86400s)` | Sum of valid non-negative purchase-to-customer days across delivered orders | Count of eligible delivered observations (`n`) with customer delivery timestamp and duration `>= 0` | Restricted to `delivered` orders; excludes `8` delivered orders missing `order_delivered_customer_date`, `6` `canceled` orders with delivery dates, and `0` negative durations. | Measures total end-to-end wait time experienced by the buyer (`12.5582` days, `n=96,470` full; `12.5385` days, `n=96,203` mature). |
| 11 | **Weekly Order Count** | `COUNT(DISTINCT order_id)` grouped by `purchase_week_start` (Monday start) | Distinct `order_id`s placed in calendar week `w` | N/A (weekly volume count) | Flag `is_mature_full_week = True` identifies `86` complete Mon–Sun steady-state weeks (`2017-01-02` to `2018-08-20`) | Tracks weekly marketplace demand seasonality and growth (`avg 1,150.72` orders/week across mature weeks; range `46` to `3,008`). |
| 12 | **Weekly Cancellation Rate** | `(Weekly Cancelled Distinct Orders / Weekly Order Count) × 100` | Distinct `canceled` `order_id`s purchased in week `w` | All distinct `order_id`s purchased in week `w` | Post-cutoff partial weeks (`>= 2018-08-27`) and early 2016 weeks are flagged `is_mature_full_week = False` to avoid small-denominator/cutoff distortion | Monitors operational cancellation spikes over time (`avg 0.6226%` across the `86` mature full weeks; range `0.0000%` to `2.5000%`). |

---

## 3. Negative Duration Investigation Summary

No rows are silently deleted from `orders_cleaned.csv`. Negative durations are preserved in `*_raw` columns, flagged, and excluded only from duration averages:

- **Order-to-Ship (`order_delivered_carrier_date < order_purchase_timestamp`):** `166` orders (`165` `delivered`, `1` `shipped`), median `-0.5999` hours, worst outlier `-171.2124` days (`order_id = 7c48bb55e8e4f7e56d412e9653db37bc`: purchase `2018-07-16`, carrier `2018-01-26`). Most are small timestamp clock-skew differences under 2.5 hours.
- **Approved-to-Carrier (`order_delivered_carrier_date < order_approved_at`):** `1,359` orders (`1,350` `delivered`, `9` `shipped`), occurring when carrier handover timestamps precede delayed payment approval (e.g., *boleto* or batch sync). Using `order_purchase_timestamp` as the anchor for order-to-ship aligns additively with total delivery duration (`order_to_ship + ship_to_delivery = total_delivery`).
- **Ship-to-Delivery (`order_delivered_customer_date < order_delivered_carrier_date`):** `23` `delivered` orders, median `-39.8644` hours, min `-16.0962` days (`order_id = c1e2bf2b7dd3309f2f5356c6b63968fa`), indicating out-of-order carrier/delivery scan entries.
- **Total Delivery (`order_delivered_customer_date < order_purchase_timestamp`):** `0` orders.
- **Non-delivered with delivery timestamp:** `6` `canceled` orders contain a populated `order_delivered_customer_date` and are excluded from all delivery KPIs.

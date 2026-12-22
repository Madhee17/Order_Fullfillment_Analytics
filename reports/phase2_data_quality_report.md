# Phase 2 Data Quality Report — Dataset Understanding & Cleaning

**Source Directory:** `data/raw/` (read-only, untouched)  
**Processed Outputs:** `data/processed/`

---

## 1. Raw Dataset Inventory & Missing / Duplicate Summary

| Dataset | Rows | Columns | Exact Duplicate Rows | Total Null Cells | Key Notes |
|---|---:|---:|---:|---:|---|
| `olist_orders_dataset.csv` | 99,441 | 8 | 0 | 4,908 | Nulls: `order_approved_at` (160), `order_delivered_carrier_date` (1,783), `order_delivered_customer_date` (2,965) |
| `olist_customers_dataset.csv` | 99,441 | 5 | 0 | 0 | Nulls: None |
| `olist_order_items_dataset.csv` | 112,650 | 7 | 0 | 0 | Nulls: None |
| `olist_products_dataset.csv` | 32,951 | 9 | 0 | 2,448 | Nulls: `product_category_name` (610), `product_name_lenght` (610), `product_description_lenght` (610), `product_photos_qty` (610), `product_weight_g` (2), `product_length_cm` (2), `product_height_cm` (2), `product_width_cm` (2) |
| `product_category_name_translation.csv` | 71 | 2 | 0 | 0 | Nulls: None |

---

## 2. Unique Order Statuses & Incomplete vs. Cancelled Classification

| Raw `order_status` | Classified `status_group` | Order Count | Share |
|---|---|---:|---:|
| `delivered` | `delivered` | 96,478 | 97.02% |
| `shipped` | `incomplete` | 1,107 | 1.11% |
| `canceled` | `canceled` | 625 | 0.63% |
| `unavailable` | `incomplete` | 609 | 0.61% |
| `invoiced` | `incomplete` | 314 | 0.32% |
| `processing` | `incomplete` | 301 | 0.30% |
| `created` | `incomplete` | 5 | 0.01% |
| `approved` | `incomplete` | 2 | 0.00% |

- **Rule enforced:** Only `canceled` orders (`625`) are classified as cancelled. Intermediate/non-delivered statuses (`shipped`, `unavailable`, `invoiced`, `processing`, `created`, `approved`) remain classified as `incomplete` (`2,338` orders).

---

## 3. Duplicate `order_id` & Multi-Item Order Investigation

- `olist_orders_dataset.csv`: **99,441** rows, **99,441** distinct `order_id`s (**0** duplicates).
- `olist_order_items_dataset.csv`: **112,650** rows covering **98,666** distinct `order_id`s, with **0** duplicate `(order_id, order_item_id)` pairs.
- **Legitimate multi-item orders:** **9,803** orders contain multiple line items (up to **21** items in one order).
- **Multi-category orders:** **786** orders span more than one product category.
- **Orders without item records:** **775** orders have zero rows in `order_items` ({'unavailable': 603, 'canceled': 164, 'created': 5, 'invoiced': 2, 'shipped': 1}). Retained via `LEFT JOIN`.

---

## 4. Product Category Translation Audit

- Total products: **32,951**
- Translated to official English name: **32,328**
- Untranslated Portuguese categories kept as fallback: **13** (`pc_gamer, portateis_cozinha_e_preparadores_de_alimentos`)
- Missing category (`NULL`) labeled `'uncategorized'`: **610**

---

## 5. Date Conversion, Sequence Validation & Negative Duration Audit

All 5 order timestamp columns converted cleanly to `datetime64` with **0** unparseable strings. No records were deleted; instead, invalid sequences were flagged and excluded only from clean duration averages:

| Date Sequence Check | Flagged Orders | Treatment |
|---|---:|---|
| `order_approved_at < order_purchase_timestamp` | 0 | Flagged (`flag_approved_before_purchase`) |
| `order_delivered_carrier_date < order_purchase_timestamp` | 166 | Flagged (`flag_carrier_before_purchase`); excluded from `order_to_ship_days_clean` |
| `order_delivered_carrier_date < order_approved_at` | 1,359 | Flagged (`flag_carrier_before_approved`) for audit transparency |
| `order_delivered_customer_date < order_delivered_carrier_date` | 23 | Flagged (`flag_customer_before_carrier`); excluded from `ship_to_delivery_days_clean` |
| `order_delivered_customer_date < order_approved_at` | 61 | Flagged (`flag_customer_before_approved`) for audit transparency |
| `order_delivered_customer_date < order_purchase_timestamp` | 0 | Flagged (`flag_customer_before_purchase`) |
| `delivered` orders missing carrier or customer date | 9 | Flagged (`flag_delivered_missing_dates`); excluded from affected duration averages |
| Non-delivered (`canceled`) orders with customer delivery date | 6 | Flagged (`flag_non_delivered_with_delivery_date`); excluded from delivery duration averages |
| **Total orders with any date/status sequence issue** | **1,397** | **Preserved in `orders_cleaned.csv`** |

### Clean Duration Sample Sizes & Averages (Unavailable & Invalid Excluded)

- **`order_to_ship_days_clean`** (`delivered` + `shipped`, non-negative): **n = 97,417** (delivered-only: **96,311**), mean = **3.2412 days**
- **`ship_to_delivery_days_clean`** (`delivered` only, non-negative): **n = 96,446**, mean = **9.3333 days**
- **`total_delivery_days_clean`** (`delivered` only, non-negative): **n = 96,470**, mean = **12.5582 days**

---

## 6. Cleaned Output Datasets & Grain Definitions

| File (`data/processed/`) | Rows | Columns | Distinct `order_id` | Grain & Correct Usage |
|---|---:|---:|---:|---|
| `orders_cleaned.csv` | 99,441 | 47 | 99,441 | 1 row = 1 unique order_id. Use for all order-level KPIs, fulfillment/cancellation rates, regional summaries, and duration averages. |
| `order_items_cleaned.csv` | 112,650 | 25 | 98,666 | 1 row = 1 line item (order_id + order_item_id). Use for item-level price/freight/product details; always aggregate with DISTINCT order_id for order metrics. |
| `order_category_analysis.csv` | 100,245 | 29 | 99,441 | 1 row = 1 unique (order_id, product_category_clean) pair (plus 'no_item_records' for orders without items). Safe for per-category order counts; use DISTINCT order_id when combining multiple categories. |

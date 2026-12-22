# Dataset Documentation — Brazilian E-Commerce Public Dataset by Olist

## 1. Overview, Source & License

- **Dataset:** Brazilian E-Commerce Public Dataset by Olist (Kaggle: [`olistbr/brazilian-ecommerce`](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce))
- **License:** Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (**CC BY-NC-SA 4.0**)
- **Source directory:** `data/raw/` (9 CSV files)
- **Immutability policy:** All files in `data/raw/` are **read-only source data** and must never be modified or overwritten. All cleaning, joining, and feature engineering occur downstream in `data/processed/`.
- **Audit script:** [`scripts/inspect_raw_data.py`](../scripts/inspect_raw_data.py)
- **Verification suite:** [`tests/test_phase1_raw_data.py`](../tests/test_phase1_raw_data.py)
- **Related guides:** [`data_preparation_guide.md`](data_preparation_guide.md) | [`sql_documentation.md`](sql_documentation.md) | [`dashboard_usage_guide.md`](dashboard_usage_guide.md)

---

## 2. File Inventory & Grain Summary

| # | File Name | Size (MB) | Rows | Columns | Exact Duplicate Rows | Table Grain (1 row represents) |
|---|---|---:|---:|---:|---:|---|
| 1 | `olist_orders_dataset.csv` | 16.837 | 99,441 | 8 | 0 | One order (`order_id` is unique across all 99,441 rows) |
| 2 | `olist_customers_dataset.csv` | 8.615 | 99,441 | 5 | 0 | One order-level customer record (`customer_id` is unique; 96,096 unique `customer_unique_id`) |
| 3 | `olist_order_items_dataset.csv` | 14.723 | 112,650 | 7 | 0 | One line item within an order (`order_id` + `order_item_id`; 98,666 distinct `order_id`s) |
| 4 | `olist_order_payments_dataset.csv` | 5.510 | 103,886 | 5 | 0 | One payment record for an order (`99,440` distinct `order_id`s) |
| 5 | `olist_order_reviews_dataset.csv` | 13.782 | 99,224 | 7 | 0 | One customer review (`98,673` distinct `order_id`s; `98,410` distinct `review_id`s) |
| 6 | `olist_products_dataset.csv` | 2.269 | 32,951 | 9 | 0 | One product (`product_id` is unique) |
| 7 | `olist_sellers_dataset.csv` | 0.167 | 3,095 | 4 | 0 | One seller (`seller_id` is unique) |
| 8 | `product_category_name_translation.csv` | 0.002 | 71 | 2 | 0 | Portuguese-to-English category mapping (`product_category_name` is unique) |
| 9 | `olist_geolocation_dataset.csv` | 58.435 | 1,000,163 | 5 | 261,831 | Zip code prefix coordinate samples (`19,015` unique `geolocation_zip_code_prefix` values) |

---

## 3. Detailed Schemas & Null Counts

### 3.1 `olist_orders_dataset.csv` (Core Order Fact Table)
- **Rows:** 99,441 | **Distinct `order_id`:** 99,441 | **Distinct `customer_id`:** 99,441
- **Columns:**
  - `order_id` (`str`): Primary key (0 nulls, 99,441 unique)
  - `customer_id` (`str`): Foreign key to `olist_customers_dataset.csv` (0 nulls, 99,441 unique)
  - `order_status` (`str`): Order fulfillment status (0 nulls, 8 unique values)
  - `order_purchase_timestamp` (`str`): Timestamp order was placed (0 nulls; `2016-09-04 21:15:19` to `2018-10-17 17:30:18`)
  - `order_approved_at` (`str`): Payment approval timestamp (`160` nulls / `0.16%`; `2016-09-15 12:16:38` to `2018-09-03 17:40:06`)
  - `order_delivered_carrier_date` (`str`): Handover to logistics carrier (`1,783` nulls / `1.79%`; `2016-10-08 10:34:01` to `2018-09-11 19:48:28`)
  - `order_delivered_customer_date` (`str`): Actual customer delivery (`2,965` nulls / `2.98%`; `2016-10-11 13:46:32` to `2018-10-17 13:22:46`)
  - `order_estimated_delivery_date` (`str`): Promised delivery date (`0` nulls; `2016-09-30 00:00:00` to `2018-11-12 00:00:00`)

#### Observed `order_status` Breakdown
| `order_status` | Order Count | Share of Total Orders |
|---|---:|---:|
| `delivered` | 96,478 | 97.02% |
| `shipped` | 1,107 | 1.11% |
| `canceled` | 625 | 0.63% |
| `unavailable` | 609 | 0.61% |
| `invoiced` | 314 | 0.32% |
| `processing` | 301 | 0.30% |
| `created` | 5 | 0.01% |
| `approved` | 2 | <0.01% |
| **Total** | **99,441** | **100.00%** |

---

### 3.2 `olist_customers_dataset.csv`
- **Rows:** 99,441 | **Columns:** 5 | **Nulls:** 0
- **Columns:**
  - `customer_id` (`str`, 99,441 unique — 1:1 with `orders`)
  - `customer_unique_id` (`str`, 96,096 unique — identifies repeat buyers)
  - `customer_zip_code_prefix` (`int64`, 14,994 unique)
  - `customer_city` (`str`, 4,119 unique)
  - `customer_state` (`str`, 27 unique Brazilian states)

### 3.3 `olist_order_items_dataset.csv`
- **Rows:** 112,650 | **Columns:** 7 | **Nulls:** 0
- **Columns:**
  - `order_id` (`str`, 98,666 unique)
  - `order_item_id` (`int64`, 21 unique — sequential item number inside an order)
  - `product_id` (`str`, 32,951 unique)
  - `seller_id` (`str`, 3,095 unique)
  - `shipping_limit_date` (`str`, 93,318 unique)
  - `price` (`float64`, 5,968 unique)
  - `freight_value` (`float64`, 6,999 unique)

### 3.4 `olist_products_dataset.csv`
- **Rows:** 32,951 | **Columns:** 9
- **Columns:**
  - `product_id` (`str`, 0 nulls, 32,951 unique)
  - `product_category_name` (`str`, `610` nulls / `1.85%`, 73 unique)
  - `product_name_lenght` (`float64`, `610` nulls / `1.85%`, 66 unique — *original raw spelling*)
  - `product_description_lenght` (`float64`, `610` nulls / `1.85%`, 2,960 unique — *original raw spelling*)
  - `product_photos_qty` (`float64`, `610` nulls / `1.85%`, 19 unique)
  - `product_weight_g` (`float64`, `2` nulls / `0.01%`, 2,204 unique)
  - `product_length_cm` (`float64`, `2` nulls / `0.01%`, 99 unique)
  - `product_height_cm` (`float64`, `2` nulls / `0.01%`, 102 unique)
  - `product_width_cm` (`float64`, `2` nulls / `0.01%`, 95 unique)

### 3.5 `product_category_name_translation.csv`
- **Rows:** 71 | **Columns:** 2 | **Nulls:** 0
- **Columns:**
  - `product_category_name` (`str`, 71 unique)
  - `product_category_name_english` (`str`, 71 unique)

### 3.6 `olist_order_payments_dataset.csv`
- **Rows:** 103,886 | **Columns:** 5 | **Nulls:** 0
- **Columns:**
  - `order_id` (`str`, 99,440 unique)
  - `payment_sequential` (`int64`, 29 unique)
  - `payment_type` (`str`, 5 unique)
  - `payment_installments` (`int64`, 24 unique)
  - `payment_value` (`float64`, 29,077 unique)

### 3.7 `olist_order_reviews_dataset.csv`
- **Rows:** 99,224 | **Columns:** 7
- **Columns:**
  - `review_id` (`str`, 0 nulls, 98,410 unique)
  - `order_id` (`str`, 0 nulls, 98,673 unique)
  - `review_score` (`int64`, 0 nulls, 5 unique)
  - `review_comment_title` (`str`, `87,656` nulls / `88.34%`, 4,527 unique)
  - `review_comment_message` (`str`, `58,247` nulls / `58.7%`, 36,159 unique)
  - `review_creation_date` (`str`, 0 nulls, 636 unique)
  - `review_answer_timestamp` (`str`, 0 nulls, 98,248 unique)

### 3.8 `olist_sellers_dataset.csv`
- **Rows:** 3,095 | **Columns:** 4 | **Nulls:** 0
- **Columns:** `seller_id` (`str`), `seller_zip_code_prefix` (`int64`), `seller_city` (`str`), `seller_state` (`str`, 23 unique states)

### 3.9 `olist_geolocation_dataset.csv`
- **Rows:** 1,000,163 | **Columns:** 5 | **Nulls:** 0 | **Exact Duplicate Rows:** 261,831
- **Columns:** `geolocation_zip_code_prefix` (`int64`), `geolocation_lat` (`float64`), `geolocation_lng` (`float64`), `geolocation_city` (`str`), `geolocation_state` (`str`, 27 unique states)

---

## 4. Key Relationships & Phase 2 Data Quality Risks Identified

1. **Multi-item fan-out risk (`orders` vs. `order_items`):**
   `olist_orders_dataset.csv` has 99,441 unique orders, while `olist_order_items_dataset.csv` has 112,650 rows covering 98,666 distinct orders. A direct join duplicates `order_id` for multi-item orders. Phase 2 must preserve an **order-level table** (one row per `order_id`) alongside an **order-item-level table**, and use distinct `order_id` counts for all order KPIs.
2. **Orders missing item records (`775` orders):**
   `99,441 - 98,666 = 775` orders have no matching rows in `olist_order_items_dataset.csv`. Phase 2 must use `LEFT JOIN` from `orders` when enriching orders so cancelled/unavailable orders without items are not silently dropped from order denominators.
3. **Unmapped and missing product categories:**
   `olist_products_dataset.csv` has `610` products with missing `product_category_name` and `73` unique non-null Portuguese categories, while `product_category_name_translation.csv` contains only `71` translations. Phase 2 will inspect the unmapped categories and assign explicit fallback labels rather than dropping rows.
4. **Incomplete vs. Cancelled status rule:**
   `canceled` (`625` orders) is distinct from non-delivered intermediate/unavailable statuses (`shipped`, `unavailable`, `invoiced`, `processing`, `created`, `approved` totaling `2,338` orders). Incomplete orders will never be reclassified as cancelled.
5. **Missing or inconsistent delivery timestamps:**
   While `99,441 - 96,478 = 2,963` orders are not `delivered`, `2,965` orders have null `order_delivered_customer_date`. Phase 2 will audit timestamp presence across statuses, exclude unavailable timestamps from duration averages (reporting exact sample sizes), and investigate negative or out-of-order timestamps.
6. **Geolocation duplicate rows:**
   `olist_geolocation_dataset.csv` contains `261,831` exact duplicate rows and multiple coordinates per zip code prefix; if joined to customers/sellers in later work, it must be deduplicated/aggregated to zip-prefix level first.

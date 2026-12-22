# Phase 1 Completion Report — Project Setup, Environment & Raw Dataset Audit

**Project:** Order Fulfillment & Cancellation Analytics  
**Workspace:** `Order_Fulfillment_Analytics/` (repository root)  
**Phase Status:** Complete (awaiting approval before Phase 2)

---

## 1. Phase 1 Objectives Completed

1. **Project Directory Structure Created:**
   - `data/raw/` — Stores the 9 original unmodified Olist CSV files (read-only).
   - `data/processed/` — Reserved for cleaned/joined outputs in Phase 2.
   - `notebooks/` — Reserved for exploratory Jupyter notebooks.
   - `scripts/` — Contains reproducible Python scripts (starting with `inspect_raw_data.py`).
   - `sql/` — Reserved for analytical SQL queries and denominator checks (Phase 3).
   - `database/` — Reserved for the SQLite database file (Phase 3).
   - `dashboard/` — Reserved for the Streamlit dashboard application (Phase 5).
   - `reports/` — Holds phase reports, generated visualizations, and final analysis reports.
   - `documentation/` — Holds `dataset_documentation.md` and future KPI/rule documentation.
   - `tests/` — Contains automated `pytest` checks (`test_phase1_raw_data.py`).

2. **Python & Virtual Environment Setup (`venv`):**
   - System Python verified: `Python 3.12.10`
   - Project virtual environment created at `venv/` (`python -m venv venv`)
   - Installed and verified core libraries inside `venv`:
     - `pandas` `3.1.2`
     - `numpy` `2.5.5`
     - `matplotlib` `3.11.2`
     - `seaborn` `0.13.2`
     - `streamlit` `1.69.0`
     - `sqlalchemy` `2.1.10`
     - `jupyter` `1.1.1`
     - `pytest` `9.2.0`
     - `openpyxl` `3.1.5` (Excel export support)

3. **Repository Configuration Files Created:**
   - `requirements.txt` — Lists all required dependencies with minimum versions.
   - `.gitignore` — Excludes `venv/`, `__pycache__/`, `.pytest_cache/`, `.ipynb_checkpoints/`, temporary files (`*.tmp`, `*.temp`, `*.log`, `*.bak`, `*.swp`, `~$*`), OS/IDE artifacts, raw CSVs, and generated database/processed files.
   - `pyproject.toml` — Configures `pytest` import path (`pythonpath = ["."]`) and test discovery (`testpaths = ["tests"]`).
   - `README.md` — Documents project objectives, folder structure, and exact Windows setup instructions.

4. **Raw Dataset Verification (Read-Only):**
   - Confirmed all **9 / 9** Olist CSV files are present inside `data/raw/` and completely unmodified.
   - Audited row counts, column counts, data types, null counts, exact duplicates, key uniqueness, order status distribution, and timestamp bounds via `scripts/inspect_raw_data.py`.

---

## 2. Raw CSV Files Inventory (`data/raw/`)

| # | File Name | Size (Bytes) | Size (MB) | Rows | Columns | Primary / Key Grain Observed |
|---|---|---:|---:|---:|---:|---|
| 1 | `olist_orders_dataset.csv` | 17,654,914 | 16.837 | 99,441 | 8 | 1 row per `order_id` (`99,441` unique) |
| 2 | `olist_customers_dataset.csv` | 9,033,957 | 8.615 | 99,441 | 5 | 1 row per `customer_id` (`96,096` unique `customer_unique_id`) |
| 3 | `olist_order_items_dataset.csv` | 15,438,671 | 14.723 | 112,650 | 7 | 1 row per order line item (`98,666` unique `order_id`) |
| 4 | `olist_order_payments_dataset.csv` | 5,777,138 | 5.510 | 103,886 | 5 | Payment records (`99,440` unique `order_id`) |
| 5 | `olist_order_reviews_dataset.csv` | 14,451,670 | 13.782 | 99,224 | 7 | Customer reviews (`98,673` unique `order_id`) |
| 6 | `olist_products_dataset.csv` | 2,379,446 | 2.269 | 32,951 | 9 | 1 row per `product_id` (`73` unique Portuguese categories) |
| 7 | `olist_sellers_dataset.csv` | 174,703 | 0.167 | 3,095 | 4 | 1 row per `seller_id` (`23` states) |
| 8 | `product_category_name_translation.csv` | 2,613 | 0.002 | 71 | 2 | Portuguese-to-English category translation (`71` unique) |
| 9 | `olist_geolocation_dataset.csv` | 61,273,883 | 58.435 | 1,000,163 | 5 | Zip prefix coordinate records (`261,831` exact duplicate rows) |

---

## 3. Initial Data Findings Documented for Phase 2

- **Order-level vs. item-level grain:** `olist_orders_dataset.csv` has `99,441` distinct orders, while `olist_order_items_dataset.csv` has `112,650` rows covering `98,666` distinct `order_id`s. Phase 2 must aggregate/deduplicate carefully so multi-item orders are never double-counted, and must use `LEFT JOIN` from `orders` so the `775` orders without line items remain in order-level KPI denominators.
- **Order status separation:** Observed statuses are `delivered` (`96,478`), `shipped` (`1,107`), `canceled` (`625`), `unavailable` (`609`), `invoiced` (`314`), `processing` (`301`), `created` (`5`), and `approved` (`2`). Non-delivered intermediate/unavailable orders (`2,338`) will stay clearly separated from `canceled` (`625`).
- **Missing timestamps & category gaps:** `order_delivered_customer_date` has `2,965` missing values, `order_delivered_carrier_date` has `1,783` missing values, and `order_approved_at` has `160` missing values. `olist_products_dataset.csv` has `610` products with missing category names and `73` Portuguese categories versus `71` rows in `product_category_name_translation.csv`.

---

## 4. Verification Summary

- `scripts/inspect_raw_data.py` executed against `data/raw/` with exit code `0` (`Expected found: 9 / 9`).
- Automated test suite (`tests/test_phase1_raw_data.py`) passed via `.\venv\Scripts\pytest.exe -v`.
- No data cleaning, SQL loading, or dashboard code was written in Phase 1.

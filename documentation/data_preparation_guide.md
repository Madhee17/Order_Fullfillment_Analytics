# Data Preparation Instructions

This guide explains how raw Olist CSV files are audited, cleaned, joined across well-defined grains, and exported without modifying the original raw dataset.

---

## 1. Guiding Principles

1. **Raw Data Immutability:** Files in `data/raw/` are strictly read-only. Never edit or overwrite them.
2. **Grain Integrity:** Prevent order-count inflation from one-to-many joins (`orders` 1:many `order_items`) by keeping separate order-level, item-level, and order-category tables.
3. **No Silent Record Deletion:** Preserve all `99,441` orders; flag invalid/negative timestamps and missing fields transparently instead of dropping rows.
4. **Incomplete vs. Cancelled Rule:** Only `order_status = 'canceled'` (`625` orders) counts as cancelled. Intermediate or unavailable statuses (`shipped`, `unavailable`, `invoiced`, `processing`, `created`, `approved` = `2,338` orders) remain classified as `incomplete`.

---

## 2. Step-by-Step Pipeline Execution

Activate your virtual environment first:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 1 — Read-Only Raw Dataset Audit

```powershell
python scripts\inspect_raw_data.py
```

- Verifies all 9 expected Olist CSV files exist in `data/raw/`.
- Reports file sizes, shapes, data types, missing value counts, exact duplicate rows, key uniqueness, order status totals, and timestamp bounds.
- Exit code `0` confirms all 9 files are present and readable; exit code `1` indicates missing raw files.

### Step 2 — Data Cleaning, Joining & Quality Report

```powershell
python scripts\data_cleaning.py
```

What `scripts/data_cleaning.py` performs:
1. **Loads 5 core tables:** `olist_orders_dataset.csv`, `olist_customers_dataset.csv`, `olist_order_items_dataset.csv`, `olist_products_dataset.csv`, and `product_category_name_translation.csv`.
2. **Parses & validates timestamps:** Converts all 5 order date columns to `datetime64` (`0` unparseable strings) and checks sequence pairs (`approved < purchase`, `carrier < purchase`, `carrier < approved`, `customer < carrier`, `customer < approved`, `customer < purchase`, delivered orders missing timestamps, and non-delivered orders with delivery timestamps).
3. **Computes raw & clean durations:** Stores raw day differences in `*_raw` columns and populates `*_clean` duration columns only for eligible non-negative, non-missing observations (`order_to_ship_days_clean`: `n=97,417`; `ship_to_delivery_days_clean`: `n=96,446`; `total_delivery_days_clean`: `n=96,470`).
4. **Maps geography & categories:** Maps all 27 Brazilian UF state codes to 5 IBGE macro-regions (`Southeast`, `South`, `Northeast`, `Center-West`, `North`). Left-joins English category translations (`32,328` translated), keeps `2` untranslated Portuguese categories (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos` across `13` products) explicitly flagged, and labels `610` null-category products as `'uncategorized'`.
5. **Joins without duplicating orders:**
   - Joins `customers` 1:1 onto `orders` (`validate="one_to_one"`).
   - Aggregates `order_items` to `order_id` grain *before* `LEFT JOIN` onto `orders`, preserving the `775` orders that have zero item rows.

### Step 3 — Business KPI Calculations

```powershell
python scripts\kpi_calculations.py
```

- Computes all 12 order-level and weekly KPIs for both the Full Dataset Cohort (`99,441` orders) and Mature Reporting Cohort (`2017-01-01` to `2018-08-31`, `99,092` orders).
- Exports `data/processed/weekly_kpis.csv` (`101` calendar weeks).

---

## 3. Generated Outputs (`data/processed/` & `reports/`)

| Output Path | Rows | Columns | Distinct `order_id` | Grain |
|---|---:|---:|---:|---|
| `data/processed/orders_cleaned.csv` | 99,441 | 47 | 99,441 | 1 row = 1 unique order (`order_id`) |
| `data/processed/order_items_cleaned.csv` | 112,650 | 25 | 98,666 | 1 row = 1 line item (`order_id` + `order_item_id`) |
| `data/processed/order_category_analysis.csv` | 100,245 | 29 | 99,441 | 1 row = 1 unique `(order_id, product_category_clean)` pair (plus `'no_item_records'` for 775 itemless orders) |
| `data/processed/weekly_kpis.csv` | 101 | 10 | — | 1 row = 1 Monday-start purchase week |
| `reports/phase2_data_quality_report.md` | — | — | — | Full data quality audit report |

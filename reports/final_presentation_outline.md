# Final Internship Project Presentation Outline

**Project:** Order Fulfillment & Cancellation Analytics  
**Dataset:** Brazilian E-Commerce Public Dataset by Olist (`99,441` distinct orders, September 2016 – October 2018)  
**Target Duration:** 10–12 minutes (paired with 5–7 minute live dashboard walkthrough)

---

## Slide 1 — Introduction
- **Title:** Order Fulfillment & Cancellation Analytics — End-to-End E-Commerce Operations & Data Quality Project.
- **Role & Goal:** Built as an industry-grade data analytics pipeline using Python, Pandas, SQLite, Matplotlib, Streamlit, and Pytest.
- **Core Deliverable:** Reproducible cleaning pipeline, normalized SQLite warehouse, verified KPI dictionary, exploratory report, 9 analytical charts, interactive dashboard, and a 47-test automated validation suite.

## Slide 2 — Business Problem
- E-commerce fulfillment reliability depends on tracking placed orders through payment approval, carrier handover, and final customer delivery.
- Common analytics pitfalls distort marketplace reporting:
  1. **One-to-many join inflation:** Joining `orders` (`99,441`) directly to `order_items` (`112,650`) inflates rows to `113,425`, double-counting multi-item orders.
  2. **Status misclassification:** Treating `shipped` (`1,107`) or `unavailable` (`609`) orders as `canceled` artificially inflates cancellation rates.
  3. **Timestamp defects:** Treating missing delivery dates as `0` or averaging negative durations skews operational transit metrics.

## Slide 3 — Project Objectives
- Establish strict **order-level grain (`COUNT(DISTINCT order_id)`)** across Python and SQLite.
- Separate **Order-to-Ship**, **Ship-to-Delivery**, and **Total Delivery** durations while excluding missing/negative records and reporting exact sample sizes (`n`).
- Quantify regional, state, product-category, and weekly fulfillment patterns without inventing unrecorded cancellation causes.
- Deliver an interactive **Streamlit dashboard** with multi-filtering, grain transparency, and CSV export, validated by automated `pytest` checks.

## Slide 4 — Dataset Description
- **Source:** Brazilian E-Commerce Public Dataset by Olist (`data/raw/`, 9 read-only CSV files, CC BY-NC-SA 4.0).
- **Core Tables Used:**
  - `olist_orders_dataset.csv`: `99,441` rows (`1` row = `1` unique `order_id`), `8` raw statuses, timestamps from `2016-09-04` to `2018-10-17`.
  - `olist_customers_dataset.csv`: `99,441` rows (`1:1` with `customer_id`; `96,096` unique buyers across `27` states / `5` regions).
  - `olist_order_items_dataset.csv`: `112,650` line items across `98,666` unique `order_id`s (`9,803` multi-item orders up to `21` items; `775` orders have `0` items).
  - `olist_products_dataset.csv`: `32,951` products (`73` Portuguese categories, `610` missing category).
  - `product_category_name_translation.csv`: `71` English translations (`2` Portuguese categories unmapped).

## Slide 5 — Data Cleaning Methodology
- **Raw Data Immutability:** `data/raw/` never modified; all cleaning runs reproducibly via `scripts/data_cleaning.py`.
- **Three Clean Output Grains (`data/processed/`):**
  1. `orders_cleaned.csv` (`99,441` rows × `47` cols) — `1` row = `1` `order_id` (items pre-aggregated before `LEFT JOIN`).
  2. `order_items_cleaned.csv` (`112,650` rows × `25` cols) — `1` row = `1` `(order_id, order_item_id)`.
  3. `order_category_analysis.csv` (`100,245` rows × `29` cols) — `1` row = `1` `(order_id, product_category_clean)` pair (including `'no_item_records'` for the `775` itemless orders).
- **Quality Flags Without Deletion:** Flagged `1,397` orders with timestamp/status anomalies (`166` `carrier < purchase`, `1,359` `carrier < approved`, `23` `customer < carrier`, `9` delivered missing dates, `6` canceled with delivery dates) while keeping all `99,441` records intact.
- **Category & Geography Standardization:** Mapped all `27` Brazilian UF states to `5` IBGE macro-regions; translated `32,328` products to English, preserved `13` untranslated products (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`), and labeled `610` nulls `'uncategorized'`.

## Slide 6 — Python and Pandas Analysis
- Implemented modular, tested pipeline scripts (`inspect_raw_data.py`, `data_cleaning.py`, `kpi_calculations.py`, `exploratory_analysis.py`, `visualizations.py`).
- Enforced runtime grain validation (`validate_order_grain()` raises `ValueError` on duplicate `order_id`s) and `validate="one_to_one"` merges.
- Built 9 reusable Matplotlib figure generators saved at `300 dpi` in `reports/figures/` and reused directly inside the Streamlit app.

## Slide 7 — SQL Analysis
- Normalized SQLite database `database/orders.db` (`101.664 MB`) built from `sql/create_tables.sql` (`customers`, `products`, `orders`, `order_items`) with `PRIMARY KEY`, `FOREIGN KEY`, `CHECK` constraints, and 9 indexes (`0` FK violations).
- All 7 analytical queries stored cleanly in `sql/analysis_queries.sql` using `COUNT(DISTINCT o.order_id)`, SQLite `date(..., 'weekday 0', '-6 days')` weekly grouping, and `julianday()` duration calculations.
- **Join inflation proof (`join_duplication_verification`):** Naive `orders LEFT JOIN order_items` produces `113,425` rows (`13,984` extra rows), while `COUNT(DISTINCT o.order_id)` returns the exact `99,441` orders.

## Slide 8 — KPI Calculations
- Defined reference snapshot date (`2018-10-17 17:30:18`) and reported both cohorts:
  - **Full Dataset (`99,441` orders):** `96,478` delivered (`97.0203%`), `625` cancelled (`0.6285%`), `1,107` shipped not delivered (`1.1132%`), `1,231` pending/other incomplete (`1.2379%`; total incomplete `2,338` / `2.3511%`).
  - **Mature Reporting Cohort (`2017-01-01`–`2018-08-31`, `99,092` orders):** `96,211` delivered (`97.0926%`), `580` cancelled (`0.5853%`), `2,301` incomplete (`2.3221%`).
- **Duration KPIs (Full Cohort, missing/negative/ineligible excluded):**
  - Order-to-Ship: **`3.2412` days** mean (`2.2087d` median, `n = 97,417`).
  - Ship-to-Delivery: **`9.3333` days** mean (`7.1003d` median, `n = 96,446`).
  - Total Delivery: **`12.5582` days** mean (`10.2175d` median, `n = 96,470`).

## Slide 9 — Regional and Category Analysis
- **Regional Demand & Transit (`reports/figures/01_orders_by_region.png`, `02_cancellation_rate_by_region.png`):**
  - `Southeast` holds **`68.65%`** (`68,266`) of orders and the highest cancellation rate (**`0.7119%`**, `486 / 68,266`), driven by `SP` (`0.7833%`, `327 / 41,746` = `52.32%` of all cancellations).
  - `Order-to-Ship` is nearly flat (`3.19`–`3.38` days), whereas `Ship-to-Delivery` jumps **`2.55x`** from `Southeast` (`7.5464d`, `n=66,172`) to `North` (`19.2452d`, `n=1,796`) and `Northeast` (`16.6432d`, `n=9,044`).
- **Product Categories (`reports/figures/03_cancellation_rate_by_category.png`):**
  - `164` cancelled orders (**`26.24%`** of cancellations) lack item records (`21.16%` of `775` itemless orders).
  - Among `27` categories with `>= 500` orders: `books_general_interest` (`1.37%`, `7/512`), `musical_instruments` (`1.27%`, `8/628`), and `small_appliances` (`1.27%`, `8/630`) lead on rate; `sports_leisure` leads on cancelled count (`47 / 7,720`, `0.61%`).
- **Weekly Trends (`reports/figures/04_weekly_order_trends.png`, `05_weekly_cancellation_trends.png`):**
  - Across `86` mature full weeks, weekly orders grew `+82.65%` (`867.33/wk` in `2017` → `1,584.15/wk` in `2018`), peaking at `3,008` orders (`2017-11-20` week).

## Slide 10 — Fulfillment Funnel
- Visual reference: [`reports/figures/09_fulfillment_funnel.png`](figures/09_fulfillment_funnel.png) and [`06_order_status_distribution.png`](figures/06_order_status_distribution.png).
- Monotonic 4-stage progression across `99,441` placed orders:
  1. **Orders Placed:** `99,441` (`100.00%`)
  2. **Not Cancelled:** `98,816` (`99.37%`, `-625` cancelled)
  3. **Shipped or Delivered:** `97,585` (`98.13%`, `-1,231` pending/unavailable: `unavailable=609`, `invoiced=314`, `processing=301`, `created=5`, `approved=2`)
  4. **Delivered to Customer:** `96,478` (`97.02%`, `-1,107` still in transit)

## Slide 11 — Interactive Dashboard Demonstration
- Live Streamlit app (`dashboard/app.py`) reading directly from `database/orders.db` and `data/processed/order_category_analysis.csv`.
- Clean white/navy/orange UI featuring sidebar section navigation (`Sections 1–6`), Cohort Preset toggle, Date Range / Region / Status / Category multi-filters, `Reset Filters`, Grain Scope banner, Filtered Order Details Table, and CSV downloads.

## Slide 12 — KPI Validation
- Cross-engine reconciliation (`scripts/sql_analysis.py` & `reports/phase4_sql_vs_python_comparison.md`): **`abs_diff = 0.0`** across all 32 scalar cohort metrics and all 101 weeks.
- End-to-end QA suite (`tests/test_phase9_validation.py` & `reports/validation_report.md`): **`47 / 47` automated `pytest` tests passed** across Phases 1–9, covering hand-verified mini-datasets, duplicate-order guards, dashboard filter combinations, CSV exports, and missing-file UI error recovery.

## Slide 13 — Business Recommendations (Strictly Evidence-Based)
1. **Target Last-Mile Carrier Transit in `North` & `Northeast`:** Pre-carrier dispatch takes `3.19–3.38` days nationwide, whereas last-mile transit takes `19.25` days in `North` and `16.64` days in `Northeast` vs `7.55` days in `Southeast`. Carrier SLA and regional hub improvements offer the largest delivery-time reduction.
2. **Focus Cancellation Audits in High-Volume `Southeast` Markets:** `SP` (`327`) and `RJ` (`86`) generate `66.08%` (`413 / 625`) of all cancellations; targeted checkout/inventory monitoring in `SP` (`0.78%` cancel rate) offers the highest absolute recovery.
3. **Track Incomplete Orders (`2,338`) Separately from Cancellations (`625`):** `1,107` `shipped` orders without delivery confirmation and `609` `unavailable` orders represent `3.74x` more unfulfilled volume than explicit cancellations and require separate operational follow-up.
4. **Upgrade Upstream Data Instrumentation:**
   - Capture explicit cancellation reason codes at cancellation time.
   - Require item linkage before marking orders `unavailable`/`canceled` (recovering visibility into the `164` itemless cancelled orders / `26.24%` of cancellations).
   - Enforce timestamp sequence checks at ingestion to eliminate the `166` `carrier < purchase`, `1,359` `carrier < approved`, and `23` `customer < carrier` anomalies.

## Slide 14 — Project Limitations
- **Post-August 2018 Extraction Cutoff:** `20` orders after `2018-08-31` (`19` cancelled, `1` shipped, `0` delivered) distort late weekly cancellation rates to `85.7%–100.0%`.
- **Missing Item Linkage:** `775` orders (`164` cancelled, `603` unavailable) lack rows in `order_items`, limiting category attribution to `461` (`73.76%`) of `625` cancellations.
- **No Cancellation Reason Codes:** Olist contains statuses and timestamps only; causal reasons (buyer remorse, fraud, stockouts) cannot be determined from the dataset.
- **Small-Sample Volatility & Untranslated Labels:** Low-volume states (`RR` `n=46`) and small categories (`pc_gamer` `n=8`) require minimum-order thresholds; `610` products lack categories and `2` categories lack official English translations.

## Slide 15 — Conclusion
- Built a complete, reproducible, industry-standard analytics system from raw CSVs to an interactive Streamlit dashboard backed by `47` passing tests and `0.0` SQL-vs-Python discrepancy.
- Demonstrates how rigorous data governance (grain discipline, negative-duration auditing, status separation, and cutoff awareness) prevents misleading business KPIs and yields trustworthy operational insights.

# Demo Video Script, Dashboard Walkthrough & Technical Interview Guide

This guide equips you to record a crisp **5–7 minute project demo**, run a live step-by-step **Streamlit dashboard demonstration**, explain the **architecture, KPIs, and SQL queries** clearly, and answer **technical data-analyst interview questions** using verified project numbers.

---

## Part 1 — 5–7 Minute Demo Video Script (Target: ~6 Minutes)

### `[0:00 – 0:45]` Hook, Business Problem & Architecture
- **On Screen:** Repository structure in IDE + `README.md` architecture diagram.
- **Script:**
  > "Hi, I'm Madheeha, and this is my end-to-end **Order Fulfillment & Cancellation Analytics** project built on the **Brazilian E-Commerce Public Dataset by Olist**—covering `99,441` distinct orders across `27` Brazilian states.  
  > In e-commerce analytics, three silent data bugs frequently corrupt executive metrics: joining `orders` to `order_items` duplicates multi-item orders (`113,425` rows instead of `99,441`), grouping `shipped` or `unavailable` orders into `canceled` inflates cancellation rates, and averaging missing or negative timestamps breaks delivery KPIs.  
  > To solve this cleanly, I built a reproducible pipeline across raw auditing, Pandas multi-grain cleaning, a normalized SQLite database, SQL-vs-Python reconciliation, Matplotlib visuals, a 47-test `pytest` suite, and an interactive Streamlit dashboard."

### `[0:45 – 1:45]` Raw Data Audit, Cleaning & Quality Findings (Terminal + Reports)
- **On Screen:** Run `python scripts\data_cleaning.py` or show `reports/phase2_data_quality_report.md`.
- **Script:**
  > "Keeping `data/raw/` strictly read-only, `scripts/data_cleaning.py` validates all five core tables and separates outputs into three explicit grains: `orders_cleaned.csv` at `99,441` unique orders, `order_items_cleaned.csv` at `112,650` line items, and `order_category_analysis.csv` at `100,245` unique `(order_id, category)` pairs.  
  > During timestamp validation, we caught real anomalies without deleting records: `166` orders had carrier handover before purchase, `23` had delivery before carrier handover, and `6` cancelled orders even carried delivery timestamps. We preserved all `99,441` orders with audit flags and excluded only invalid or missing timestamps from clean duration averages—always reporting the exact sample size `n`."

### `[1:45 – 2:40]` SQLite Database & SQL-vs-Python Reconciliation
- **On Screen:** Show `sql/create_tables.sql`, `sql/analysis_queries.sql`, and `reports/phase4_sql_vs_python_comparison.md`.
- **Script:**
  > "Next, I loaded normalized `customers`, `products`, `orders`, and `order_items` tables into `database/orders.db` with active primary and foreign keys (`0` violations).  
  > In `sql/analysis_queries.sql`, I explicitly proved the one-to-many join trap: a naive `COUNT(*)` returns `113,425` rows, while `COUNT(DISTINCT o.order_id)` returns the exact `99,441` orders. Comparing every SQL metric—including SQLite `julianday()` duration averages and weekly trends—against our Python KPIs yielded **`0.0` difference** across all 32 cohort metrics and 101 weeks."

### `[2:40 – 5:15]` Live Streamlit Dashboard Demonstration
- **On Screen:** Live browser at `http://localhost:8501` (`streamlit run dashboard\app.py`).
- **Script:**
  > "Here is the live Streamlit dashboard reading directly from `database/orders.db` and `order_category_analysis.csv`.  
  > At the top, the 7 KPI cards show `99,441` total distinct orders, `96,478` delivered (`97.02%` fulfillment), `0.63%` cancellation rate (`625` orders), and `2,338` incomplete orders (`1,107` shipped + `1,231` pending/unavailable). Avg Order-to-Ship is `3.24` days (`n = 97,417`), and Avg Ship-to-Delivery is `9.33` days (`n = 96,446`).  
  > Let's toggle **Mature Cohort (`2017-01-01` to `2018-08-31`)** in the sidebar: total orders update dynamically to `99,092` and cancellation rate drops from `0.63%` to `0.59%`, because we exclude the post-August 2018 extraction tail where `19` of `20` orders were cancelled with zero deliveries.  
  > Next, let's switch back to Full Dataset and filter **Product Category** to both `bed_bath_table` (`9,417` orders) and `furniture_decor` (`6,449` orders). Notice the grain banner shows **`15,796` distinct orders** across **`15,866` `(order_id, category)` pairs**—automatically preventing the `70`-order double-count!  
  > In **Section 2 (Regional Analysis)**, using the `500`-order slider avoids tiny-state distortion like `RR` (`1 / 46 = 2.17%`), revealing `SP` (`0.78%`, `327` cancellations) leads high-volume cancellations, while **North** takes `19.25` days in carrier transit vs `7.55` days in **Southeast**—even though seller dispatch is nearly identical (`3.38d` vs `3.22d`).  
  > Finally, in **Section 6**, every filtered row displays its `matched_categories` at strict `1`-row-per-order grain and downloads cleanly as a CSV."

### `[5:15 – 6:00]` Automated Validation, Findings & Wrap-Up
- **On Screen:** Run `.\venv\Scripts\pytest.exe -v` summary (`47 passed`) or show `reports/validation_report.md`.
- **Script:**
  > "All 13 end-to-end validation checks and all `47` `pytest` tests across Phases 1 through 9 pass with zero skipped assertions.  
  > In summary, the project shows that last-mile regional transit (`North` and `Northeast`), `Southeast` order volume/cancellations, `2,338` incomplete orders, and upstream missing item-linkage (`164` itemless cancellations) are the highest-leverage operational and data improvements. Thank you!"

---

## Part 2 — Step-by-Step Dashboard Demonstration Sequence

Follow these exact clicks during a live screen share:

| Step | Action in Dashboard UI | Exact Expected Screen Output | Talking Point |
|---:|---|---|---|
| 1 | Open `http://localhost:8501` (default `All Sections` & `Full Dataset`) | `Total Orders = 99,441`, `Delivered = 96,478 (97.02%)`, `Cancellation Rate = 0.63%`, `Incomplete = 2,338`, `OTS = 3.24 days`, `STD = 9.33 days`, `Total = 12.56 days` | Point out zero hardcoded metrics; incomplete orders stay separate from cancellations. |
| 2 | Select `Mature Cohort (2017-01-01 to 2018-08-31)` in sidebar | `Total Orders = 99,092`, `Delivered = 96,211`, `Cancellation Rate = 0.59%`, `Date Range` syncs to `2017-01-01`–`2018-08-31` | Explain how dataset extraction cutoff bias in Sep–Oct 2018 (`20` orders, `0` delivered) is isolated cleanly. |
| 3 | Click **Reset Filters** button | Returns to `99,441` orders and clears all selections | Demonstrates one-click reset of all sidebar & chart state. |
| 4 | Select `bed_bath_table` AND `furniture_decor` in `Product Category` | KPI `Total Orders = 15,796`, Grain Banner shows `15,796 distinct orders` vs `15,866 (order_id, category) pairs` | Proves `70` overlapping multi-category orders are NOT double-counted in order KPIs. |
| 5 | Click **Reset Filters**, then select `Southeast` + `sports_leisure` | `Total Orders = 5,245`, `Delivered = 5,121`, `Cancellation Rate = 0.69%` (`36` cancelled), `Avg Total Delivery = 10.59 days` | Shows simultaneous multi-filter updates across KPI cards, charts, and order table. |
| 6 | Click **Reset Filters**, jump to `2. Regional Analysis`, slide `Minimum Distinct Orders` from `500` → `0` → `500` | `RR` (`2.17%`, `1/46`) appears at `0` threshold; `SP` (`0.78%`, `327/41,746`) leads at `500` threshold | Demonstrates handling small-denominator distortion interactively. |
| 7 | Jump to `6. Filtered Orders & CSV Export`, inspect table & click **Download Filtered Orders CSV** | Table shows `1 row = 1 order_id` with `matched_categories`; downloads `olist_filtered_orders.csv` matching filtered row count | Confirms clean filtered CSV export capability. |

---

## Part 3 — Explanation of Project Architecture

The repository follows a modular 5-layer analytics architecture:
1. **Raw Layer (`data/raw/`):** Immutable storage for the 9 Olist CSV files, verified read-only by `scripts/inspect_raw_data.py`.
2. **Transformation & KPI Layer (`scripts/data_cleaning.py`, `scripts/kpi_calculations.py`):** Produces 3 explicitly grained CSV tables in `data/processed/`, calculates 12 order & weekly KPIs, and enforces `validate_order_grain()`.
3. **Warehouse & SQL Layer (`sql/create_tables.sql`, `sql/analysis_queries.sql`, `scripts/sql_analysis.py`):** Loads normalized tables into `database/orders.db` with FK enforcement and verifies `0.0` numeric difference against Python.
4. **Analytics & Presentation Layer (`scripts/exploratory_analysis.py`, `scripts/visualizations.py`, `dashboard/app.py`):** Generates statistical breakdowns, 9 `300 dpi` PNGs (`reports/figures/`), markdown reports (`reports/`), and the interactive Streamlit dashboard.
5. **Quality Assurance Layer (`tests/test_phase1..9_*.py`):** 47 automated `pytest` tests verifying schemas, KPI math on hand-calculated mini datasets, SQL parity, Matplotlib NaN handling, Streamlit `AppTest` UI state, and missing-file error recovery.

---

## Part 4 — Explanation of Every Important KPI

1. **Total Distinct Orders (`99,441` full / `99,092` mature):** `COUNT(DISTINCT order_id)`. Measures total demand without item-level row multiplication.
2. **Cancelled Distinct Orders (`625` / `580`) & Cancellation Rate (`0.6285%` / `0.5853%`):** Numerator counts only `order_status = 'canceled'`; denominator includes **all** distinct orders in the cohort (`delivered + canceled + incomplete`).
3. **Delivered Distinct Orders (`96,478` / `96,211`) & Fulfillment Rate (`97.0203%` / `97.0926%`):** Share of all placed orders successfully delivered to customers.
4. **Shipped Not Delivered (`1,107` / `1.1132%`) & Pending/Other Incomplete (`1,231` / `1.2379%`; Total Incomplete `2,338` / `2.3511%`):** Tracks orders left in `shipped`, `unavailable` (`609`), `invoiced` (`314`), `processing` (`301`), `created` (`5`), and `approved` (`2`) as of `2018-10-17`—never misclassified as cancelled.
5. **Average Order-to-Ship Duration (`3.2412` days, `n = 97,417`):** Mean non-negative days from `order_purchase_timestamp` to `order_delivered_carrier_date` across `delivered + shipped` orders (excludes `1,783` missing carrier timestamps, `75` cancelled orders with carrier dates, and `166` negative durations).
6. **Average Ship-to-Delivery Duration (`9.3333` days, `n = 96,446`):** Mean non-negative days from `order_delivered_carrier_date` to `order_delivered_customer_date` across `delivered` orders (excludes `9` missing timestamps and `23` negative durations).
7. **Average Total Delivery Duration (`12.5582` days, `n = 96,470`):** Mean non-negative days from purchase to customer delivery (`delivered` orders; excludes `8` missing delivery timestamps, `0` negative).
8. **Weekly Order Count & Cancellation Rate (`101` weeks; `86` mature full weeks):** Groups orders into Monday-start weeks; mature weeks average `1,150.72` orders/week and `0.6226%` unweighted (`0.5719%` weighted) cancellation rate.

---

## Part 5 — Explanation of SQL Queries (`sql/analysis_queries.sql`)

- **`total_orders_and_kpis_by_cohort`:** Uses a `WITH cohort_rows AS (...)` CTE (`UNION ALL` of Full and Mature cohorts) + `COUNT(DISTINCT CASE WHEN ... THEN order_id END)` conditional aggregation to compute all status KPIs and denominators in one pass.
- **`fulfillment_status_distribution`:** Groups by `(order_status, status_group)` and divides by scalar subquery `(SELECT COUNT(DISTINCT order_id) FROM orders)`.
- **`orders_by_region`:** Performs a 1:1 `INNER JOIN orders o ON o.customer_id = c.customer_id` grouped by `c.customer_region`.
- **`orders_by_product_category`:** Performs `LEFT JOIN order_items` and `LEFT JOIN products`, using `COALESCE(p.product_category_clean, 'no_item_records')` so the `775` itemless orders are preserved, and `COUNT(DISTINCT o.order_id)` so multi-item orders in the same category count once.
- **`join_duplication_verification`:** Contrasts `COUNT(*)` (`113,425`) against `COUNT(DISTINCT o.order_id)` (`99,441`) over `orders LEFT JOIN order_items` to quantify `13,984` inflated rows prevented.
- **`weekly_order_trends`:** Derives Monday-start dates directly in SQLite via `date(o.order_purchase_timestamp, 'weekday 0', '-6 days')` (`0` mismatches against Pandas across `99,441` rows).
- **`duration_kpis_summary`:** Uses SQLite `julianday(end) - julianday(start)` inside explicit `IS NOT NULL` and `>=` filters so missing and negative intervals are excluded identically to Pandas.

---

## Part 6 — Technical Interview Questions & Answers

**Q1. Why couldn't you simply join `orders` and `order_items` and run `df.groupby(...)` on the merged table?**  
Because `olist_orders_dataset.csv` has 1 row per `order_id` (`99,441` rows) whereas `olist_order_items_dataset.csv` has 1 row per line item (`112,650` rows across `98,666` orders). A direct join creates `113,425` rows (`13,984` duplicate order rows) and drops `775` itemless orders if done as an inner join. I kept separate tables at explicit grains, pre-aggregated items before `LEFT JOIN` onto `orders`, and used `COUNT(DISTINCT order_id)` everywhere.

**Q2. How did you handle an order containing two different product categories (e.g., `bed_bath_table` + `furniture_decor`)?**  
There are `786` multi-category orders. In `order_category_analysis.csv` (`100,245` rows), an order appears once per unique category it contains—so per-category counts are accurate—while in the dashboard (`apply_dashboard_filters`) and SQL (`COUNT(DISTINCT order_id)`), selecting both categories filters `orders` via `.isin(unique_order_ids)`, counting the `70` overlapping orders **once** (`15,796` distinct orders vs `15,866` category rows).

**Q3. What negative or out-of-order durations did you find, and why didn't you delete those rows?**  
We found `166` orders where `carrier_date < purchase_timestamp` (median `-0.60h`, min `-171.21d`), `1,359` where `carrier_date < approved_at`, `23` where `customer_date < carrier_date` (min `-16.10d`), `9` delivered orders missing carrier/customer timestamps, and `6` `canceled` orders with customer delivery timestamps. Silently deleting them would distort total order counts and cancellation denominators, so we preserved all `99,441` records with boolean flags and excluded only invalid/missing timestamps from clean duration averages.

**Q4. Why did you report a `Mature Reporting Cohort (2017-01-01 to 2018-08-31)` alongside the Full Dataset?**  
Inspection showed normal purchase ingestion ended around August 29, 2018 (`last delivered purchase = 2018-08-29 15:00:37`), while `20` trailing orders (`19` cancelled, `1` shipped, **`0` delivered**) trickled in through `2018-10-17`. Those `20` records make Sep–Oct 2018 look like `85.7%–100.0%` cancellation weeks due to right-censoring bias. Reporting both cohorts keeps full transparency while giving an unbiased trend baseline (`0.5853%` vs `0.6285%`).

**Q5. Why did `order_to_ship` (`3.2412d`) + `ship_to_delivery` (`9.3333d`) = `12.5745d` instead of exact `12.5582d` for Total Delivery?**  
Each duration stage uses its own valid non-missing, non-negative cohort: `order_to_ship` (`n = 97,417`) includes `1,106` `shipped` orders and excludes `166` negative carrier timestamps, whereas `ship_to_delivery` (`n = 96,446`) excludes `23` negative carrier-to-customer rows and `9` missing-date delivered orders, and `total_delivery` (`n = 96,470`) requires only purchase and delivery dates. Reporting exact `n` for each stage makes that difference transparent.

**Q6. Why are `unavailable` orders (`609`) not included in the cancellation numerator?**  
Because business rules distinguish explicit cancellations (`order_status = 'canceled'`, `625`) from incomplete/pending/unavailable orders (`2,338`). Both sit in the total-order denominator, keeping cancellation rate (`0.6285%`) distinct from total incomplete rate (`2.3511%`).

**Q7. Why did `SP` lead high-volume cancellations while `RR` had the highest raw cancellation rate?**  
`RR` (`Roraima`) had `1` cancellation out of `46` orders (`2.17%`)—a tiny-denominator artifact—whereas `SP` (`São Paulo`) had `327` cancellations out of `41,746` orders (`0.7833%`), generating over half (`52.32%`) of all cancellations in Brazil. That's why our EDA report and dashboard include a minimum-order threshold slider (`>= 500` orders).

**Q8. What was your biggest regional logistics finding?**  
Warehouse/seller dispatch (`Order-to-Ship`) is almost uniform across Brazil (`3.19` to `3.38` days), whereas carrier transit (`Ship-to-Delivery`) takes **`19.25` days** in `North` (`median = 16.37d`) and **`16.64` days** in `Northeast` (`median = 14.03d`) compared to **`7.55` days** in `Southeast` (`median = 6.00d`)—proving regional delivery delays stem from last-mile transit rather than order handling.

**Q9. How did you validate that your SQLite queries and Python calculations agreed?**  
`scripts/sql_analysis.py` executes the exact SQL saved in `sql/analysis_queries.sql` against `database/orders.db` and compares every metric against `scripts/kpi_calculations.py` and `scripts/exploratory_analysis.py`. Across all 32 scalar cohort metrics, 5 regions, 75 categories, and 101 weeks, the maximum numeric discrepancy is **`0.0`**.

**Q10. How did you test the Streamlit dashboard automatically without manual clicking alone?**  
I used `streamlit.testing.v1.AppTest` inside `tests/test_phase7_dashboard.py`, `tests/test_phase8_interactivity.py`, and `tests/test_phase9_validation.py` to execute `dashboard/app.py`, verify KPI card values across full/mature cohorts and multi-filters, verify `Reset Filters`, verify boundary date ranges (`2018-09`–`2018-10`), test CSV export round-tripping, and test missing-DB `st.error` recovery (`47 / 47` tests passing).

**Q11. Why did `26.24%` of cancelled orders not appear in product category charts?**  
`775` orders (`164` cancelled, `603` unavailable, `5` created, `2` invoiced, `1` shipped) have zero matching rows in `olist_order_items_dataset.csv`. Using `LEFT JOIN` preserved them under `'no_item_records'` rather than silently dropping them, and the dashboard explicitly alerts viewers to those itemless cancellations.

**Q12. How did you handle missing product category translations in Olist?**  
`olist_products_dataset.csv` has `73` Portuguese categories while `product_category_name_translation.csv` covers `71`, leaving `pc_gamer` and `portateis_cozinha_e_preparadores_de_alimentos` (`13` products) untranslated, plus `610` null-category products (`1,451` orders). We kept official English names where present, retained the 2 untranslated Portuguese labels with an explicit `untranslated_pt_kept` status, and labeled nulls `'uncategorized'`.

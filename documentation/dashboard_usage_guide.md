# Streamlit Dashboard Usage Guide

The interactive dashboard ([`dashboard/app.py`](../dashboard/app.py)) connects live to `database/orders.db` and `data/processed/order_category_analysis.csv`, recalculating all KPIs, charts, and CSV exports dynamically without hardcoded metrics.

---

## 1. Launching the Dashboard

From the repository root with your virtual environment activated:

```powershell
.\venv\Scripts\Activate.ps1
streamlit run dashboard\app.py
```

The app opens in your browser at `http://localhost:8501` using the clean white, navy blue (`#1F4E78`), and orange (`#EA580C`) theme defined in [`.streamlit/config.toml`](../.streamlit/config.toml).

---

## 2. Sidebar Navigation & Interactive Controls

- **Dashboard Section:** Switch between `All Sections (Full Overview)` or focus individually on Sections `1` through `6`.
- **Reporting Cohort Preset:**
  - `Full Dataset (All Orders)`: `2016-09-04` to `2018-10-17` (`99,441` distinct orders).
  - `Mature Cohort (2017-01-01 to 2018-08-31)`: `99,092` distinct orders (excludes late-2016 beta ramp and post-August 2018 extraction-cutoff orders).
- **Order Purchase Date Range:** Custom start/end purchase date selector.
- **Customer Region / Order Status / Product Category:** Multi-select filters that can be combined simultaneously.
  - *Category Deduplication:* Selecting multiple categories filters `orders` via unique `order_id` membership so multi-category orders are counted **once** in order-level KPI cards and exports.
- **Reset Filters Button:** Resets cohort preset, date range, region, status, category, and chart threshold sliders back to defaults in one click.

---

## 3. Distinguishing Order-Level vs. Category-Level Results

Immediately below the top 7 KPI cards, the **Order-Level vs. Category-Level Grain** banner shows both counts side by side:
- **Order-level grain (`1 row = 1 order_id`):** Used by all 7 KPI cards, Regional/State charts, Fulfillment Funnel, Status Distribution, Weekly Trends, Delivery Histograms, and the Section 6 Order Table/CSV export.
- **Category-level grain (`1 row = 1 unique (order_id, category)` pair):** Used in Section 3 (`Product Category Analysis`). Multi-category orders (`786` in the full dataset) appear once in each category they contain, while `no_item_records` captures itemless orders (`775` total, `164` cancelled).

---

## 4. Sections Overview & CSV Exports

1. **Executive Overview:** Distinct-order regional chart + 4-stage fulfillment funnel.
2. **Regional & State Analysis:** Adjustable minimum-orders slider (default `500`) to avoid small-denominator state spikes (`RR` `n=46`), state order counts, state cancellation rates, stacked delivery breakdown (`Order-to-Ship` + `Ship-to-Delivery`), and 27-state table.
3. **Product Category Analysis:** Category volume vs. cancellation rate charts, minimum-orders threshold slider, and expandable category summary CSV export (`olist_filtered_category_summary.csv`).
4. **Fulfillment & Weekly Trend Analysis:** Funnel, 8-status distribution, weekly order volume, weekly fulfillment rate, and weekly cancellation rate (with toggle for Mature Full Weeks Only).
5. **Delivery Duration Analysis:** Duration sample-size summary table (reporting excluded missing and negative counts) and histograms for Order-to-Ship, Ship-to-Delivery, and Total Delivery durations.
6. **Filtered Order Details & CSV Export:** Displays up to 500 preview rows (enriched with `matched_categories` while keeping 1 row per `order_id`) and exports all filtered rows via **Download Filtered Orders CSV** (`olist_filtered_orders.csv`).

---

## 5. Error Handling

If `database/orders.db` or `data/processed/order_category_analysis.csv` is missing or empty, the dashboard displays a clear recovery message instead of crashing:
> Run `python scripts\data_cleaning.py` and `python scripts\sql_analysis.py` first.

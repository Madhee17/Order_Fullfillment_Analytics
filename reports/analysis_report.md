# Exploratory Data Analysis Report — Order Fulfillment & Cancellation Analytics

**Dataset:** Brazilian E-Commerce Public Dataset by Olist (`data/processed/orders_cleaned.csv`, `data/processed/order_category_analysis.csv`, `data/processed/weekly_kpis.csv`)  
**Analysis Script:** [`scripts/exploratory_analysis.py`](../scripts/exploratory_analysis.py)  
**Scope & Grain:** All order-level, regional, and state metrics use distinct `order_id` (`n = 99,441`); product category counts use unique `(order_id, product_category_clean)` pairs (`100,245` total rows, `99,470` with item records across `98,666` distinct orders).  
**Evidence Policy:** All findings below report directly observed figures, exact denominators/sample sizes, and dataset limitations. No unrecorded cancellation causes are inferred or assumed.

---

## Executive Summary

- **Overall Fulfillment Mix (`n = 99,441` distinct orders):** `97.0203%` (`96,478`) were delivered, `0.6285%` (`625`) were explicitly cancelled, `1.1132%` (`1,107`) remained `shipped` without a recorded delivery, and `1.2379%` (`1,231`) remained in pending/other incomplete states (`2.3511%` / `2,338` total incomplete).
- **Regional Demand vs. Logistics:** `Southeast` generated **`68.6498%`** (`68,266` orders) of all demand and recorded the highest cancellation rate (**`0.7119%`**, `486 / 68,266`) alongside the fastest delivery (**`10.7519` days** mean total delivery). Conversely, `North` had the longest `order-to-ship` (**`3.3760` days**) and `ship-to-delivery` (**`19.2452` days**) durations, producing a **`22.5923`-day** mean total delivery time.
- **State Concentration:** Among states with `>= 500` orders (`17` states), `SP` had the highest cancellation rate at **`0.7833%`** (`327 / 41,746`), accounting for `52.32%` (`327 / 625`) of all cancellations. Smaller states such as `RR` (`2.1739%`, `1 / 46`) and `RO` (`1.1858%`, `3 / 253`) appear higher on raw percentages due to small denominators.
- **Category Caveat:** `164` cancelled orders (`26.24%` of all `625` cancellations) have **no line-item records** (`21.1613%` cancellation rate among the `775` itemless orders). Among `27` product categories with `>= 500` distinct orders, `books_general_interest` (**`1.3672%`**, `7 / 512`), `musical_instruments` (**`1.2739%`**, `8 / 628`), and `small_appliances` (**`1.2698%`**, `8 / 630`) had the highest cancellation rates, while `sports_leisure` had the largest cancelled order count (`47 / 7,720`, `0.6088%`).
- **Weekly Growth & Cutoff Bias:** Across `86` mature full weeks (`2017-01-02` to `2018-08-20`), weekly order volume nearly doubled from `867.33` orders/week in `2017` to `1,584.15` orders/week in `2018`, peaking at `3,008` orders during Black Friday week (`2017-11-20`), while overall cancellation rate edged down from `0.5876%` (`2017`) to `0.5588%` (`2018`). Post-August 2018 records (`20` orders, `19` cancelled, `0` delivered) reflect dataset extraction cutoff rather than marketplace collapse.

---

## 1. Customer States with the Highest Cancellation Rates

Across all `27` Brazilian states (`n = 99,441` distinct orders):

### 1.1 Top States Unfiltered (Showing Small-Denominator Sensitivity)

| Rank | State | Region | Total Orders (`n`) | Cancelled Orders | Cancellation Rate (%) | Fulfillment Rate (%) |
|---:|---|---|---:|---:|---:|---:|
| 1 | `RR` | North | 46 | 1 | 2.1739% | 89.1304% |
| 2 | `RO` | North | 253 | 3 | 1.1858% | 96.0474% |
| 3 | `PI` | Northeast | 495 | 4 | 0.8081% | 96.1616% |
| 4 | `SP` | Southeast | 41,746 | 327 | 0.7833% | 97.0177% |
| 5 | `RJ` | Southeast | 12,852 | 86 | 0.6692% | 96.0940% |
| 6 | `GO` | Center-West | 2,020 | 13 | 0.6436% | 96.8812% |

- Four low-volume states recorded **`0` cancellations (`0.0000%`)**: `RN` (`n = 485`), `AM` (`n = 148`), `AC` (`n = 81`), and `AP` (`n = 68`).

### 1.2 Top High-Volume States (`>= 500` Orders; `17` States Qualify)

| Rank | State | Region | Total Orders (`n`) | Cancelled Orders | Cancellation Rate (%) | Fulfillment Rate (%) |
|---:|---|---|---:|---:|---:|---:|
| 1 | `SP` | Southeast | 41,746 | 327 | 0.7833% | 97.0177% |
| 2 | `RJ` | Southeast | 12,852 | 86 | 0.6692% | 96.0940% |
| 3 | `GO` | Center-West | 2,020 | 13 | 0.6436% | 96.8812% |
| 4 | `MG` | Southeast | 11,635 | 64 | 0.5501% | 97.5849% |
| 5 | `MA` | Northeast | 747 | 4 | 0.5355% | 95.9839% |
| 6 | `CE` | Northeast | 1,336 | 7 | 0.5240% | 95.7335% |
| 7 | `SC` | South | 3,637 | 19 | 0.5224% | 97.4979% |

- **Limitation:** Unfiltered percentages in `RR` (`n = 46`), `RO` (`n = 253`), and `PI` (`n = 495`) are driven by only `1` to `4` cancelled orders; adding or removing a single cancellation shifts their rate substantially. Among major markets, `SP` (`0.7833%`) and `RJ` (`0.6692%`) exceed the overall dataset rate (`0.6285%`) and together represent `66.08%` (`413 / 625`) of all cancellations. The dataset does not record why cancellations occurred.

---

## 2. Product Categories with the Highest Cancellation Rates

### 2.1 Critical Structural Finding: Orders Without Item Records
- **`775` orders** have zero matching rows in `olist_order_items_dataset.csv`: **`164` cancelled (`21.1613%`)**, `603` `unavailable` (`77.8065%`), `5` `created`, `2` `invoiced`, `1` `shipped`, and `0` `delivered`.
- Consequently, **`26.24%` (`164 / 625`) of all cancelled orders cannot be attributed to any product category**, leaving `461` cancelled orders across the `98,666` orders (`99,470` order-category pairs) that contain line items.

### 2.2 Category Cancellation Rates Across Volume Thresholds (`74` Categories Total)

- **Top categories overall (unfiltered — severely small denominators):**
  - `pc_gamer` (untranslated): **`12.5000%`** (`1 / 8` orders)
  - `portateis_cozinha_e_preparadores_de_alimentos` (untranslated): **`7.1429%`** (`1 / 14` orders)
  - `diapers_and_hygiene`: **`3.7037%`** (`1 / 27` orders)
  - `dvds_blu_ray`: **`3.3898%`** (`2 / 59` orders)

- **Top categories with `>= 100` distinct orders (`52` categories qualify):**
  1. `fixed_telephony`: **`1.3825%`** (`3 / 217` orders; fulfillment `97.6959%`)
  2. `books_general_interest`: **`1.3672%`** (`7 / 512` orders; fulfillment `96.8750%`)
  3. `home_appliances_2`: **`1.2821%`** (`3 / 234` orders; fulfillment `97.0085%`)
  4. `musical_instruments`: **`1.2739%`** (`8 / 628` orders; fulfillment `97.2930%`)
  5. `small_appliances`: **`1.2698%`** (`8 / 630` orders; fulfillment `96.6667%`)

- **Top categories with `>= 500` distinct orders (`27` categories qualify):**

| Rank | Category | Distinct Orders (`n`) | Cancelled Orders | Cancellation Rate (%) | Fulfillment Rate (%) |
|---:|---|---:|---:|---:|---:|
| 1 | `books_general_interest` | 512 | 7 | 1.3672% | 96.8750% |
| 2 | `musical_instruments` | 628 | 8 | 1.2739% | 97.2930% |
| 3 | `small_appliances` | 630 | 8 | 1.2698% | 96.6667% |
| 4 | `uncategorized` | 1,451 | 14 | 0.9649% | 95.9338% |
| 5 | `toys` | 3,886 | 31 | 0.7977% | 97.8899% |
| 6 | `consoles_games` | 1,062 | 8 | 0.7533% | 95.8569% |
| 7 | `housewares` | 5,884 | 37 | 0.6288% | 97.6037% |

- **Highest cancelled order volume:** `sports_leisure` (`47` cancelled / `7,720` orders, `0.6088%`), `housewares` (`37` / `5,884`, `0.6288%`), `health_beauty` (`36` / `8,836`, `0.4074%`), `computers_accessories` (`35` / `6,689`, `0.5232%`), and `toys` (`31` / `3,886`, `0.7977%`). By contrast, the highest-volume category `bed_bath_table` (`9,417` orders) recorded only `18` cancellations (`0.1911%`, `98.4602%` fulfillment).
- **Limitations:** `786` multi-category orders appear once in each category they contain (so category order counts are not mutually exclusive across categories), `1,451` orders involve `uncategorized` products, and Olist provides no cancellation-reason fields to explain why specific categories cancel more often.

---

## 3. Regional Order Volume, Fulfillment & Delivery Durations

Grouping all `99,441` distinct orders by Brazilian macro-region (`customer_region`) answers Questions 3, 4, and 5 together:

| Region | Total Orders (`n`) | Share of Total | Fulfillment Rate (%) | Cancellation Rate (%) | Order-to-Ship Mean / Median (Days) | `n` (Order-to-Ship) | Ship-to-Delivery Mean / Median (Days) | `n` (Ship-to-Delivery) | Total Delivery Mean / Median (Days) | `n` (Total) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Southeast** | **68,266** | **68.6498%** | 96.9736% | **0.7119%** | 3.2197 / 2.1725 | 66,805 | 7.5464 / 5.9955 | 66,172 | 10.7519 / 8.7101 | 66,193 |
| **South** | 14,148 | 14.2275% | **97.6392%** | 0.4665% | 3.2605 / 2.2822 | 13,870 | 10.7924 / 8.7222 | 13,810 | 14.0324 / 12.1191 | 13,813 |
| **Northeast** | 9,394 | 9.4468% | 96.2742% | 0.4258% | 3.3718 / 2.3366 | 9,232 | 16.6432 / 14.0256 | 9,044 | 20.0050 / 17.3199 | 9,044 |
| **Center-West** | 5,782 | 5.8145% | 97.2674% | 0.4151% | 3.1916 / 2.2659 | 5,687 | 11.8545 / 10.2069 | 5,624 | 15.0178 / 13.2790 | 5,624 |
| **North** | 1,851 | 1.8614% | 97.0286% | 0.4862% | **3.3760 / 2.4497** | 1,823 | **19.2452 / 16.3738** | 1,796 | **22.5923 / 20.1568** | 1,796 |

### Direct Answers (Questions 3, 4 & 5)
- **Most orders (Q3):** **`Southeast`** (`68,266` orders, **`68.6498%`** of total volume), nearly `5x` larger than second-place `South` (`14,148`, `14.2275%`).
- **Longest order-to-ship duration (Q4):** **`North`** (`3.3760` days mean / `2.4497` days median, `valid n = 1,823`), closely followed by `Northeast` (`3.3718` days, `n = 9,232`). Across all 5 regions, pre-carrier handling varies by only `0.1844` days (`3.1916` to `3.3760` days).
- **Longest ship-to-delivery duration (Q5):** **`North`** (`19.2452` days mean / `16.3738` days median, `valid n = 1,796`), followed by `Northeast` (`16.6432` days, `n = 9,044`). Carrier transit in `North` takes **`2.55x`** longer on average than in `Southeast` (`7.5464` days, `n = 66,172`) — a gap of `11.6988` days.
- **Limitation:** Clean duration averages exclude missing timestamps (`1,783` carrier, `2,965` customer), negative sequences (`166` order-to-ship, `23` ship-to-delivery), and ineligible statuses (`75` cancelled with carrier dates, `6` cancelled with delivery dates). Because `North` has a much smaller sample (`n = 1,796–1,823` vs `66,172–66,805` in `Southeast`), regional medians are reported alongside means to confirm the disparity is not outlier-driven.

---

## 4. Weekly Orders & Cancellation Trends

Across all `101` calendar weeks (`2016-08-29` through `2018-10-15` week starts):

- **Steady-state growth (`86` mature full Mon–Sun weeks from `2017-01-02` to `2018-08-20`, `98,962` orders):**
  - **`2017` (`52` weeks):** `45,101` orders (`avg 867.33/week`), `265` cancelled (**`0.5876%`** overall; `0.6696%` unweighted weekly mean).
  - **`2018` (`34` mature weeks):** `53,861` orders (`avg 1,584.15/week`, **`+82.65%`** weekly demand growth), `301` cancelled (**`0.5588%`** overall; `0.5509%` unweighted weekly mean).
- **Volume extremes within mature weeks:**
  - **Lowest mature week:** `2017-01-02` (`46` orders, `0` cancelled = `0.0000%`, `44` delivered = `95.6522%`).
  - **Peak volume week:** `2017-11-20` (Black Friday period: **`3,008` orders**, `9` cancelled = `0.2992%`, `2,915` delivered = `96.9082%`).
- **Cancellation peaks within mature weeks:**
  - `2017-01-09`: `2.5000%` (`2 / 80` — small early-2017 base)
  - `2017-03-20`: `1.6820%` (`11 / 654`)
  - `2018-01-29`: `1.5645%` (`25 / 1,598`)
  - `2017-02-27`: `1.4085%` (`7 / 497`)
  - `2018-08-13`: `1.2267%` (`23 / 1,875`)
  - Monthly view highlights `2018-02` (`73 / 6,728` = `1.0850%`) and `2018-08` (`84 / 6,512` = `1.2899%`) as elevated cancellation months alongside faster `2018-08` delivery (`7.7328` days vs `16.9451` days in `2018-02`).
- **Boundary / cutoff limitation:** Early `2016` beta weeks (`7` weeks, `329` orders, `26` cancelled) and post-August 2018 weeks (`8` weeks after `2018-08-20`: partial week `2018-08-27` with `130` orders / `14` cancelled = `10.7692%`, plus `6` Sep–Oct 2018 weeks totaling `20` orders with `19` cancelled and **`0` delivered**) exhibit severe denominator and extraction-cutoff bias and should not be interpreted as real marketplace failure spikes.

---

## 5. Proportion of Delivered, Cancelled, Shipped & Incomplete Orders

| Reporting Bucket | Included Raw Statuses | Distinct Orders | Share of Total (`99,441`) |
|---|---|---:|---:|
| **Delivered** | `delivered` | **96,478** | **97.0203%** |
| **Shipped (Not Delivered)** | `shipped` | **1,107** | **1.1132%** |
| **Pending & Other Incomplete** | `unavailable` (`609`), `invoiced` (`314`), `processing` (`301`), `created` (`5`), `approved` (`2`) | **1,231** | **1.2379%** |
| *(Combined Incomplete)* | *(`shipped` + Pending & Other)* | *(2,338)* | *(2.3511%)* |
| **Cancelled** | `canceled` | **625** | **0.6285%** |
| **Total** | **All 8 Statuses** | **99,441** | **100.0000%** |

- Incomplete orders (`2,338`, **`2.3511%`**) are **`3.74x`** more numerous than explicitly cancelled orders (`625`, **`0.6285%`**). Keeping them separate prevents inflating cancellation rates above `0.63%`.

---

## 6. Summary of Data Quality Issues Affecting Results

1. **Right-Censoring / Extraction Cutoff (`2018-09`–`2018-10`):** `20` orders (`19` `canceled`, `1` `shipped`, `0` `delivered`) after August 2018 inflate full-snapshot cancellation rate (`0.6285%` vs `0.5853%` mature cohort) and distort late weekly rates to `85.7%–100.0%`.
2. **Missing Order-Item Linkage (`775` orders):** `164` cancelled orders (`26.24%` of all cancellations) and `603` `unavailable` orders (`99.01%` of `unavailable`) lack rows in `olist_order_items_dataset.csv`, hiding over a quarter of cancellations from category-level attribution.
3. **Timestamp Anomalies (`1,397` orders flagged, preserved):** Includes `166` `carrier < purchase`, `1,359` `carrier < approved`, `23` `customer < carrier`, `9` delivered orders missing carrier/customer dates, and `6` `canceled` orders carrying customer delivery dates (`total missing carrier = 1,783`, `total missing customer = 2,965`).
4. **Multi-Item / Multi-Category Fan-Out (`9,803` / `786` orders):** Requires distinct `order_id` counts (`99,441`) and separate order vs. order-category tables (`100,245` rows) so categories never double-count items inside an order.
5. **Untranslated & Missing Product Categories:** `610` products (`1,451` orders in `uncategorized`) have null category names, and `13` products (`pc_gamer` across `8` orders; `portateis_cozinha_e_preparadores_de_alimentos` across `14` orders) lack official English translations.
6. **Absence of Cancellation Reason Metadata:** Because Olist includes no cancellation reason codes, causal explanations (e.g., buyer remorse vs. seller stockout vs. payment failure) cannot be determined from this dataset.

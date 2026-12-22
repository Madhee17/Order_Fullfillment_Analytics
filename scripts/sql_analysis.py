"""Phase 4: SQLite Database Loader, SQL Query Runner, and Python Reconciliation.

Creates ``database/orders.db`` using ``sql/create_tables.sql``, loads cleaned
relational tables (customers, products, orders, order_items) with active
foreign-key enforcement, executes all queries in ``sql/analysis_queries.sql``,
and reconciles every SQL output against Phase 3 Python KPI results.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.data_cleaning import (
    DEFAULT_PROCESSED_DIR,
    DEFAULT_RAW_DIR,
    clean_products_with_translations,
)
from scripts.kpi_calculations import run_phase3_kpis
DEFAULT_DB_PATH = PROJECT_ROOT / "database" / "orders.db"
DEFAULT_CREATE_SQL_PATH = PROJECT_ROOT / "sql" / "create_tables.sql"
DEFAULT_ANALYSIS_SQL_PATH = PROJECT_ROOT / "sql" / "analysis_queries.sql"
DEFAULT_COMPARISON_REPORT_PATH = (
    PROJECT_ROOT / "reports" / "phase4_sql_vs_python_comparison.md"
)


def parse_named_sql_queries(sql_path: Path) -> dict[str, str]:
    """Parse ``-- [QUERY: <name>]`` blocks from a SQL file into an ordered map."""
    content = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^--\s*\[QUERY:\s*([a-zA-Z0-9_]+)\s*\]\s*$", re.MULTILINE)
    matches = list(pattern.finditer(content))
    if not matches:
        raise ValueError(f"No '-- [QUERY: <name>]' markers found in {sql_path}")

    queries: dict[str, str] = {}
    for idx, match in enumerate(matches):
        name = match.group(1)
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(content)
        sql_text = content[start:end].strip()
        if not sql_text:
            raise ValueError(f"Empty SQL block for query '{name}' in {sql_path}")
        queries[name] = sql_text
    return queries


def _prepare_tables_for_sqlite(
    processed_dir: Path,
    raw_dir: Path,
) -> dict[str, pd.DataFrame]:
    """Prepare normalized relational DataFrames matching sql/create_tables.sql."""
    orders_clean = pd.read_csv(processed_dir / "orders_cleaned.csv")
    items_clean = pd.read_csv(processed_dir / "order_items_cleaned.csv")

    raw_products = pd.read_csv(raw_dir / "olist_products_dataset.csv")
    raw_trans = pd.read_csv(raw_dir / "product_category_name_translation.csv")
    products_clean, _ = clean_products_with_translations(raw_products, raw_trans)

    customers_tbl = orders_clean[
        [
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
            "customer_region",
        ]
    ].drop_duplicates(subset=["customer_id"])

    products_tbl = products_clean[
        [
            "product_id",
            "product_category_name",
            "product_category_name_english",
            "product_category_clean",
            "category_translation_status",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ]
    ]

    orders_tbl = orders_clean[
        [
            "order_id",
            "customer_id",
            "order_status",
            "status_group",
            "is_delivered",
            "is_canceled",
            "is_incomplete",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
            "purchase_date",
            "purchase_week_start",
            "purchase_year_month",
            "order_to_ship_days_raw",
            "ship_to_delivery_days_raw",
            "total_delivery_days_raw",
            "order_to_ship_days_clean",
            "ship_to_delivery_days_clean",
            "total_delivery_days_clean",
            "has_date_sequence_issue",
            "has_item_records",
            "item_count",
            "distinct_product_count",
            "distinct_category_count",
            "order_items_price_total",
            "order_freight_total",
            "order_gross_value",
        ]
    ].copy()
    for bool_col in (
        "is_delivered",
        "is_canceled",
        "is_incomplete",
        "has_date_sequence_issue",
        "has_item_records",
    ):
        orders_tbl[bool_col] = orders_tbl[bool_col].astype(int)

    order_items_tbl = items_clean[
        [
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
            "item_total_value",
        ]
    ]

    return {
        "customers": customers_tbl,
        "products": products_tbl,
        "orders": orders_tbl,
        "order_items": order_items_tbl,
    }


def create_and_load_database(
    db_path: Path = DEFAULT_DB_PATH,
    create_sql_path: Path = DEFAULT_CREATE_SQL_PATH,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    raw_dir: Path = DEFAULT_RAW_DIR,
) -> dict[str, Any]:
    """Create schema from SQL file, load cleaned tables, and verify foreign keys."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    create_sql = create_sql_path.read_text(encoding="utf-8")
    tables = _prepare_tables_for_sqlite(processed_dir, raw_dir)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(create_sql)
        conn.execute("PRAGMA foreign_keys = ON;")

        # Insert parent tables first so every foreign key is validated on load.
        load_order = ("customers", "products", "orders", "order_items")
        row_counts: dict[str, int] = {}
        for table_name in load_order:
            df = tables[table_name]
            df.to_sql(
                table_name,
                conn,
                if_exists="append",
                index=False,
                chunksize=5000,
            )
            count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            row_counts[table_name] = int(count)

        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        conn.commit()

    return {
        "db_path": str(db_path),
        "table_counts": row_counts,
        "foreign_key_violations": len(fk_violations),
    }


def execute_named_queries(
    db_path: Path = DEFAULT_DB_PATH,
    analysis_sql_path: Path = DEFAULT_ANALYSIS_SQL_PATH,
) -> dict[str, pd.DataFrame]:
    """Execute every named query from ``sql/analysis_queries.sql`` against SQLite."""
    queries = parse_named_sql_queries(analysis_sql_path)
    results: dict[str, pd.DataFrame] = {}

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        for name, sql in queries.items():
            results[name] = pd.read_sql_query(sql, conn)
    return results


def compare_sql_and_python_kpis(
    sql_results: dict[str, pd.DataFrame],
    orders_cleaned_path: Path = DEFAULT_PROCESSED_DIR / "orders_cleaned.csv",
) -> dict[str, Any]:
    """Compare SQL query results against Phase 3 Python KPI results."""
    py_results = run_phase3_kpis(
        orders_path=orders_cleaned_path,
        save_weekly_csv=False,
    )
    sql_cohorts = sql_results["total_orders_and_kpis_by_cohort"].set_index("cohort_name")
    sql_durations = sql_results["duration_kpis_summary"].set_index(
        ["cohort_name", "duration_metric"]
    )
    sql_weekly = sql_results["weekly_order_trends"].copy()
    py_weekly = py_results["weekly_df"].copy()

    cohort_pairs = [
        ("Full Dataset Cohort (2016-09-04 to 2018-10-17)", py_results["full_kpis"]),
        ("Mature Reporting Cohort (2017-01-01 to 2018-08-31)", py_results["cohort_kpis"]),
    ]

    scalar_rows: list[dict[str, Any]] = []
    for cohort_label, py_kpis in cohort_pairs:
        sql_row = sql_cohorts.loc[cohort_label]
        scalar_metrics = [
            ("total_distinct_orders", py_kpis["total_distinct_orders"], int(sql_row["total_distinct_orders"])),
            ("cancelled_distinct_orders", py_kpis["cancelled_distinct_orders"], int(sql_row["cancelled_distinct_orders"])),
            ("cancellation_rate_pct", py_kpis["cancellation_rate_pct"], float(sql_row["cancellation_rate_pct"])),
            ("delivered_distinct_orders", py_kpis["delivered_distinct_orders"], int(sql_row["delivered_distinct_orders"])),
            ("delivered_share_pct", py_kpis["delivered_share_pct"], float(sql_row["delivered_share_pct"])),
            ("shipped_not_delivered_orders", py_kpis["shipped_not_delivered_orders"], int(sql_row["shipped_not_delivered_orders"])),
            ("pending_and_other_incomplete_orders", py_kpis["pending_and_other_incomplete_orders"], int(sql_row["pending_and_other_incomplete_orders"])),
            ("total_incomplete_orders", py_kpis["total_incomplete_orders"], int(sql_row["total_incomplete_orders"])),
        ]
        duration_pairs = [
            ("order_to_ship (delivered+shipped)", py_kpis["order_to_ship_duration"]),
            ("order_to_ship (delivered_only)", py_kpis["order_to_ship_delivered_only"]),
            ("ship_to_delivery (delivered)", py_kpis["ship_to_delivery_duration"]),
            ("total_order_to_delivery (delivered)", py_kpis["total_order_to_delivery_duration"]),
        ]
        for dur_label, py_dur in duration_pairs:
            d_row = sql_durations.loc[(cohort_label, dur_label)]
            scalar_metrics.append(
                (f"{dur_label} :: valid_n", py_dur["valid_observations"], int(d_row["valid_observations"]))
            )
            scalar_metrics.append(
                (f"{dur_label} :: avg_days", py_dur["mean_days"], float(d_row["avg_duration_days"]))
            )

        for metric_name, py_val, sql_val in scalar_metrics:
            diff = round(abs(float(sql_val) - float(py_val)), 6)
            scalar_rows.append(
                {
                    "cohort": cohort_label,
                    "metric": metric_name,
                    "python_value": py_val,
                    "sql_value": sql_val,
                    "abs_diff": diff,
                    "exact_match": diff == 0.0,
                }
            )

    # Compare all 101 weekly rows between SQL and Python
    py_weekly["purchase_week_start"] = py_weekly["purchase_week_start"].astype(str)
    merged_weekly = py_weekly.merge(
        sql_weekly, on="purchase_week_start", suffixes=("_py", "_sql"), how="outer"
    )
    weekly_count_diffs = int(
        (merged_weekly["weekly_order_count_py"] != merged_weekly["weekly_order_count_sql"]).sum()
    )
    weekly_cancel_diffs = int(
        (merged_weekly["cancelled_orders_py"] != merged_weekly["cancelled_orders_sql"]).sum()
    )
    max_cancel_rate_diff = round(
        float(
            (
                merged_weekly["weekly_cancellation_rate_pct_py"]
                - merged_weekly["weekly_cancellation_rate_pct_sql"]
            )
            .abs()
            .max()
        ),
        6,
    )

    return {
        "scalar_comparisons": pd.DataFrame(scalar_rows),
        "weekly_row_count_py": len(py_weekly),
        "weekly_row_count_sql": len(sql_weekly),
        "weekly_order_count_mismatches": weekly_count_diffs,
        "weekly_cancelled_order_mismatches": weekly_cancel_diffs,
        "weekly_max_cancel_rate_diff_pct": max_cancel_rate_diff,
    }


def build_comparison_report_markdown(
    load_summary: dict[str, Any],
    sql_results: dict[str, pd.DataFrame],
    comparison: dict[str, Any],
) -> str:
    """Create a Markdown report documenting SQL outputs and SQL vs Python parity."""
    scalar_df = comparison["scalar_comparisons"]
    join_check = sql_results["join_duplication_verification"].iloc[0]

    lines = [
        "# Phase 4 SQL & SQLite Verification Report",
        "",
        f"**Database:** `database/orders.db`  ",
        "**Schema Script:** `sql/create_tables.sql`  ",
        "**Query Script:** `sql/analysis_queries.sql`",
        "",
        "---",
        "",
        "## 1. Loaded Table Counts & Referential Integrity",
        "",
        "| Table | Primary Key | Row Count | Foreign Key Violations |",
        "|---|---|---:|---:|",
        f"| `customers` | `customer_id` | {load_summary['table_counts']['customers']:,} | {load_summary['foreign_key_violations']} |",
        f"| `products` | `product_id` | {load_summary['table_counts']['products']:,} | {load_summary['foreign_key_violations']} |",
        f"| `orders` | `order_id` | {load_summary['table_counts']['orders']:,} | {load_summary['foreign_key_violations']} |",
        f"| `order_items` | `(order_id, order_item_id)` | {load_summary['table_counts']['order_items']:,} | {load_summary['foreign_key_violations']} |",
        "",
        "---",
        "",
        "## 2. One-to-Many Join Double-Counting Check",
        "",
        "- `orders LEFT JOIN order_items` naive `COUNT(*)`: "
        f"**{int(join_check['joined_row_count_naive']):,}** rows",
        "- `COUNT(DISTINCT o.order_id)`: "
        f"**{int(join_check['true_distinct_orders']):,}** distinct orders",
        "- Inflated rows avoided by `DISTINCT`: "
        f"**{int(join_check['inflated_extra_rows_if_not_distinct']):,}** rows",
        "",
        "---",
        "",
        "## 3. SQL vs. Python KPI Comparison",
        "",
        "| Cohort | Metric | Python Value | SQLite Value | Abs Diff | Exact Match |",
        "|---|---|---:|---:|---:|:---:|",
    ]
    for _, row in scalar_df.iterrows():
        lines.append(
            f"| {row['cohort']} | `{row['metric']}` | {row['python_value']} | "
            f"{row['sql_value']} | {row['abs_diff']} | {'Yes' if row['exact_match'] else 'No'} |"
        )

    max_scalar_diff = round(float(scalar_df["abs_diff"].max()), 6)
    max_weekly_diff = comparison["weekly_max_cancel_rate_diff_pct"]

    lines.extend(
        [
            "",
            "### Weekly Trend Reconciliation (`101` weeks)",
            f"- Python weeks: **{comparison['weekly_row_count_py']}** vs. SQLite weeks: **{comparison['weekly_row_count_sql']}**",
            f"- `weekly_order_count` mismatches: **{comparison['weekly_order_count_mismatches']}**",
            f"- `cancelled_orders` mismatches: **{comparison['weekly_cancelled_order_mismatches']}**",
            f"- Max absolute difference in `weekly_cancellation_rate_pct`: **{max_weekly_diff}** percentage points",
            "",
            "### Notes on Any SQL vs. Python Differences",
            f"- Max absolute difference across all scalar KPIs (counts, rates, valid sample sizes, and mean durations): **{max_scalar_diff}**.",
            "- Duration calculations in SQLite use `julianday(end) - julianday(start)` (IEEE-754 Julian day float) compared against Pandas nanosecond `timedelta.dt.total_seconds() / 86400.0`.",
            "- Any `0.0001` difference (if present) arises solely from tie-breaking differences between SQLite `ROUND(..., 4)` (round half away from zero) and Python `round(..., 4)` (round half to even) or 15-digit IEEE-754 Julian day representation.",
        ]
    )
    return "\n".join(lines) + "\n"


def run_phase4_pipeline(
    db_path: Path = DEFAULT_DB_PATH,
    create_sql_path: Path = DEFAULT_CREATE_SQL_PATH,
    analysis_sql_path: Path = DEFAULT_ANALYSIS_SQL_PATH,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    raw_dir: Path = DEFAULT_RAW_DIR,
    report_path: Path = DEFAULT_COMPARISON_REPORT_PATH,
    verbose: bool = True,
) -> dict[str, Any]:
    """Build SQLite DB, run all analytical SQL queries, and compare against Python."""
    load_summary = create_and_load_database(
        db_path=db_path,
        create_sql_path=create_sql_path,
        processed_dir=processed_dir,
        raw_dir=raw_dir,
    )
    sql_results = execute_named_queries(
        db_path=db_path,
        analysis_sql_path=analysis_sql_path,
    )
    comparison = compare_sql_and_python_kpis(
        sql_results=sql_results,
        orders_cleaned_path=processed_dir / "orders_cleaned.csv",
    )

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_md = build_comparison_report_markdown(load_summary, sql_results, comparison)
    report_path.write_text(report_md, encoding="utf-8")

    if verbose:
        print("=" * 78)
        print("PHASE 4: SQLITE DATABASE LOAD & SQL QUERY OUTPUTS")
        print("=" * 78)
        print(f"Database path           : {load_summary['db_path']}")
        print(f"Table row counts        : {load_summary['table_counts']}")
        print(f"Foreign key violations  : {load_summary['foreign_key_violations']}")

        for name, df in sql_results.items():
            print("\n" + "-" * 78)
            print(f"SQL QUERY: {name} (rows={len(df)})")
            print("-" * 78)
            if name == "orders_by_product_category":
                print("Top 15 categories by distinct orders:")
                print(df.head(15).to_string(index=False))
            elif name == "weekly_order_trends":
                print("First 5 weeks:")
                print(df.head(5).to_string(index=False))
                print("Last 8 weeks:")
                print(df.tail(8).to_string(index=False))
            else:
                print(df.to_string(index=False))

        print("\n" + "=" * 78)
        print("SQL VS. PYTHON KPI RECONCILIATION")
        print("=" * 78)
        print(comparison["scalar_comparisons"].to_string(index=False))
        print(
            f"\nWeekly reconciliation ({comparison['weekly_row_count_sql']} weeks): "
            f"order_count_mismatches={comparison['weekly_order_count_mismatches']}, "
            f"cancelled_mismatches={comparison['weekly_cancelled_order_mismatches']}, "
            f"max_cancel_rate_diff={comparison['weekly_max_cancel_rate_diff_pct']}"
        )
        print(f"Saved comparison report: {report_path}")

    return {
        "load_summary": load_summary,
        "sql_results": sql_results,
        "comparison": comparison,
    }


def main() -> int:
    """CLI entry point for Phase 4 SQL database creation and analysis."""
    parser = argparse.ArgumentParser(
        description="Build database/orders.db, run SQL queries, and compare with Python."
    )
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--create-sql", type=Path, default=DEFAULT_CREATE_SQL_PATH)
    parser.add_argument("--analysis-sql", type=Path, default=DEFAULT_ANALYSIS_SQL_PATH)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--report-path", type=Path, default=DEFAULT_COMPARISON_REPORT_PATH)
    args = parser.parse_args()

    run_phase4_pipeline(
        db_path=args.db_path,
        create_sql_path=args.create_sql,
        analysis_sql_path=args.analysis_sql,
        processed_dir=args.processed_dir,
        raw_dir=args.raw_dir,
        report_path=args.report_path,
        verbose=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Phase 4 tests verifying SQLite schema, FK constraints, SQL queries, and Python parity."""

from __future__ import annotations

import sqlite3

import pytest

from scripts.sql_analysis import (
    DEFAULT_ANALYSIS_SQL_PATH,
    DEFAULT_COMPARISON_REPORT_PATH,
    DEFAULT_CREATE_SQL_PATH,
    DEFAULT_DB_PATH,
    compare_sql_and_python_kpis,
    execute_named_queries,
)


def test_phase4_artifacts_exist() -> None:
    """Verify database, SQL scripts, and comparison report exist and are non-empty."""
    for path in (
        DEFAULT_DB_PATH,
        DEFAULT_CREATE_SQL_PATH,
        DEFAULT_ANALYSIS_SQL_PATH,
        DEFAULT_COMPARISON_REPORT_PATH,
    ):
        assert path.is_file(), f"Missing Phase 4 deliverable: {path}"
        assert path.stat().st_size > 0, f"Empty Phase 4 deliverable: {path}"


def test_sqlite_schema_counts_and_foreign_keys() -> None:
    """Verify row counts and active primary/foreign key constraints in orders.db."""
    with sqlite3.connect(DEFAULT_DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        assert conn.execute("PRAGMA foreign_key_check;").fetchall() == []

        assert conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 99_441
        assert conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 32_951
        assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 99_441
        assert conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0] == 112_650

        # Inserting an order with a nonexistent customer_id must fail FK check.
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO orders (
                    order_id, customer_id, order_status, status_group,
                    is_delivered, is_canceled, is_incomplete,
                    order_purchase_timestamp, order_estimated_delivery_date,
                    purchase_date, purchase_week_start, purchase_year_month,
                    has_date_sequence_issue, has_item_records, item_count,
                    distinct_product_count, distinct_category_count,
                    order_items_price_total, order_freight_total, order_gross_value
                ) VALUES (
                    'bad_order', 'nonexistent_customer', 'delivered', 'delivered',
                    1, 0, 0,
                    '2018-01-01 00:00:00', '2018-01-10 00:00:00',
                    '2018-01-01', '2018-01-01', '2018-01',
                    0, 0, 0, 0, 0, 0.0, 0.0, 0.0
                )
                """
            )


def test_sql_prevents_one_to_many_double_counting() -> None:
    """Verify SQL queries use DISTINCT order_id to prevent join row inflation."""
    sql_results = execute_named_queries(DEFAULT_DB_PATH, DEFAULT_ANALYSIS_SQL_PATH)

    join_check = sql_results["join_duplication_verification"].iloc[0]
    assert int(join_check["joined_row_count_naive"]) == 113_425
    assert int(join_check["true_distinct_orders"]) == 99_441
    assert int(join_check["inflated_extra_rows_if_not_distinct"]) == 13_984

    cat_df = sql_results["orders_by_product_category"]
    assert int(cat_df["distinct_orders"].sum()) == 100_245
    assert int(cat_df["total_line_items"].sum()) == 112_650

    region_df = sql_results["orders_by_region"]
    assert len(region_df) == 5
    assert int(region_df["total_distinct_orders"].sum()) == 99_441
    assert int(region_df["delivered_orders"].sum()) == 96_478
    assert int(region_df["cancelled_orders"].sum()) == 625
    assert int(region_df["incomplete_orders"].sum()) == 2_338


def test_sql_and_python_kpi_parity() -> None:
    """Verify 100% numeric reconciliation between SQLite and Phase 3 Python KPIs."""
    sql_results = execute_named_queries(DEFAULT_DB_PATH, DEFAULT_ANALYSIS_SQL_PATH)
    comparison = compare_sql_and_python_kpis(sql_results)

    scalar_df = comparison["scalar_comparisons"]
    assert scalar_df["exact_match"].all(), scalar_df[~scalar_df["exact_match"]]
    assert comparison["weekly_row_count_py"] == comparison["weekly_row_count_sql"] == 101
    assert comparison["weekly_order_count_mismatches"] == 0
    assert comparison["weekly_cancelled_order_mismatches"] == 0
    assert comparison["weekly_max_cancel_rate_diff_pct"] == 0.0

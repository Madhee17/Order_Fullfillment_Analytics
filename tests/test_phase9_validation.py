"""Phase 9: End-to-End Senior Data Quality Validation Suite.

Covers all 13 validation checks across raw data, cleaning outputs, Python KPIs,
SQLite queries, regional/category aggregations, dashboard filters, CSV exports,
and missing-input-file error handling.
"""

from __future__ import annotations

import datetime as dt
import io
import sqlite3
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.app import (
    PROJECT_ROOT,
    apply_dashboard_filters,
    build_filtered_orders_export_df,
    load_dashboard_sources,
)
from scripts.data_cleaning import (
    DEFAULT_PROCESSED_DIR,
    DEFAULT_RAW_DIR,
    run_phase2_pipeline,
)
from scripts.exploratory_analysis import (
    DEFAULT_ORDER_CATEGORY_PATH,
    analyze_by_category,
    analyze_by_region,
    analyze_status_proportions,
)
from scripts.inspect_raw_data import run_raw_audit
from scripts.kpi_calculations import (
    DEFAULT_ORDERS_PATH,
    DEFAULT_WEEKLY_OUT_PATH,
    calculate_summary_kpis,
    run_phase3_kpis,
    validate_order_grain,
)
from scripts.sql_analysis import (
    DEFAULT_ANALYSIS_SQL_PATH,
    DEFAULT_DB_PATH,
    compare_sql_and_python_kpis,
    execute_named_queries,
    run_phase4_pipeline,
)


@pytest.fixture(scope="module")
def project_artifacts() -> dict[str, object]:
    """Load processed datasets, Python KPIs, SQL query results, and dashboard data once."""
    orders_clean = pd.read_csv(
        DEFAULT_ORDERS_PATH,
        parse_dates=[
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    )
    items_clean = pd.read_csv(DEFAULT_PROCESSED_DIR / "order_items_cleaned.csv")
    order_cat = pd.read_csv(DEFAULT_ORDER_CATEGORY_PATH)
    weekly_csv = pd.read_csv(DEFAULT_WEEKLY_OUT_PATH)

    py_kpis = run_phase3_kpis(
        orders_path=DEFAULT_ORDERS_PATH,
        weekly_out_path=DEFAULT_WEEKLY_OUT_PATH,
        save_weekly_csv=False,
    )
    sql_results = execute_named_queries(DEFAULT_DB_PATH, DEFAULT_ANALYSIS_SQL_PATH)
    dash_orders, dash_cat = load_dashboard_sources()

    return {
        "orders_clean": orders_clean,
        "items_clean": items_clean,
        "order_cat": order_cat,
        "weekly_csv": weekly_csv,
        "py_kpis": py_kpis,
        "sql_results": sql_results,
        "dash_orders": dash_orders,
        "dash_cat": dash_cat,
    }


def test_01_python_and_sql_kpi_reconciliation(project_artifacts: dict[str, object]) -> None:
    """Task 1: Compare Python KPI results with SQL results across cohorts and weeks."""
    sql_results = project_artifacts["sql_results"]
    comp = compare_sql_and_python_kpis(sql_results, DEFAULT_ORDERS_PATH)

    scalar_df = comp["scalar_comparisons"]
    assert len(scalar_df) == 32
    assert scalar_df["exact_match"].all(), scalar_df[~scalar_df["exact_match"]]
    assert comp["weekly_row_count_py"] == comp["weekly_row_count_sql"] == 101
    assert comp["weekly_order_count_mismatches"] == 0
    assert comp["weekly_cancelled_order_mismatches"] == 0
    assert comp["weekly_max_cancel_rate_diff_pct"] == 0.0


def test_02_cancellation_rate_numerator_and_denominator(
    project_artifacts: dict[str, object],
) -> None:
    """Task 2: Verify cancellation-rate numerator excludes incomplete orders and denominator includes all."""
    py_kpis = project_artifacts["py_kpis"]
    full = py_kpis["full_kpis"]
    cohort = py_kpis["cohort_kpis"]

    assert full["cancelled_distinct_orders"] == 625
    assert full["total_distinct_orders"] == 99_441
    assert full["cancellation_rate_pct"] == pytest.approx(625 / 99_441 * 100.0, abs=1e-4)

    assert cohort["cancelled_distinct_orders"] == 580
    assert cohort["total_distinct_orders"] == 99_092
    assert cohort["cancellation_rate_pct"] == pytest.approx(580 / 99_092 * 100.0, abs=1e-4)


def test_03_delivered_and_incomplete_order_counts(
    project_artifacts: dict[str, object],
) -> None:
    """Task 3: Validate delivered, shipped, and pending/other incomplete counts."""
    full = project_artifacts["py_kpis"]["full_kpis"]
    orders_clean = project_artifacts["orders_clean"]

    assert full["delivered_distinct_orders"] == 96_478
    assert full["shipped_not_delivered_orders"] == 1_107
    assert full["pending_and_other_incomplete_orders"] == 1_231
    assert full["total_incomplete_orders"] == 2_338
    assert (
        full["delivered_distinct_orders"]
        + full["cancelled_distinct_orders"]
        + full["total_incomplete_orders"]
    ) == 99_441

    # Confirm mutual exclusivity across every order row.
    assert (
        orders_clean["is_delivered"].astype(int)
        + orders_clean["is_canceled"].astype(int)
        + orders_clean["is_incomplete"].astype(int)
        == 1
    ).all()


def test_04_order_to_ship_duration_validation(
    project_artifacts: dict[str, object],
) -> None:
    """Task 4: Validate order-to-ship duration average, sample size, and exclusions."""
    ots = project_artifacts["py_kpis"]["full_kpis"]["order_to_ship_duration"]
    orders_clean = project_artifacts["orders_clean"]

    # 99,441 total - 1,783 missing carrier - 75 canceled w/ carrier - 166 negative = 97,417
    assert ots["valid_observations"] == 97_417
    assert ots["missing_required_timestamps_in_eligible"] == 2
    assert ots["negative_durations_in_eligible"] == 166
    assert ots["mean_days"] == pytest.approx(3.2412, abs=1e-4)
    assert ots["median_days"] == pytest.approx(2.2087, abs=1e-4)
    assert (orders_clean["order_to_ship_days_clean"].dropna() >= 0).all()


def test_05_ship_to_delivery_duration_validation(
    project_artifacts: dict[str, object],
) -> None:
    """Task 5: Validate ship-to-delivery duration average, sample size, and exclusions."""
    std = project_artifacts["py_kpis"]["full_kpis"]["ship_to_delivery_duration"]
    orders_clean = project_artifacts["orders_clean"]

    # 96,478 delivered - 9 missing carrier/customer - 23 negative = 96,446
    assert std["valid_observations"] == 96_446
    assert std["missing_required_timestamps_in_eligible"] == 9
    assert std["negative_durations_in_eligible"] == 23
    assert std["mean_days"] == pytest.approx(9.3333, abs=1e-4)
    assert std["median_days"] == pytest.approx(7.1003, abs=1e-4)
    assert (orders_clean["ship_to_delivery_days_clean"].dropna() >= 0).all()


def test_06_negative_durations_identified_not_deleted(
    project_artifacts: dict[str, object],
) -> None:
    """Task 6: Verify negative durations are preserved in raw columns, flagged, and excluded from clean means."""
    orders_clean = project_artifacts["orders_clean"]

    assert len(orders_clean) == 99_441
    assert int(orders_clean["flag_approved_before_purchase"].sum()) == 0
    assert int(orders_clean["flag_carrier_before_purchase"].sum()) == 166
    assert int(orders_clean["flag_carrier_before_approved"].sum()) == 1_359
    assert int(orders_clean["flag_customer_before_carrier"].sum()) == 23
    assert int(orders_clean["flag_customer_before_approved"].sum()) == 61
    assert int(orders_clean["flag_customer_before_purchase"].sum()) == 0
    assert (orders_clean["order_to_ship_days_raw"].dropna() < 0).sum() == 166
    assert (orders_clean["ship_to_delivery_days_raw"].dropna() < 0).sum() == 23


def test_07_missing_dates_audit_and_no_zero_imputation(
    project_artifacts: dict[str, object],
) -> None:
    """Task 7: Check missing timestamp counts and ensure missing timestamps are never treated as 0."""
    orders_clean = project_artifacts["orders_clean"]

    assert int(orders_clean["order_purchase_timestamp"].isna().sum()) == 0
    assert int(orders_clean["order_approved_at"].isna().sum()) == 160
    assert int(orders_clean["order_delivered_carrier_date"].isna().sum()) == 1_783
    assert int(orders_clean["order_delivered_customer_date"].isna().sum()) == 2_965
    assert int(orders_clean["order_estimated_delivery_date"].isna().sum()) == 0
    assert int(orders_clean["flag_delivered_missing_dates"].sum()) == 9
    assert int(orders_clean["flag_non_delivered_with_delivery_date"].sum()) == 6

    # Build minimal synthetic orders with missing timestamps to confirm mean ignores NaT rather than filling 0.
    mini = pd.DataFrame(
        [
            {
                "order_id": "M1",
                "order_status": "delivered",
                "order_purchase_timestamp": "2018-01-01 00:00:00",
                "order_approved_at": "2018-01-01 01:00:00",
                "order_delivered_carrier_date": "2018-01-05 00:00:00",  # 4d
                "order_delivered_customer_date": "2018-01-11 00:00:00",  # 6d std
            },
            {
                "order_id": "M2",
                "order_status": "delivered",
                "order_purchase_timestamp": "2018-01-02 00:00:00",
                "order_approved_at": "2018-01-02 01:00:00",
                "order_delivered_carrier_date": None,
                "order_delivered_customer_date": None,
            },
        ]
    )
    mini_kpis = calculate_summary_kpis(mini)
    assert mini_kpis["order_to_ship_duration"]["valid_observations"] == 1
    assert mini_kpis["order_to_ship_duration"]["mean_days"] == pytest.approx(4.0)
    assert mini_kpis["ship_to_delivery_duration"]["valid_observations"] == 1
    assert mini_kpis["ship_to_delivery_duration"]["mean_days"] == pytest.approx(6.0)


def test_08_duplicate_order_ids_check(
    project_artifacts: dict[str, object],
) -> None:
    """Task 8: Verify zero duplicate order_ids across order-grain files, DB, and join guards."""
    orders_clean = project_artifacts["orders_clean"]
    items_clean = project_artifacts["items_clean"]
    order_cat = project_artifacts["order_cat"]

    assert orders_clean["order_id"].duplicated().sum() == 0
    assert items_clean.duplicated(subset=["order_id", "order_item_id"]).sum() == 0
    assert order_cat.duplicated(subset=["order_id", "product_category_clean"]).sum() == 0

    with sqlite3.connect(DEFAULT_DB_PATH) as conn:
        dup_orders_db = conn.execute(
            "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM orders"
        ).fetchone()[0]
        assert dup_orders_db == 0

    dup_df = pd.concat([orders_clean.iloc[:2], orders_clean.iloc[:1]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate order_id"):
        validate_order_grain(dup_df)


def test_09_regional_aggregation_python_vs_sql(
    project_artifacts: dict[str, object],
) -> None:
    """Task 9: Test regional aggregation across Python and SQLite."""
    orders_clean = project_artifacts["orders_clean"]
    sql_reg = project_artifacts["sql_results"]["orders_by_region"].set_index("customer_region")
    py_reg = analyze_by_region(orders_clean).set_index("customer_region")

    assert len(py_reg) == len(sql_reg) == 5
    assert int(py_reg["total_orders"].sum()) == 99_441
    for region in py_reg.index:
        assert int(py_reg.loc[region, "total_orders"]) == int(
            sql_reg.loc[region, "total_distinct_orders"]
        )
        assert int(py_reg.loc[region, "delivered_orders"]) == int(
            sql_reg.loc[region, "delivered_orders"]
        )
        assert int(py_reg.loc[region, "cancelled_orders"]) == int(
            sql_reg.loc[region, "cancelled_orders"]
        )
        assert float(py_reg.loc[region, "cancellation_rate_pct"]) == pytest.approx(
            float(sql_reg.loc[region, "cancellation_rate_pct"]), abs=1e-4
        )
        assert float(py_reg.loc[region, "avg_total_delivery_days"]) == pytest.approx(
            float(sql_reg.loc[region, "avg_total_delivery_days"]), abs=1e-4
        )


def test_10_category_aggregation_python_vs_sql(
    project_artifacts: dict[str, object],
) -> None:
    """Task 10: Test category aggregation across Python and SQLite without double-counting."""
    order_cat = project_artifacts["order_cat"]
    sql_cat = project_artifacts["sql_results"]["orders_by_product_category"].set_index(
        "product_category"
    )
    cat_res = analyze_by_category(order_cat)
    py_cat = cat_res["all_categories"].set_index("product_category_clean")
    no_items = cat_res["no_item_orders_summary"].iloc[0]

    assert len(py_cat) == 74
    assert len(sql_cat) == 75  # 74 product categories + 'no_item_records'
    assert int(no_items["distinct_orders"]) == int(
        sql_cat.loc["no_item_records", "distinct_orders"]
    )
    assert int(no_items["cancelled_orders"]) == int(
        sql_cat.loc["no_item_records", "cancelled_orders"]
    )

    for cat_name in py_cat.index:
        assert int(py_cat.loc[cat_name, "distinct_orders"]) == int(
            sql_cat.loc[cat_name, "distinct_orders"]
        )
        assert int(py_cat.loc[cat_name, "cancelled_orders"]) == int(
            sql_cat.loc[cat_name, "cancelled_orders"]
        )
        assert float(py_cat.loc[cat_name, "cancellation_rate_pct"]) == pytest.approx(
            float(sql_cat.loc[cat_name, "cancellation_rate_pct"]), abs=1e-4
        )


def test_11_dashboard_filters_and_boundary_weeks(
    project_artifacts: dict[str, object],
) -> None:
    """Task 11: Test dashboard filters across single, multi-select, and boundary-week ranges."""
    dash_orders = project_artifacts["dash_orders"]
    dash_cat = project_artifacts["dash_cat"]

    # Boundary date range (only Sep-Oct 2018) via AppTest must render cleanly without empty mature-week error.
    at = AppTest.from_file(PROJECT_ROOT / "dashboard" / "app.py", default_timeout=60)
    at.run()
    assert not at.exception

    at.sidebar.date_input(key="date_range_filter").set_value(
        (dt.date(2018, 9, 1), dt.date(2018, 10, 17))
    ).run()
    assert not at.exception
    m = {x.label: x.value for x in at.metric}
    assert m["Total Orders"] == "20"
    assert m["Delivered Orders"] == "0"
    assert m["Cancellation Rate"] == "95.00%"

    # Reset and verify combined Region + Category + Status filter updates KPIs accurately
    at.sidebar.button(key="reset_filters").click().run()
    at.sidebar.multiselect(key="region_filter").select("Southeast")
    at.sidebar.multiselect(key="category_filter").select("sports_leisure")
    at.sidebar.multiselect(key="status_filter").select("delivered").select("canceled")
    at.run()
    assert not at.exception

    expected_orders, _ = apply_dashboard_filters(
        dash_orders,
        dash_cat,
        dt.date(2016, 9, 4),
        dt.date(2018, 10, 17),
        ["Southeast"],
        ["delivered", "canceled"],
        ["sports_leisure"],
    )
    expected_kpis = calculate_summary_kpis(expected_orders)
    m2 = {x.label: x.value for x in at.metric}
    assert m2["Total Orders"] == f"{expected_kpis['total_distinct_orders']:,}"
    assert m2["Delivered Orders"] == f"{expected_kpis['delivered_distinct_orders']:,}"


def test_12_csv_exports_and_dashboard_download(
    project_artifacts: dict[str, object],
) -> None:
    """Task 12: Test processed CSV files and dashboard filtered CSV export round-trip."""
    assert len(project_artifacts["orders_clean"]) == 99_441
    assert len(project_artifacts["items_clean"]) == 112_650
    assert len(project_artifacts["order_cat"]) == 100_245
    assert len(project_artifacts["weekly_csv"]) == 101

    dash_orders = project_artifacts["dash_orders"]
    dash_cat = project_artifacts["dash_cat"]
    filtered_orders, filtered_cat = apply_dashboard_filters(
        dash_orders,
        dash_cat,
        dt.date(2018, 1, 1),
        dt.date(2018, 8, 31),
        ["South"],
        ["delivered", "canceled"],
        ["bed_bath_table", "furniture_decor"],
    )
    export_df = build_filtered_orders_export_df(filtered_orders, filtered_cat)
    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    parsed_back = pd.read_csv(io.StringIO(csv_bytes.decode("utf-8")))

    assert len(parsed_back) == len(filtered_orders)
    assert parsed_back["order_id"].nunique() == len(filtered_orders)
    assert set(export_df.columns) == set(parsed_back.columns)

    # Confirm Streamlit renders download_button in Section 6 cleanly
    at = AppTest.from_file(PROJECT_ROOT / "dashboard" / "app.py", default_timeout=60)
    at.run()
    at.sidebar.radio(key="nav_section").set_value("6. Filtered Orders & CSV Export").run()
    assert not at.exception
    assert len(at.dataframe) == 1


def test_13_missing_input_files_behavior(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Task 13: Test pipeline scripts and Streamlit UI error handling when files are missing."""
    # 1. Phase 1 audit reports missing raw files cleanly
    audit = run_raw_audit(tmp_path)
    assert len(audit["file_status"]["missing"]) == 9

    # 2. Phase 2 data cleaning raises FileNotFoundError on missing raw CSVs
    with pytest.raises(FileNotFoundError):
        run_phase2_pipeline(
            raw_dir=tmp_path,
            processed_dir=tmp_path / "out",
            report_path=tmp_path / "report.md",
            verbose=False,
        )

    # 3. Phase 3 KPIs raise FileNotFoundError on missing orders_cleaned.csv
    with pytest.raises(FileNotFoundError):
        run_phase3_kpis(
            orders_path=tmp_path / "missing_orders.csv",
            weekly_out_path=tmp_path / "weekly.csv",
        )

    # 4. Phase 4 SQL loader raises FileNotFoundError on missing processed CSVs
    with pytest.raises(FileNotFoundError):
        run_phase4_pipeline(
            db_path=tmp_path / "test.db",
            processed_dir=tmp_path,
            raw_dir=DEFAULT_RAW_DIR,
            report_path=tmp_path / "cmp.md",
            verbose=False,
        )

    # 5. Phase 7/8 Dashboard shows friendly st.error UI and stops without crashing when DB is missing
    monkeypatch.setenv("OLIST_DB_PATH", str(tmp_path / "nonexistent.db"))
    monkeypatch.setenv("OLIST_ORDER_CATEGORY_PATH", str(DEFAULT_ORDER_CATEGORY_PATH))
    at = AppTest.from_file(PROJECT_ROOT / "dashboard" / "app.py", default_timeout=60)
    at.run()
    assert not at.exception
    assert len(at.error) == 1
    assert "Unable to load prepared analytics data" in at.error[0].value

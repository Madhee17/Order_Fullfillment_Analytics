"""Phase 7 tests verifying Streamlit dashboard data loading, filters, and AppTest UI."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard.app import (
    PROJECT_ROOT,
    SECTION_OPTIONS,
    apply_dashboard_filters,
    load_dashboard_sources,
)
from scripts.exploratory_analysis import DEFAULT_ORDER_CATEGORY_PATH
from scripts.sql_analysis import DEFAULT_DB_PATH


def test_missing_database_or_dataset_raises_clear_error(tmp_path: Path) -> None:
    """Verify clear FileNotFoundError when database or processed CSV is missing."""
    with pytest.raises(FileNotFoundError, match="Required dataset/database"):
        load_dashboard_sources(
            db_path=tmp_path / "missing.db",
            order_category_path=DEFAULT_ORDER_CATEGORY_PATH,
        )

    with pytest.raises(FileNotFoundError, match="Required dataset/database"):
        load_dashboard_sources(
            db_path=DEFAULT_DB_PATH,
            order_category_path=tmp_path / "missing_cat.csv",
        )


def test_category_filter_never_duplicates_multi_category_orders() -> None:
    """Verify filtering by multiple categories preserves distinct order_id grain."""
    orders_df, order_cat_df = load_dashboard_sources()

    start = dt.date(2016, 9, 1)
    end = dt.date(2018, 10, 31)
    filtered_orders, filtered_cat = apply_dashboard_filters(
        orders_df=orders_df,
        order_cat_df=order_cat_df,
        start_date=start,
        end_date=end,
        selected_regions=[],
        selected_statuses=[],
        selected_categories=["bed_bath_table", "furniture_decor"],
    )

    assert len(filtered_orders) > 0
    assert filtered_orders["order_id"].nunique() == len(filtered_orders)
    assert filtered_cat["order_id"].nunique() == len(filtered_orders)
    # Sum of single-category distinct counts exceeds combined distinct orders due to overlap.
    assert len(filtered_cat) > len(filtered_orders)


def test_streamlit_dashboard_renders_all_sections_and_cohort_toggle() -> None:
    """Run dashboard/app.py via Streamlit AppTest and verify KPIs, charts, and filters."""
    at = AppTest.from_file(PROJECT_ROOT / "dashboard" / "app.py", default_timeout=60)
    at.run()

    assert not at.exception
    assert not at.error

    metric_map = {m.label: m.value for m in at.metric}
    assert metric_map["Total Orders"] == "99,441"
    assert metric_map["Delivered Orders"] == "96,478"
    assert metric_map["Cancellation Rate"] == "0.63%"
    assert metric_map["Incomplete Orders"] == "2,338"
    assert metric_map["Avg Order-to-Ship Duration"] == "3.24 days"
    assert metric_map["Avg Ship-to-Delivery Duration"] == "9.33 days"
    assert metric_map["Avg Total Delivery Duration"] == "12.56 days"

    # Toggle Mature Reporting Cohort in sidebar and verify KPIs recalculate dynamically.
    at.sidebar.radio(key="cohort_preset").set_value(
        "Mature Cohort (2017-01-01 to 2018-08-31)"
    ).run()
    assert not at.exception
    updated_metrics = {m.label: m.value for m in at.metric}
    assert updated_metrics["Total Orders"] == "99,092"
    assert updated_metrics["Delivered Orders"] == "96,211"

    # Switch through each navigation section and verify clean execution.
    for section in SECTION_OPTIONS[1:]:
        at.sidebar.radio(key="nav_section").set_value(section).run()
        assert not at.exception, f"Exception on section {section}: {at.exception}"

    # Verify empty filter combination shows friendly warning without crashing.
    at.sidebar.multiselect(key="status_filter").select("delivered")
    at.sidebar.multiselect(key="category_filter").select("no_item_records")
    at.run()
    assert not at.exception
    assert len(at.warning) >= 1

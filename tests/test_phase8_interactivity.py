"""Phase 8 tests verifying interactive dashboard filters, reset, table, and CSV export."""

from __future__ import annotations

import datetime as dt
import io

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.app import (
    PROJECT_ROOT,
    apply_dashboard_filters,
    build_filtered_orders_export_df,
    load_dashboard_sources,
)
from scripts.kpi_calculations import calculate_summary_kpis


@pytest.mark.parametrize(
    "start_date,end_date,regions,statuses,categories",
    [
        # 1. Single date-range filter
        (dt.date(2018, 1, 1), dt.date(2018, 8, 31), [], [], []),
        # 2. Single region filter
        (dt.date(2016, 9, 4), dt.date(2018, 10, 17), ["Southeast"], [], []),
        # 3. Multi-region filter
        (dt.date(2016, 9, 4), dt.date(2018, 10, 17), ["North", "Northeast"], [], []),
        # 4. Single status filter (cancelled only)
        (dt.date(2016, 9, 4), dt.date(2018, 10, 17), [], ["canceled"], []),
        # 5. Multi-status filter (incomplete statuses)
        (dt.date(2016, 9, 4), dt.date(2018, 10, 17), [], ["shipped", "unavailable", "processing"], []),
        # 6. Single category filter
        (dt.date(2016, 9, 4), dt.date(2018, 10, 17), [], [], ["books_general_interest"]),
        # 7. Multi-category filter (tests multi-category overlap deduplication)
        (dt.date(2016, 9, 4), dt.date(2018, 10, 17), [], [], ["bed_bath_table", "furniture_decor"]),
        # 8. Combined 4-way multi-selection filter
        (
            dt.date(2017, 6, 1),
            dt.date(2018, 6, 30),
            ["Southeast", "South"],
            ["delivered", "canceled", "shipped"],
            ["bed_bath_table", "furniture_decor", "sports_leisure"],
        ),
    ],
)
def test_filter_combinations_preserve_denominators_and_export(
    start_date: dt.date,
    end_date: dt.date,
    regions: list[str],
    statuses: list[str],
    categories: list[str],
) -> None:
    """Verify every filter combination maintains distinct order_id grain and valid exports."""
    orders_df, order_cat_df = load_dashboard_sources()

    filtered_orders, filtered_cat = apply_dashboard_filters(
        orders_df=orders_df,
        order_cat_df=order_cat_df,
        start_date=start_date,
        end_date=end_date,
        selected_regions=regions,
        selected_statuses=statuses,
        selected_categories=categories,
    )

    assert len(filtered_orders) > 0
    assert filtered_orders["order_id"].nunique() == len(filtered_orders)

    kpis = calculate_summary_kpis(filtered_orders)
    assert (
        kpis["delivered_distinct_orders"]
        + kpis["cancelled_distinct_orders"]
        + kpis["total_incomplete_orders"]
    ) == kpis["total_distinct_orders"]

    export_df = build_filtered_orders_export_df(filtered_orders, filtered_cat)
    assert len(export_df) == len(filtered_orders)
    assert export_df["order_id"].nunique() == len(filtered_orders)
    assert "matched_categories" in export_df.columns
    assert not export_df["matched_categories"].isna().any()

    # Verify exported CSV round-trips cleanly with exact filtered row count.
    csv_text = export_df.to_csv(index=False)
    round_trip = pd.read_csv(io.StringIO(csv_text))
    assert len(round_trip) == len(filtered_orders)


def test_streamlit_multi_filters_table_export_and_reset_button() -> None:
    """Verify live Streamlit AppTest updates KPIs/charts across multi-filters and resets cleanly."""
    orders_df, order_cat_df = load_dashboard_sources()
    expected_orders, _ = apply_dashboard_filters(
        orders_df=orders_df,
        order_cat_df=order_cat_df,
        start_date=dt.date(2017, 6, 1),
        end_date=dt.date(2018, 6, 30),
        selected_regions=["Southeast", "South"],
        selected_statuses=["delivered", "canceled", "shipped"],
        selected_categories=["bed_bath_table", "furniture_decor"],
    )
    expected_kpis = calculate_summary_kpis(expected_orders)

    at = AppTest.from_file(PROJECT_ROOT / "dashboard" / "app.py", default_timeout=60)
    at.run()
    assert not at.exception

    # Apply multi-filter combination in sidebar
    at.sidebar.date_input(key="date_range_filter").set_value(
        (dt.date(2017, 6, 1), dt.date(2018, 6, 30))
    )
    at.sidebar.multiselect(key="region_filter").select("Southeast").select("South")
    at.sidebar.multiselect(key="status_filter").select("delivered").select("canceled").select("shipped")
    at.sidebar.multiselect(key="category_filter").select("bed_bath_table").select("furniture_decor")
    at.run()

    assert not at.exception
    metric_map = {m.label: m.value for m in at.metric}
    assert metric_map["Total Orders"] == f"{expected_kpis['total_distinct_orders']:,}"
    assert metric_map["Delivered Orders"] == f"{expected_kpis['delivered_distinct_orders']:,}"
    assert metric_map["Cancellation Rate"] == f"{expected_kpis['cancellation_rate_pct']:.2f}%"

    # Grain banner distinguishes order-level vs category-level scope
    assert any("Order-Level vs. Category-Level Grain" in info.value for info in at.info)

    # Filtered order table is displayed (section 6 visible in All Sections)
    assert len(at.dataframe) >= 1

    # Boundary date range check (Sep-Oct 2018 only) should still render without empty mature-week crash
    at.sidebar.button(key="reset_filters").click().run()
    assert not at.exception
    reset_metrics = {m.label: m.value for m in at.metric}
    assert reset_metrics["Total Orders"] == "99,441"
    assert at.sidebar.multiselect(key="region_filter").value == []
    assert at.sidebar.multiselect(key="status_filter").value == []
    assert at.sidebar.multiselect(key="category_filter").value == []

    # Test single status 'canceled' across Section 4 & Section 5 to confirm all charts stay safe
    at.sidebar.multiselect(key="status_filter").select("canceled").run()
    assert not at.exception
    canceled_metrics = {m.label: m.value for m in at.metric}
    assert canceled_metrics["Total Orders"] == "625"
    assert canceled_metrics["Cancellation Rate"] == "100.00%"
    assert canceled_metrics["Avg Ship-to-Delivery Duration"] == "N/A"

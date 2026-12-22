"""Phase 5 tests verifying Pandas exploratory analysis outputs and report."""

from __future__ import annotations

import pytest

from scripts.exploratory_analysis import PROJECT_ROOT, run_phase5_eda


def test_phase5_report_exists_and_non_empty() -> None:
    """Verify reports/analysis_report.md was generated and is non-empty."""
    report_path = PROJECT_ROOT / "reports" / "analysis_report.md"
    assert report_path.is_file()
    assert report_path.stat().st_size > 2000


def test_phase5_eda_reconciliations_and_answers() -> None:
    """Verify state, category, region, status, trend, and data quality numbers."""
    res = run_phase5_eda(verbose=False)

    # 1. States: 27 states sum to 99,441; SP leads high-volume states (>=500)
    all_states = res["states"]["all_states"]
    hv_states = res["states"]["high_volume_states"]
    assert len(all_states) == 27
    assert int(all_states["total_orders"].sum()) == 99_441
    assert int(all_states["cancelled_orders"].sum()) == 625
    assert len(hv_states) == 17
    assert hv_states.iloc[0]["customer_state"] == "SP"
    assert int(hv_states.iloc[0]["cancelled_orders"]) == 327

    # 2. Categories: 74 categories + 775 itemless orders (164 canceled)
    all_cats = res["categories"]["all_categories"]
    cats_500 = res["categories"]["categories_min_500"]
    no_items = res["categories"]["no_item_orders_summary"].iloc[0]
    assert len(all_cats) == 74
    assert len(cats_500) == 27
    assert cats_500.iloc[0]["product_category_clean"] == "books_general_interest"
    assert int(no_items["distinct_orders"]) == 775
    assert int(no_items["cancelled_orders"]) == 164

    # 3-5. Regions: Southeast has most orders; North has longest order-to-ship & ship-to-delivery
    regions = res["regions"]
    assert len(regions) == 5
    assert int(regions["total_orders"].sum()) == 99_441
    assert regions.iloc[0]["customer_region"] == "Southeast"
    assert int(regions.iloc[0]["total_orders"]) == 68_266

    longest_ots = regions.sort_values("avg_order_to_ship_days", ascending=False).iloc[0]
    longest_std = regions.sort_values("avg_ship_to_delivery_days", ascending=False).iloc[0]
    assert longest_ots["customer_region"] == "North"
    assert longest_std["customer_region"] == "North"
    assert float(longest_ots["avg_order_to_ship_days"]) == pytest.approx(3.3760)
    assert float(longest_std["avg_ship_to_delivery_days"]) == pytest.approx(19.2452)

    # 6. Weekly & monthly trends
    trends = res["trends"]
    assert trends["mature_weeks_count"] == 86
    assert trends["peak_order_week"]["purchase_week_start"] == "2017-11-20"
    assert int(trends["peak_order_week"]["weekly_order_count"]) == 3_008
    assert trends["tail_2018_orders"] == 150  # 130 in 2018-08-27 + 20 in Sep-Oct 2018

    # 7. Status buckets sum exactly to 99,441
    buckets = res["statuses"]["buckets"]
    assert int(buckets["distinct_orders"].sum()) == 99_441
    assert float(buckets["share_pct"].sum()) == pytest.approx(100.0, abs=0.001)

    # 8. Data quality metrics
    dq = res["data_quality"]
    assert dq["orders_without_items"] == 775
    assert dq["canceled_without_items"] == 164
    assert dq["post_aug_2018_orders"] == 20
    assert dq["post_aug_2018_delivered"] == 0

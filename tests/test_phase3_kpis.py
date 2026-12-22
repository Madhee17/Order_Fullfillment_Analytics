"""Phase 3 tests verifying KPI math on manual examples and the Olist dataset."""

from __future__ import annotations

import pandas as pd
import pytest

from scripts.kpi_calculations import (
    DEFAULT_ORDERS_PATH,
    DEFAULT_WEEKLY_OUT_PATH,
    PROJECT_ROOT,
    calculate_summary_kpis,
    calculate_weekly_kpis,
    run_phase3_kpis,
)


def _make_manual_orders_df() -> pd.DataFrame:
    """Build a small 8-order hand-verified dataset covering edge cases."""
    rows = [
        # Week 1 (2018-01-01 to 2018-01-07)
        {
            "order_id": "O1",
            "order_status": "delivered",
            "order_purchase_timestamp": "2018-01-01 00:00:00",
            "order_approved_at": "2018-01-01 01:00:00",
            "order_delivered_carrier_date": "2018-01-03 00:00:00",  # +2.0d
            "order_delivered_customer_date": "2018-01-08 00:00:00",  # +5.0d std, +7.0d tot
        },
        {
            "order_id": "O2",
            "order_status": "delivered",
            "order_purchase_timestamp": "2018-01-02 00:00:00",
            "order_approved_at": "2018-01-02 01:00:00",
            "order_delivered_carrier_date": "2018-01-06 00:00:00",  # +4.0d
            "order_delivered_customer_date": "2018-01-12 00:00:00",  # +6.0d std, +10.0d tot
        },
        {
            "order_id": "O3",
            "order_status": "delivered",
            "order_purchase_timestamp": "2018-01-03 00:00:00",
            "order_approved_at": "2018-01-03 01:00:00",
            "order_delivered_carrier_date": "2018-01-05 00:00:00",  # +2.0d
            "order_delivered_customer_date": None,  # missing delivery timestamp
        },
        {
            "order_id": "O4",
            "order_status": "delivered",
            "order_purchase_timestamp": "2018-01-04 00:00:00",
            "order_approved_at": "2018-01-04 01:00:00",
            "order_delivered_carrier_date": "2018-01-08 00:00:00",  # +4.0d
            "order_delivered_customer_date": "2018-01-07 00:00:00",  # -1.0d std (invalid), +3.0d tot
        },
        # Week 2 (2018-01-08 to 2018-01-14)
        {
            "order_id": "O5",
            "order_status": "delivered",
            "order_purchase_timestamp": "2018-01-08 00:00:00",
            "order_approved_at": "2018-01-08 01:00:00",
            "order_delivered_carrier_date": "2018-01-07 00:00:00",  # -1.0d ots (invalid)
            "order_delivered_customer_date": "2018-01-10 00:00:00",  # +3.0d std, +2.0d tot
        },
        {
            "order_id": "O6",
            "order_status": "canceled",
            "order_purchase_timestamp": "2018-01-08 00:00:00",
            "order_approved_at": "2018-01-08 01:00:00",
            "order_delivered_carrier_date": "2018-01-09 00:00:00",  # canceled: excluded from durations
            "order_delivered_customer_date": "2018-01-11 00:00:00",
        },
        {
            "order_id": "O7",
            "order_status": "shipped",
            "order_purchase_timestamp": "2018-01-09 00:00:00",
            "order_approved_at": "2018-01-09 01:00:00",
            "order_delivered_carrier_date": "2018-01-12 00:00:00",  # +3.0d ots
            "order_delivered_customer_date": None,
        },
        {
            "order_id": "O8",
            "order_status": "unavailable",
            "order_purchase_timestamp": "2018-01-10 00:00:00",
            "order_approved_at": "2018-01-10 01:00:00",
            "order_delivered_carrier_date": None,
            "order_delivered_customer_date": None,
        },
    ]
    return pd.DataFrame(rows)


def test_manual_verified_kpi_example() -> None:
    """Verify every KPI formula against a small hand-calculated dataset."""
    df = _make_manual_orders_df()
    kpis = calculate_summary_kpis(df)

    # Counts and denominators (incomplete orders included in denominator, not canceled)
    assert kpis["total_distinct_orders"] == 8
    assert kpis["cancelled_distinct_orders"] == 1
    assert kpis["cancellation_rate_pct"] == pytest.approx(12.5)
    assert kpis["delivered_distinct_orders"] == 5
    assert kpis["delivered_share_pct"] == pytest.approx(62.5)
    assert kpis["shipped_not_delivered_orders"] == 1
    assert kpis["pending_and_other_incomplete_orders"] == 1
    assert kpis["total_incomplete_orders"] == 2

    # Order-to-ship: valid = {O1:2, O2:4, O3:2, O4:4, O7:3} -> mean 15/5 = 3.0d
    ots = kpis["order_to_ship_duration"]
    assert ots["valid_observations"] == 5
    assert ots["negative_durations_in_eligible"] == 1
    assert ots["mean_days"] == pytest.approx(3.0)

    # Ship-to-delivery: valid = {O1:5, O2:6, O5:3} -> mean 14/3 = 4.6667d
    std = kpis["ship_to_delivery_duration"]
    assert std["valid_observations"] == 3
    assert std["missing_required_timestamps_in_eligible"] == 1
    assert std["negative_durations_in_eligible"] == 1
    assert std["mean_days"] == pytest.approx(4.6667)

    # Total delivery: valid = {O1:7, O2:10, O4:3, O5:2} -> mean 22/4 = 5.5d
    tot = kpis["total_order_to_delivery_duration"]
    assert tot["valid_observations"] == 4
    assert tot["missing_required_timestamps_in_eligible"] == 1
    assert tot["negative_durations_in_eligible"] == 0
    assert tot["mean_days"] == pytest.approx(5.5)


def test_manual_weekly_kpis_and_duplicate_order_guard() -> None:
    """Verify weekly KPI aggregation and duplicate order_id guard."""
    df = _make_manual_orders_df()
    weekly = calculate_weekly_kpis(df)
    assert len(weekly) == 2

    assert int(weekly.loc[0, "weekly_order_count"]) == 4
    assert int(weekly.loc[0, "cancelled_orders"]) == 0
    assert float(weekly.loc[0, "weekly_cancellation_rate_pct"]) == pytest.approx(0.0)

    assert int(weekly.loc[1, "weekly_order_count"]) == 4
    assert int(weekly.loc[1, "cancelled_orders"]) == 1
    assert float(weekly.loc[1, "weekly_cancellation_rate_pct"]) == pytest.approx(25.0)

    dup_df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate order_id"):
        calculate_summary_kpis(dup_df)


def test_real_dataset_phase3_kpis_and_deliverables() -> None:
    """Verify calculated KPIs and deliverables on the cleaned Olist dataset."""
    results = run_phase3_kpis(
        orders_path=DEFAULT_ORDERS_PATH,
        weekly_out_path=DEFAULT_WEEKLY_OUT_PATH,
        save_weekly_csv=True,
    )
    full = results["full_kpis"]
    cohort = results["cohort_kpis"]
    weekly = results["weekly_df"]

    assert (PROJECT_ROOT / "reports" / "kpi_dictionary.md").is_file()
    assert DEFAULT_WEEKLY_OUT_PATH.is_file()

    # Full dataset reconciliation
    assert full["total_distinct_orders"] == 99_441
    assert full["cancelled_distinct_orders"] == 625
    assert full["delivered_distinct_orders"] == 96_478
    assert full["shipped_not_delivered_orders"] == 1_107
    assert full["pending_and_other_incomplete_orders"] == 1_231
    assert full["total_incomplete_orders"] == 2_338
    assert (
        full["delivered_distinct_orders"]
        + full["cancelled_distinct_orders"]
        + full["total_incomplete_orders"]
    ) == full["total_distinct_orders"]

    assert full["order_to_ship_duration"]["valid_observations"] == 97_417
    assert full["ship_to_delivery_duration"]["valid_observations"] == 96_446
    assert full["total_order_to_delivery_duration"]["valid_observations"] == 96_470

    # Mature cohort (2017-01-01 to 2018-08-31) reconciliation
    assert cohort["total_distinct_orders"] == 99_092
    assert cohort["cancelled_distinct_orders"] == 580
    assert cohort["delivered_distinct_orders"] == 96_211
    assert cohort["shipped_not_delivered_orders"] == 1_097
    assert cohort["pending_and_other_incomplete_orders"] == 1_204

    # Weekly sums match total orders and total cancelled orders
    assert int(weekly["weekly_order_count"].sum()) == 99_441
    assert int(weekly["cancelled_orders"].sum()) == 625
    assert int(weekly["delivered_orders"].sum()) == 96_478

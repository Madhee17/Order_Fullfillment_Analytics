"""Phase 3: Business KPI Calculations using Python and Pandas.

Computes order-level fulfillment, cancellation, incomplete-order, delivery
duration, and weekly trend KPIs from ``data/processed/orders_cleaned.csv``.
Enforces strict distinct-order-ID grain, keeps incomplete orders separate from
cancelled orders, excludes missing and negative timestamps from duration
averages (never treating missing timestamps as zero), and reports exact
sample sizes and cohort boundaries.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ORDERS_PATH = PROJECT_ROOT / "data" / "processed" / "orders_cleaned.csv"
DEFAULT_WEEKLY_OUT_PATH = PROJECT_ROOT / "data" / "processed" / "weekly_kpis.csv"

# Dataset snapshot reference date (latest observed timestamp in the dataset).
REFERENCE_SNAPSHOT_DATE = "2018-10-17 17:30:18"

# Consistent mature complete-month reporting cohort: excludes sparse 2016 beta
# ramp-up (329 orders across Sep-Dec 2016) and post-cutoff Sep-Oct 2018 tail
# (20 orders, 0 deliveries).
REPORTING_COHORT_START = "2017-01-01 00:00:00"
REPORTING_COHORT_END = "2018-08-31 23:59:59"

PENDING_AND_OTHER_INCOMPLETE_STATUSES: tuple[str, ...] = (
    "unavailable",
    "invoiced",
    "processing",
    "created",
    "approved",
)


def load_cleaned_orders(orders_path: Path = DEFAULT_ORDERS_PATH) -> pd.DataFrame:
    """Load the cleaned order-grain dataset with parsed datetime columns."""
    date_cols = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    df = pd.read_csv(orders_path, parse_dates=date_cols)
    validate_order_grain(df)
    return df


def validate_order_grain(df: pd.DataFrame) -> None:
    """Ensure the DataFrame has one row per unique order_id (no duplicate orders)."""
    if "order_id" not in df.columns:
        raise ValueError("Input DataFrame must contain an 'order_id' column.")
    if df["order_id"].isna().any():
        raise ValueError("Input DataFrame contains missing 'order_id' values.")
    dup_count = int(df["order_id"].duplicated().sum())
    if dup_count > 0:
        raise ValueError(
            f"Expected unique order_id grain, but found {dup_count} duplicate order_id rows."
        )


def filter_reporting_cohort(
    df: pd.DataFrame,
    start_ts: str = REPORTING_COHORT_START,
    end_ts: str = REPORTING_COHORT_END,
) -> pd.DataFrame:
    """Filter orders to a bounded purchase-timestamp reporting cohort."""
    validate_order_grain(df)
    purchase_ts = pd.to_datetime(df["order_purchase_timestamp"])
    mask = (purchase_ts >= pd.Timestamp(start_ts)) & (
        purchase_ts <= pd.Timestamp(end_ts)
    )
    return df.loc[mask].copy()


def _compute_duration_stats(
    df: pd.DataFrame,
    raw_col: str,
    eligible_mask: pd.Series,
) -> dict[str, Any]:
    """Compute valid duration stats without ever treating missing timestamps as zero."""
    raw_series = pd.to_numeric(df[raw_col], errors="coerce")

    eligible_raw = raw_series.loc[eligible_mask]
    missing_in_eligible = int(eligible_raw.isna().sum())
    non_null_eligible = eligible_raw.dropna()
    negative_in_eligible = non_null_eligible[non_null_eligible < 0]
    valid_series = non_null_eligible[non_null_eligible >= 0]

    # Also inspect all non-null negative durations across the whole DataFrame.
    all_non_null = raw_series.dropna()
    all_negative = all_non_null[all_non_null < 0]
    non_eligible_non_null = int(raw_series.loc[~eligible_mask].notna().sum())

    return {
        "eligible_status_orders": int(eligible_mask.sum()),
        "missing_required_timestamps_in_eligible": missing_in_eligible,
        "missing_timestamps_all_orders": int(raw_series.isna().sum()),
        "non_eligible_orders_with_timestamps": non_eligible_non_null,
        "negative_durations_in_eligible": int(len(negative_in_eligible)),
        "negative_durations_all_orders": int(len(all_negative)),
        "negative_min_days": (
            round(float(negative_in_eligible.min()), 4)
            if len(negative_in_eligible) > 0
            else None
        ),
        "negative_median_hours": (
            round(float(negative_in_eligible.median() * 24.0), 4)
            if len(negative_in_eligible) > 0
            else None
        ),
        "valid_observations": int(len(valid_series)),
        "mean_days": (
            round(float(valid_series.mean()), 4) if len(valid_series) > 0 else None
        ),
        "median_days": (
            round(float(valid_series.median()), 4) if len(valid_series) > 0 else None
        ),
        "min_days": (
            round(float(valid_series.min()), 4) if len(valid_series) > 0 else None
        ),
        "max_days": (
            round(float(valid_series.max()), 4) if len(valid_series) > 0 else None
        ),
    }


def compute_duration_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Compute raw duration columns in days if they are not already present."""
    out = df.copy()
    for col in (
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
    ):
        out[col] = pd.to_datetime(out[col], errors="coerce")

    seconds_per_day = 86400.0
    if "order_to_ship_days_raw" not in out.columns:
        out["order_to_ship_days_raw"] = (
            out["order_delivered_carrier_date"] - out["order_purchase_timestamp"]
        ).dt.total_seconds() / seconds_per_day
    if "ship_to_delivery_days_raw" not in out.columns:
        out["ship_to_delivery_days_raw"] = (
            out["order_delivered_customer_date"] - out["order_delivered_carrier_date"]
        ).dt.total_seconds() / seconds_per_day
    if "total_delivery_days_raw" not in out.columns:
        out["total_delivery_days_raw"] = (
            out["order_delivered_customer_date"] - out["order_purchase_timestamp"]
        ).dt.total_seconds() / seconds_per_day
    return out


def calculate_summary_kpis(df: pd.DataFrame) -> dict[str, Any]:
    """Calculate core order-level KPIs and duration sample diagnostics.

    Always counts distinct ``order_id`` values, separates incomplete orders from
    cancelled orders, and excludes missing/negative timestamps from durations.
    """
    validate_order_grain(df)
    work = compute_duration_columns(df)

    total_orders = int(work["order_id"].nunique())
    if total_orders == 0:
        raise ValueError("Cannot calculate KPIs on an empty order DataFrame.")

    cancelled_mask = work["order_status"] == "canceled"
    delivered_mask = work["order_status"] == "delivered"
    shipped_mask = work["order_status"] == "shipped"
    pending_other_mask = work["order_status"].isin(
        PENDING_AND_OTHER_INCOMPLETE_STATUSES
    )
    all_incomplete_mask = shipped_mask | pending_other_mask

    cancelled_orders = int(work.loc[cancelled_mask, "order_id"].nunique())
    delivered_orders = int(work.loc[delivered_mask, "order_id"].nunique())
    shipped_not_delivered = int(work.loc[shipped_mask, "order_id"].nunique())
    pending_other_incomplete = int(work.loc[pending_other_mask, "order_id"].nunique())
    total_incomplete_orders = int(work.loc[all_incomplete_mask, "order_id"].nunique())

    pending_breakdown = {
        status: int(work.loc[work["order_status"] == status, "order_id"].nunique())
        for status in PENDING_AND_OTHER_INCOMPLETE_STATUSES
    }

    # Duration cohorts:
    # - order_to_ship: delivered + shipped (orders handed over to carrier)
    # - ship_to_delivery & total_delivery: delivered orders only
    ots_stats = _compute_duration_stats(
        work,
        "order_to_ship_days_raw",
        work["order_status"].isin(["delivered", "shipped"]),
    )
    ots_delivered_only = _compute_duration_stats(
        work, "order_to_ship_days_raw", delivered_mask
    )
    std_stats = _compute_duration_stats(
        work, "ship_to_delivery_days_raw", delivered_mask
    )
    tot_stats = _compute_duration_stats(
        work, "total_delivery_days_raw", delivered_mask
    )

    purchase_min = pd.to_datetime(work["order_purchase_timestamp"]).min()
    purchase_max = pd.to_datetime(work["order_purchase_timestamp"]).max()

    return {
        "cohort_start": str(purchase_min),
        "cohort_end": str(purchase_max),
        "reference_snapshot_date": REFERENCE_SNAPSHOT_DATE,
        "total_distinct_orders": total_orders,
        "cancelled_distinct_orders": cancelled_orders,
        "cancellation_rate_pct": round(cancelled_orders / total_orders * 100.0, 4),
        "delivered_distinct_orders": delivered_orders,
        "delivered_share_pct": round(delivered_orders / total_orders * 100.0, 4),
        "shipped_not_delivered_orders": shipped_not_delivered,
        "shipped_not_delivered_share_pct": round(
            shipped_not_delivered / total_orders * 100.0, 4
        ),
        "pending_and_other_incomplete_orders": pending_other_incomplete,
        "pending_and_other_incomplete_share_pct": round(
            pending_other_incomplete / total_orders * 100.0, 4
        ),
        "pending_and_other_breakdown": pending_breakdown,
        "total_incomplete_orders": total_incomplete_orders,
        "total_incomplete_share_pct": round(
            total_incomplete_orders / total_orders * 100.0, 4
        ),
        "order_to_ship_duration": ots_stats,
        "order_to_ship_delivered_only": ots_delivered_only,
        "ship_to_delivery_duration": std_stats,
        "total_order_to_delivery_duration": tot_stats,
    }


def calculate_weekly_kpis(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate weekly order counts, status splits, and cancellation rates."""
    validate_order_grain(df)
    work = df.copy()
    work["order_purchase_timestamp"] = pd.to_datetime(work["order_purchase_timestamp"])
    work["purchase_week_start"] = (
        work["order_purchase_timestamp"].dt.to_period("W-SUN").dt.start_time.dt.date
    )
    work["is_delivered"] = work["order_status"] == "delivered"
    work["is_canceled"] = work["order_status"] == "canceled"
    work["is_shipped"] = work["order_status"] == "shipped"
    work["is_pending_other"] = work["order_status"].isin(
        PENDING_AND_OTHER_INCOMPLETE_STATUSES
    )

    weekly = (
        work.groupby("purchase_week_start", as_index=False)
        .agg(
            weekly_order_count=("order_id", "nunique"),
            delivered_orders=("is_delivered", "sum"),
            cancelled_orders=("is_canceled", "sum"),
            shipped_not_delivered_orders=("is_shipped", "sum"),
            pending_other_incomplete_orders=("is_pending_other", "sum"),
        )
        .sort_values("purchase_week_start")
        .reset_index(drop=True)
    )

    weekly["total_incomplete_orders"] = (
        weekly["shipped_not_delivered_orders"]
        + weekly["pending_other_incomplete_orders"]
    )
    weekly["weekly_cancellation_rate_pct"] = (
        weekly["cancelled_orders"] / weekly["weekly_order_count"] * 100.0
    ).round(4)
    weekly["weekly_delivered_share_pct"] = (
        weekly["delivered_orders"] / weekly["weekly_order_count"] * 100.0
    ).round(4)

    # Full steady-state Monday-to-Sunday weeks (2017-01-02 through 2018-08-26).
    weekly["is_mature_full_week"] = (
        weekly["purchase_week_start"] >= pd.Timestamp("2017-01-02").date()
    ) & (weekly["purchase_week_start"] <= pd.Timestamp("2018-08-20").date())
    return weekly


def format_kpi_report(
    full_kpis: dict[str, Any],
    cohort_kpis: dict[str, Any],
    weekly_df: pd.DataFrame,
) -> str:
    """Format calculated KPIs across both cohorts and weekly summaries."""
    lines: list[str] = [
        "=" * 78,
        "PHASE 3: BUSINESS KPI RESULTS (PYTHON + PANDAS)",
        "=" * 78,
        f"Reference Snapshot Date : {full_kpis['reference_snapshot_date']}",
        f"Full Dataset Range      : {full_kpis['cohort_start']} -> {full_kpis['cohort_end']}",
        f"Mature Cohort Range     : {REPORTING_COHORT_START} -> {REPORTING_COHORT_END}",
        "",
    ]

    for title, kpis in [
        ("1. FULL DATASET COHORT (All Snapshot Orders)", full_kpis),
        ("2. MATURE REPORTING COHORT (2017-01-01 to 2018-08-31)", cohort_kpis),
    ]:
        lines.extend(
            [
                "-" * 78,
                title,
                "-" * 78,
                f"1. Total distinct orders                : {kpis['total_distinct_orders']:,}",
                f"2. Cancelled distinct orders            : {kpis['cancelled_distinct_orders']:,}",
                f"3. Cancellation rate                    : {kpis['cancellation_rate_pct']:.4f}%",
                f"4. Delivered distinct orders            : {kpis['delivered_distinct_orders']:,}",
                f"5. Delivered share of total orders      : {kpis['delivered_share_pct']:.4f}%",
                f"6. Shipped but not delivered orders     : {kpis['shipped_not_delivered_orders']:,} "
                f"({kpis['shipped_not_delivered_share_pct']:.4f}%)",
                f"7. Pending & other incomplete orders    : {kpis['pending_and_other_incomplete_orders']:,} "
                f"({kpis['pending_and_other_incomplete_share_pct']:.4f}%) | Breakdown: {kpis['pending_and_other_breakdown']}",
                f"   Total all incomplete orders (6 + 7)  : {kpis['total_incomplete_orders']:,} "
                f"({kpis['total_incomplete_share_pct']:.4f}%)",
            ]
        )

        ots = kpis["order_to_ship_duration"]
        ots_deliv = kpis["order_to_ship_delivered_only"]
        std = kpis["ship_to_delivery_duration"]
        tot = kpis["total_order_to_delivery_duration"]
        lines.extend(
            [
                f"8. Avg order-to-ship duration           : {ots['mean_days']:.4f} days "
                f"(median={ots['median_days']:.4f}d, valid n={ots['valid_observations']:,}; "
                f"excluded missing={ots['missing_required_timestamps_in_eligible']:,}, "
                f"negative={ots['negative_durations_in_eligible']:,} "
                f"[all negative={ots['negative_durations_all_orders']:,}, "
                f"min={ots['negative_min_days']}d, median={ots['negative_median_hours']}h])",
                f"   (Delivered-only sensitivity check)   : {ots_deliv['mean_days']:.4f} days "
                f"(valid n={ots_deliv['valid_observations']:,})",
                f"9. Avg ship-to-delivery duration        : {std['mean_days']:.4f} days "
                f"(median={std['median_days']:.4f}d, valid n={std['valid_observations']:,}; "
                f"excluded missing={std['missing_required_timestamps_in_eligible']:,}, "
                f"negative={std['negative_durations_in_eligible']:,} "
                f"[min={std['negative_min_days']}d, median={std['negative_median_hours']}h])",
                f"10. Avg total order-to-delivery duration: {tot['mean_days']:.4f} days "
                f"(median={tot['median_days']:.4f}d, valid n={tot['valid_observations']:,}; "
                f"excluded missing={tot['missing_required_timestamps_in_eligible']:,}, "
                f"negative={tot['negative_durations_in_eligible']:,})",
                "",
            ]
        )

    mature_weeks = weekly_df.loc[weekly_df["is_mature_full_week"]]
    lines.extend(
        [
            "-" * 78,
            "11 & 12. WEEKLY ORDER COUNT & WEEKLY CANCELLATION RATE SUMMARY",
            "-" * 78,
            f"Total observed calendar weeks          : {len(weekly_df)} "
            f"(mature full weeks: {len(mature_weeks)})",
            f"Mature weeks avg weekly order count    : {mature_weeks['weekly_order_count'].mean():.2f}",
            f"Mature weeks min/max order count       : "
            f"{mature_weeks['weekly_order_count'].min():,} / {mature_weeks['weekly_order_count'].max():,}",
            f"Mature weeks avg cancellation rate     : "
            f"{mature_weeks['weekly_cancellation_rate_pct'].mean():.4f}%",
            f"Mature weeks min/max cancellation rate : "
            f"{mature_weeks['weekly_cancellation_rate_pct'].min():.4f}% / "
            f"{mature_weeks['weekly_cancellation_rate_pct'].max():.4f}%",
            "",
            "First 5 weeks:",
            weekly_df.head(5).to_string(index=False),
            "",
            "Last 8 weeks (shows post-cutoff Sep-Oct 2018 anomaly):",
            weekly_df.tail(8).to_string(index=False),
        ]
    )
    return "\n".join(lines)


def run_phase3_kpis(
    orders_path: Path = DEFAULT_ORDERS_PATH,
    weekly_out_path: Path = DEFAULT_WEEKLY_OUT_PATH,
    save_weekly_csv: bool = True,
) -> dict[str, Any]:
    """Load cleaned orders, compute all Phase 3 KPIs, and export weekly KPIs."""
    orders_df = load_cleaned_orders(orders_path)
    cohort_df = filter_reporting_cohort(orders_df)

    full_kpis = calculate_summary_kpis(orders_df)
    cohort_kpis = calculate_summary_kpis(cohort_df)
    weekly_df = calculate_weekly_kpis(orders_df)

    if save_weekly_csv:
        weekly_out_path.parent.mkdir(parents=True, exist_ok=True)
        weekly_df.to_csv(weekly_out_path, index=False)

    return {
        "full_kpis": full_kpis,
        "cohort_kpis": cohort_kpis,
        "weekly_df": weekly_df,
    }


def main() -> int:
    """CLI entry point for Phase 3 KPI calculations."""
    parser = argparse.ArgumentParser(
        description="Calculate Phase 3 business KPIs from cleaned orders."
    )
    parser.add_argument("--orders-path", type=Path, default=DEFAULT_ORDERS_PATH)
    parser.add_argument("--weekly-out-path", type=Path, default=DEFAULT_WEEKLY_OUT_PATH)
    args = parser.parse_args()

    results = run_phase3_kpis(
        orders_path=args.orders_path,
        weekly_out_path=args.weekly_out_path,
        save_weekly_csv=True,
    )
    print(
        format_kpi_report(
            results["full_kpis"], results["cohort_kpis"], results["weekly_df"]
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Phase 5: Exploratory Data Analysis using Pandas.

Computes grouped metrics, sample sizes, and comparisons across customer states,
product categories, Brazilian macro-regions, delivery durations, weekly trends,
fulfillment status proportions, and data quality impacts from cleaned datasets.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.kpi_calculations import (
    DEFAULT_ORDERS_PATH,
    DEFAULT_WEEKLY_OUT_PATH,
    PENDING_AND_OTHER_INCOMPLETE_STATUSES,
    load_cleaned_orders,
)

DEFAULT_ORDER_CATEGORY_PATH = (
    PROJECT_ROOT / "data" / "processed" / "order_category_analysis.csv"
)


def load_eda_inputs(
    orders_path: Path = DEFAULT_ORDERS_PATH,
    order_category_path: Path = DEFAULT_ORDER_CATEGORY_PATH,
    weekly_path: Path = DEFAULT_WEEKLY_OUT_PATH,
) -> dict[str, pd.DataFrame]:
    """Load the Phase 2 and Phase 3 processed datasets for EDA."""
    orders_df = load_cleaned_orders(orders_path)
    order_cat_df = pd.read_csv(order_category_path)
    weekly_df = pd.read_csv(weekly_path)
    return {
        "orders": orders_df,
        "order_category": order_cat_df,
        "weekly": weekly_df,
    }


def _aggregate_order_group(
    df: pd.DataFrame,
    group_cols: list[str],
) -> pd.DataFrame:
    """Aggregate distinct order counts, status rates, and clean durations."""
    work = df.copy()
    work["is_shipped_only"] = work["order_status"] == "shipped"
    work["is_pending_other"] = work["order_status"].isin(
        PENDING_AND_OTHER_INCOMPLETE_STATUSES
    )

    grouped = (
        work.groupby(group_cols, as_index=False)
        .agg(
            total_orders=("order_id", "nunique"),
            delivered_orders=("is_delivered", "sum"),
            cancelled_orders=("is_canceled", "sum"),
            shipped_not_delivered_orders=("is_shipped_only", "sum"),
            pending_other_incomplete_orders=("is_pending_other", "sum"),
            total_incomplete_orders=("is_incomplete", "sum"),
            ots_valid_n=("order_to_ship_days_clean", "count"),
            avg_order_to_ship_days=("order_to_ship_days_clean", "mean"),
            median_order_to_ship_days=("order_to_ship_days_clean", "median"),
            std_valid_n=("ship_to_delivery_days_clean", "count"),
            avg_ship_to_delivery_days=("ship_to_delivery_days_clean", "mean"),
            median_ship_to_delivery_days=("ship_to_delivery_days_clean", "median"),
            tot_valid_n=("total_delivery_days_clean", "count"),
            avg_total_delivery_days=("total_delivery_days_clean", "mean"),
            median_total_delivery_days=("total_delivery_days_clean", "median"),
        )
    )
    grouped["cancellation_rate_pct"] = (
        grouped["cancelled_orders"] / grouped["total_orders"] * 100.0
    ).round(4)
    grouped["fulfillment_rate_pct"] = (
        grouped["delivered_orders"] / grouped["total_orders"] * 100.0
    ).round(4)
    grouped["incomplete_rate_pct"] = (
        grouped["total_incomplete_orders"] / grouped["total_orders"] * 100.0
    ).round(4)

    for col in (
        "avg_order_to_ship_days",
        "median_order_to_ship_days",
        "avg_ship_to_delivery_days",
        "median_ship_to_delivery_days",
        "avg_total_delivery_days",
        "median_total_delivery_days",
    ):
        grouped[col] = grouped[col].round(4)
    return grouped


def analyze_by_state(
    orders_df: pd.DataFrame,
    min_orders_threshold: int = 500,
) -> dict[str, pd.DataFrame]:
    """Analyze cancellation and fulfillment rates across all 27 customer states."""
    all_states = (
        _aggregate_order_group(orders_df, ["customer_state", "customer_region"])
        .sort_values(
            ["cancellation_rate_pct", "total_orders"], ascending=[False, False]
        )
        .reset_index(drop=True)
    )
    high_volume_states = (
        all_states.loc[all_states["total_orders"] >= min_orders_threshold]
        .sort_values(
            ["cancellation_rate_pct", "total_orders"], ascending=[False, False]
        )
        .reset_index(drop=True)
    )
    return {
        "all_states": all_states,
        "high_volume_states": high_volume_states,
    }


def analyze_by_category(
    order_cat_df: pd.DataFrame,
    min_orders_100: int = 100,
    min_orders_500: int = 500,
) -> dict[str, pd.DataFrame]:
    """Analyze cancellation rates across product categories at order-category grain."""
    # Separate orders without item records so category metrics reflect true product categories.
    with_items = order_cat_df.loc[order_cat_df["has_item_records"] == True].copy()  # noqa: E712
    no_items = order_cat_df.loc[order_cat_df["has_item_records"] == False].copy()  # noqa: E712

    with_items["is_shipped_only"] = with_items["order_status"] == "shipped"
    with_items["is_pending_other"] = with_items["order_status"].isin(
        PENDING_AND_OTHER_INCOMPLETE_STATUSES
    )

    cat_all = (
        with_items.groupby("product_category_clean", as_index=False)
        .agg(
            distinct_orders=("order_id", "nunique"),
            delivered_orders=("is_delivered", "sum"),
            cancelled_orders=("is_canceled", "sum"),
            shipped_not_delivered_orders=("is_shipped_only", "sum"),
            pending_other_incomplete_orders=("is_pending_other", "sum"),
            total_incomplete_orders=("is_incomplete", "sum"),
            total_line_items=("category_item_count", "sum"),
            total_gross_value=("category_gross_value", "sum"),
            tot_valid_n=("total_delivery_days_clean", "count"),
            avg_total_delivery_days=("total_delivery_days_clean", "mean"),
        )
    )
    cat_all["cancellation_rate_pct"] = (
        cat_all["cancelled_orders"] / cat_all["distinct_orders"] * 100.0
    ).round(4)
    cat_all["fulfillment_rate_pct"] = (
        cat_all["delivered_orders"] / cat_all["distinct_orders"] * 100.0
    ).round(4)
    cat_all["avg_total_delivery_days"] = cat_all["avg_total_delivery_days"].round(4)
    cat_all["total_gross_value"] = cat_all["total_gross_value"].round(2)

    cat_all = cat_all.sort_values(
        ["cancellation_rate_pct", "distinct_orders"], ascending=[False, False]
    ).reset_index(drop=True)

    cat_min_100 = (
        cat_all.loc[cat_all["distinct_orders"] >= min_orders_100]
        .sort_values(
            ["cancellation_rate_pct", "distinct_orders"], ascending=[False, False]
        )
        .reset_index(drop=True)
    )
    cat_min_500 = (
        cat_all.loc[cat_all["distinct_orders"] >= min_orders_500]
        .sort_values(
            ["cancellation_rate_pct", "distinct_orders"], ascending=[False, False]
        )
        .reset_index(drop=True)
    )
    cat_by_cancel_volume = (
        cat_all.sort_values(
            ["cancelled_orders", "distinct_orders"], ascending=[False, False]
        )
        .reset_index(drop=True)
    )

    no_item_summary = pd.DataFrame(
        [
            {
                "distinct_orders": int(no_items["order_id"].nunique()),
                "delivered_orders": int(no_items["is_delivered"].sum()),
                "cancelled_orders": int(no_items["is_canceled"].sum()),
                "incomplete_orders": int(no_items["is_incomplete"].sum()),
                "cancellation_rate_pct": round(
                    float(no_items["is_canceled"].sum())
                    / max(1, int(no_items["order_id"].nunique()))
                    * 100.0,
                    4,
                ),
                "status_breakdown": {
                    str(k): int(v)
                    for k, v in no_items["order_status"].value_counts().items()
                },
            }
        ]
    )

    return {
        "all_categories": cat_all,
        "categories_min_100": cat_min_100,
        "categories_min_500": cat_min_500,
        "categories_by_cancel_volume": cat_by_cancel_volume,
        "no_item_orders_summary": no_item_summary,
    }


def analyze_by_region(orders_df: pd.DataFrame) -> pd.DataFrame:
    """Compare order volume, rates, and separate durations across 5 regions."""
    total_orders = int(orders_df["order_id"].nunique())
    regions = _aggregate_order_group(orders_df, ["customer_region"])
    regions["order_share_pct"] = (
        regions["total_orders"] / total_orders * 100.0
    ).round(4)
    return regions.sort_values("total_orders", ascending=False).reset_index(drop=True)


def analyze_weekly_and_monthly_trends(
    weekly_df: pd.DataFrame,
    orders_df: pd.DataFrame,
) -> dict[str, Any]:
    """Summarize weekly dynamics across mature weeks vs. beta and tail periods."""
    mature = weekly_df.loc[weekly_df["is_mature_full_week"] == True].copy()  # noqa: E712
    early_2016 = weekly_df.loc[
        weekly_df["purchase_week_start"] < "2017-01-02"
    ].copy()
    tail_2018 = weekly_df.loc[
        weekly_df["purchase_week_start"] > "2018-08-20"
    ].copy()

    monthly = (
        orders_df.groupby("purchase_year_month", as_index=False)
        .agg(
            total_orders=("order_id", "nunique"),
            delivered_orders=("is_delivered", "sum"),
            cancelled_orders=("is_canceled", "sum"),
            incomplete_orders=("is_incomplete", "sum"),
            avg_total_delivery_days=("total_delivery_days_clean", "mean"),
        )
        .sort_values("purchase_year_month")
        .reset_index(drop=True)
    )
    monthly["cancellation_rate_pct"] = (
        monthly["cancelled_orders"] / monthly["total_orders"] * 100.0
    ).round(4)
    monthly["fulfillment_rate_pct"] = (
        monthly["delivered_orders"] / monthly["total_orders"] * 100.0
    ).round(4)
    monthly["avg_total_delivery_days"] = monthly["avg_total_delivery_days"].round(4)

    peak_order_week = mature.sort_values(
        "weekly_order_count", ascending=False
    ).iloc[0]
    lowest_mature_week = mature.sort_values(
        "weekly_order_count", ascending=True
    ).iloc[0]
    top_cancel_weeks_mature = mature.sort_values(
        ["weekly_cancellation_rate_pct", "cancelled_orders"],
        ascending=[False, False],
    ).head(5)

    # Compare 2017 vs 2018 mature weeks
    mature["year"] = mature["purchase_week_start"].str.slice(0, 4)
    yearly_weekly_avg = (
        mature.groupby("year", as_index=False)
        .agg(
            weeks_count=("purchase_week_start", "count"),
            total_orders=("weekly_order_count", "sum"),
            total_cancelled=("cancelled_orders", "sum"),
            avg_weekly_orders=("weekly_order_count", "mean"),
            avg_weekly_cancel_rate_pct=("weekly_cancellation_rate_pct", "mean"),
        )
    )
    yearly_weekly_avg["overall_cancel_rate_pct"] = (
        yearly_weekly_avg["total_cancelled"]
        / yearly_weekly_avg["total_orders"]
        * 100.0
    ).round(4)
    yearly_weekly_avg["avg_weekly_orders"] = yearly_weekly_avg[
        "avg_weekly_orders"
    ].round(2)
    yearly_weekly_avg["avg_weekly_cancel_rate_pct"] = yearly_weekly_avg[
        "avg_weekly_cancel_rate_pct"
    ].round(4)

    return {
        "mature_weeks_count": int(len(mature)),
        "early_2016_weeks_count": int(len(early_2016)),
        "early_2016_orders": int(early_2016["weekly_order_count"].sum()),
        "early_2016_cancelled": int(early_2016["cancelled_orders"].sum()),
        "tail_2018_weeks_count": int(len(tail_2018)),
        "tail_2018_orders": int(tail_2018["weekly_order_count"].sum()),
        "tail_2018_cancelled": int(tail_2018["cancelled_orders"].sum()),
        "peak_order_week": peak_order_week.to_dict(),
        "lowest_mature_week": lowest_mature_week.to_dict(),
        "top_cancel_weeks_mature": top_cancel_weeks_mature,
        "yearly_weekly_avg": yearly_weekly_avg,
        "monthly": monthly,
    }


def analyze_status_proportions(orders_df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Compute exact proportions across raw statuses and high-level buckets."""
    total_orders = int(orders_df["order_id"].nunique())

    raw_status = (
        orders_df.groupby(["order_status", "status_group"], as_index=False)
        .agg(distinct_orders=("order_id", "nunique"))
        .sort_values("distinct_orders", ascending=False)
        .reset_index(drop=True)
    )
    raw_status["share_pct"] = (
        raw_status["distinct_orders"] / total_orders * 100.0
    ).round(4)

    def _bucket(status: str) -> str:
        if status == "delivered":
            return "Delivered"
        if status == "canceled":
            return "Cancelled"
        if status == "shipped":
            return "Shipped (Not Delivered)"
        return "Pending & Other Incomplete"

    work = orders_df.copy()
    work["status_bucket"] = work["order_status"].map(_bucket)
    bucket_df = (
        work.groupby("status_bucket", as_index=False)
        .agg(distinct_orders=("order_id", "nunique"))
        .sort_values("distinct_orders", ascending=False)
        .reset_index(drop=True)
    )
    bucket_df["share_pct"] = (
        bucket_df["distinct_orders"] / total_orders * 100.0
    ).round(4)

    return {"raw_status": raw_status, "buckets": bucket_df}


def analyze_data_quality_impacts(
    orders_df: pd.DataFrame,
    order_cat_df: pd.DataFrame,
) -> dict[str, Any]:
    """Quantify data quality issues affecting KPIs and subgroup analyses."""
    total_orders = int(orders_df["order_id"].nunique())
    cancelled_total = int(orders_df["is_canceled"].sum())
    no_item_orders = orders_df.loc[~orders_df["has_item_records"]]
    no_item_cancelled = int(no_item_orders["is_canceled"].sum())

    post_aug = orders_df.loc[
        orders_df["order_purchase_timestamp"] > "2018-08-31 23:59:59"
    ]
    pre_2017 = orders_df.loc[
        orders_df["order_purchase_timestamp"] < "2017-01-01 00:00:00"
    ]

    with_items_cat = order_cat_df.loc[order_cat_df["has_item_records"] == True]  # noqa: E712

    return {
        "total_orders": total_orders,
        "orders_with_any_date_issue": int(orders_df["has_date_sequence_issue"].sum()),
        "carrier_before_purchase": int(orders_df["flag_carrier_before_purchase"].sum()),
        "carrier_before_approved": int(orders_df["flag_carrier_before_approved"].sum()),
        "customer_before_carrier": int(orders_df["flag_customer_before_carrier"].sum()),
        "delivered_missing_dates": int(orders_df["flag_delivered_missing_dates"].sum()),
        "canceled_with_delivery_date": int(
            orders_df["flag_non_delivered_with_delivery_date"].sum()
        ),
        "missing_carrier_date_all": int(
            orders_df["order_delivered_carrier_date"].isna().sum()
        ),
        "missing_customer_date_all": int(
            orders_df["order_delivered_customer_date"].isna().sum()
        ),
        "orders_without_items": int(len(no_item_orders)),
        "canceled_without_items": no_item_cancelled,
        "pct_of_all_canceled_without_items": round(
            no_item_cancelled / cancelled_total * 100.0, 2
        ),
        "canceled_with_items": cancelled_total - no_item_cancelled,
        "multi_item_orders": int(orders_df["is_multi_item_order"].sum()),
        "multi_category_orders": int(orders_df["is_multi_category_order"].sum()),
        "order_category_rows_with_items": int(len(with_items_cat)),
        "distinct_orders_with_items": int(with_items_cat["order_id"].nunique()),
        "pre_2017_orders": int(len(pre_2017)),
        "pre_2017_canceled": int(pre_2017["is_canceled"].sum()),
        "post_aug_2018_orders": int(len(post_aug)),
        "post_aug_2018_canceled": int(post_aug["is_canceled"].sum()),
        "post_aug_2018_delivered": int(post_aug["is_delivered"].sum()),
    }


def run_phase5_eda(
    orders_path: Path = DEFAULT_ORDERS_PATH,
    order_category_path: Path = DEFAULT_ORDER_CATEGORY_PATH,
    weekly_path: Path = DEFAULT_WEEKLY_OUT_PATH,
    verbose: bool = True,
) -> dict[str, Any]:
    """Run all Phase 5 exploratory analyses and optionally print results."""
    inputs = load_eda_inputs(orders_path, order_category_path, weekly_path)
    orders_df = inputs["orders"]
    order_cat_df = inputs["order_category"]
    weekly_df = inputs["weekly"]

    state_res = analyze_by_state(orders_df)
    cat_res = analyze_by_category(order_cat_df)
    region_df = analyze_by_region(orders_df)
    trend_res = analyze_weekly_and_monthly_trends(weekly_df, orders_df)
    status_res = analyze_status_proportions(orders_df)
    dq_res = analyze_data_quality_impacts(orders_df, order_cat_df)

    if verbose:
        print("=" * 78)
        print("PHASE 5: EXPLORATORY DATA ANALYSIS (PANDAS)")
        print("=" * 78)

        print("\n--- 1. CUSTOMER STATES BY CANCELLATION RATE (ALL 27 STATES) ---")
        print(
            state_res["all_states"][
                [
                    "customer_state",
                    "customer_region",
                    "total_orders",
                    "cancelled_orders",
                    "cancellation_rate_pct",
                    "fulfillment_rate_pct",
                ]
            ].to_string(index=False)
        )
        print("\n--- 1B. HIGH-VOLUME STATES (>= 500 ORDERS) BY CANCELLATION RATE ---")
        print(
            state_res["high_volume_states"][
                [
                    "customer_state",
                    "customer_region",
                    "total_orders",
                    "cancelled_orders",
                    "cancellation_rate_pct",
                    "fulfillment_rate_pct",
                ]
            ].head(10).to_string(index=False)
        )

        print("\n--- 2. PRODUCT CATEGORIES BY CANCELLATION RATE ---")
        print("Orders without item records:")
        print(cat_res["no_item_orders_summary"].to_string(index=False))
        print("\nTop 10 categories overall (including small sample sizes):")
        print(
            cat_res["all_categories"][
                [
                    "product_category_clean",
                    "distinct_orders",
                    "cancelled_orders",
                    "cancellation_rate_pct",
                    "fulfillment_rate_pct",
                ]
            ].head(10).to_string(index=False)
        )
        print("\nTop 10 categories with >= 100 distinct orders:")
        print(
            cat_res["categories_min_100"][
                [
                    "product_category_clean",
                    "distinct_orders",
                    "cancelled_orders",
                    "cancellation_rate_pct",
                    "fulfillment_rate_pct",
                ]
            ].head(10).to_string(index=False)
        )
        print("\nTop 10 categories with >= 500 distinct orders:")
        print(
            cat_res["categories_min_500"][
                [
                    "product_category_clean",
                    "distinct_orders",
                    "cancelled_orders",
                    "cancellation_rate_pct",
                    "fulfillment_rate_pct",
                ]
            ].head(10).to_string(index=False)
        )
        print("\nTop 10 categories by cancelled order volume:")
        print(
            cat_res["categories_by_cancel_volume"][
                [
                    "product_category_clean",
                    "distinct_orders",
                    "cancelled_orders",
                    "cancellation_rate_pct",
                ]
            ].head(10).to_string(index=False)
        )

        print("\n--- 3, 4, 5. REGIONAL VOLUME, CANCELLATION & DURATION PERFORMANCE ---")
        print(
            region_df[
                [
                    "customer_region",
                    "total_orders",
                    "order_share_pct",
                    "fulfillment_rate_pct",
                    "cancellation_rate_pct",
                    "ots_valid_n",
                    "avg_order_to_ship_days",
                    "std_valid_n",
                    "avg_ship_to_delivery_days",
                    "tot_valid_n",
                    "avg_total_delivery_days",
                ]
            ].to_string(index=False)
        )

        print("\n--- 6. WEEKLY & MONTHLY TRENDS ---")
        print("Mature weeks by year:")
        print(trend_res["yearly_weekly_avg"].to_string(index=False))
        print("Peak order week:", trend_res["peak_order_week"])
        print("Lowest mature order week:", trend_res["lowest_mature_week"])
        print("Top 5 mature weeks by cancellation rate:")
        print(trend_res["top_cancel_weeks_mature"].to_string(index=False))
        print("\nMonthly summary:")
        print(trend_res["monthly"].to_string(index=False))

        print("\n--- 7. STATUS PROPORTIONS ---")
        print(status_res["buckets"].to_string(index=False))
        print("\nAll 8 raw statuses:")
        print(status_res["raw_status"].to_string(index=False))

        print("\n--- 8. DATA QUALITY IMPACT METRICS ---")
        for k, v in dq_res.items():
            print(f"  - {k}: {v}")

    return {
        "states": state_res,
        "categories": cat_res,
        "regions": region_df,
        "trends": trend_res,
        "statuses": status_res,
        "data_quality": dq_res,
    }


def main() -> int:
    """CLI entry point for Phase 5 exploratory data analysis."""
    parser = argparse.ArgumentParser(description="Run Phase 5 Pandas EDA.")
    parser.add_argument("--orders-path", type=Path, default=DEFAULT_ORDERS_PATH)
    parser.add_argument(
        "--order-category-path", type=Path, default=DEFAULT_ORDER_CATEGORY_PATH
    )
    parser.add_argument("--weekly-path", type=Path, default=DEFAULT_WEEKLY_OUT_PATH)
    args = parser.parse_args()

    run_phase5_eda(
        orders_path=args.orders_path,
        order_category_path=args.order_category_path,
        weekly_path=args.weekly_path,
        verbose=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

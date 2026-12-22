"""Additional Matplotlib chart helpers for the Phase 7 Streamlit dashboard.

Extends ``scripts/visualizations.py`` using the same clean white-background,
navy-blue, and orange corporate palette without duplicating styling code.
"""

from __future__ import annotations

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter
import pandas as pd

from scripts.visualizations import (
    NAVY,
    SLATE,
    STEEL,
    _apply_clean_axes,
    _empty_chart,
    _plot_duration_histogram,
)

ORANGE = "#EA580C"
ORANGE_LIGHT = "#FB923C"


def plot_state_orders(
    state_df: pd.DataFrame,
    top_n: int = 12,
) -> Figure:
    """Horizontal bar chart of top customer states by distinct orders."""
    if state_df.empty:
        return _empty_chart("Top Customer States by Order Volume", "No state data for current filters.")

    df = (
        state_df.sort_values("total_orders", ascending=False)
        .head(top_n)
        .sort_values("total_orders", ascending=True)
        .reset_index(drop=True)
    )
    total_all = int(state_df["total_orders"].sum())

    fig, ax = plt.subplots(figsize=(9.0, max(4.5, 0.38 * len(df) + 1.5)))
    bars = ax.barh(df["customer_state"], df["total_orders"], color=NAVY, height=0.66)
    _apply_clean_axes(ax, grid_axis="x")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.set_xlim(0, df["total_orders"].max() * 1.25)
    ax.set_title(
        f"Top {len(df)} Customer States by Distinct Order Volume",
        fontsize=12.5,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Distinct Orders (count)", fontsize=10)
    ax.set_ylabel("Customer State (UF)", fontsize=10)

    for bar, (_, row) in zip(bars, df.iterrows()):
        share = (row["total_orders"] / total_all * 100.0) if total_all else 0.0
        ax.text(
            bar.get_width() + df["total_orders"].max() * 0.015,
            bar.get_y() + bar.get_height() / 2.0,
            f"{int(row['total_orders']):,} ({share:.1f}%)",
            va="center",
            ha="left",
            fontsize=8.8,
            color="#0F172A",
        )

    fig.tight_layout()
    return fig


def plot_state_cancellation_rates(
    state_df: pd.DataFrame,
    min_orders: int = 500,
    top_n: int = 12,
) -> Figure:
    """Horizontal bar chart of cancellation rate (%) by state above min_orders."""
    filtered = state_df.loc[state_df["total_orders"] >= min_orders].copy()
    if filtered.empty:
        return _empty_chart(
            f"Cancellation Rate by State (Min. {min_orders:,} Orders)",
            "No states meet the selected minimum order threshold.",
        )

    total_orders = int(state_df["total_orders"].sum())
    total_cancelled = int(state_df["cancelled_orders"].sum())
    overall_rate = (total_cancelled / total_orders * 100.0) if total_orders else 0.0

    df = (
        filtered.sort_values(
            ["cancellation_rate_pct", "total_orders"], ascending=[False, False]
        )
        .head(top_n)
        .sort_values("cancellation_rate_pct", ascending=True)
        .reset_index(drop=True)
    )

    fig, ax = plt.subplots(figsize=(9.0, max(4.5, 0.38 * len(df) + 1.5)))
    colors = [ORANGE if r > overall_rate else STEEL for r in df["cancellation_rate_pct"]]
    bars = ax.barh(df["customer_state"], df["cancellation_rate_pct"], color=colors, height=0.66)
    ax.axvline(
        overall_rate,
        color=NAVY,
        linestyle="--",
        linewidth=1.3,
        label=f"Filtered Overall Rate: {overall_rate:.2f}%",
    )
    _apply_clean_axes(ax, grid_axis="x")

    max_rate = max(df["cancellation_rate_pct"].max(), overall_rate, 0.1)
    ax.set_xlim(0, max_rate * 1.32)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.2f}%"))
    ax.set_title(
        f"Cancellation Rate by State (Min. {min_orders:,} Orders)",
        fontsize=12.5,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Cancellation Rate (%)", fontsize=10)
    ax.set_ylabel("Customer State (UF)", fontsize=10)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    for bar, (_, row) in zip(bars, df.iterrows()):
        ax.text(
            bar.get_width() + max_rate * 0.015,
            bar.get_y() + bar.get_height() / 2.0,
            f"{row['cancellation_rate_pct']:.2f}% ({int(row['cancelled_orders'])}/{int(row['total_orders']):,})",
            va="center",
            ha="left",
            fontsize=8.6,
            color="#0F172A",
        )

    fig.tight_layout()
    return fig


def plot_state_delivery_performance(
    state_df: pd.DataFrame,
    min_orders: int = 500,
    top_n: int = 12,
) -> Figure:
    """Stacked horizontal bar chart of order-to-ship and ship-to-delivery days by state."""
    filtered = state_df.loc[
        (state_df["total_orders"] >= min_orders)
        & state_df["avg_order_to_ship_days"].notna()
        & state_df["avg_ship_to_delivery_days"].notna()
    ].copy()
    if filtered.empty:
        return _empty_chart(
            "Delivery Duration Breakdown by State",
            "No state delivery duration data matches current filters.",
        )

    filtered["combined_stage_days"] = (
        filtered["avg_order_to_ship_days"] + filtered["avg_ship_to_delivery_days"]
    )
    df = (
        filtered.sort_values("avg_total_delivery_days", ascending=False)
        .head(top_n)
        .sort_values("avg_total_delivery_days", ascending=True)
        .reset_index(drop=True)
    )

    fig, ax = plt.subplots(figsize=(10.5, max(4.6, 0.4 * len(df) + 1.6)))
    ax.barh(
        df["customer_state"],
        df["avg_order_to_ship_days"],
        color=NAVY,
        height=0.64,
        label="Avg Order-to-Ship (days)",
    )
    ax.barh(
        df["customer_state"],
        df["avg_ship_to_delivery_days"],
        left=df["avg_order_to_ship_days"],
        color=ORANGE,
        height=0.64,
        label="Avg Ship-to-Delivery (days)",
    )
    _apply_clean_axes(ax, grid_axis="x")

    max_x = max(df["combined_stage_days"].max(), df["avg_total_delivery_days"].max(), 1.0)
    ax.set_xlim(0, max_x * 1.24)
    ax.set_title(
        f"Slowest Delivery Performance by State (Min. {min_orders:,} Orders)",
        fontsize=12.5,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Average Duration (days)", fontsize=10)
    ax.set_ylabel("Customer State (UF)", fontsize=10)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    for idx, row in df.iterrows():
        x_pos = row["combined_stage_days"] + max_x * 0.015
        ax.text(
            x_pos,
            idx,
            f"{row['avg_total_delivery_days']:.2f}d total (n={int(row['tot_valid_n']):,})",
            va="center",
            ha="left",
            fontsize=8.5,
            color="#0F172A",
        )

    fig.tight_layout()
    return fig


def plot_category_order_counts(
    cat_df: pd.DataFrame,
    top_n: int = 15,
) -> Figure:
    """Horizontal bar chart of top product categories by distinct order count."""
    if cat_df.empty:
        return _empty_chart("Top Product Categories by Order Count", "No category data available.")

    df = (
        cat_df.sort_values("distinct_orders", ascending=False)
        .head(top_n)
        .sort_values("distinct_orders", ascending=True)
        .reset_index(drop=True)
    )

    fig, ax = plt.subplots(figsize=(10.0, max(5.0, 0.4 * len(df) + 1.6)))
    bars = ax.barh(df["product_category_clean"], df["distinct_orders"], color=NAVY, height=0.66)
    _apply_clean_axes(ax, grid_axis="x")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.set_xlim(0, df["distinct_orders"].max() * 1.22)
    ax.set_title(
        f"Top {len(df)} Product Categories by Distinct Orders",
        fontsize=12.5,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Distinct Orders (count)", fontsize=10)
    ax.set_ylabel("Product Category", fontsize=10)

    for bar, (_, row) in zip(bars, df.iterrows()):
        ax.text(
            bar.get_width() + df["distinct_orders"].max() * 0.015,
            bar.get_y() + bar.get_height() / 2.0,
            f"{int(row['distinct_orders']):,} orders",
            va="center",
            ha="left",
            fontsize=8.6,
            color="#0F172A",
        )

    fig.tight_layout()
    return fig


def plot_weekly_fulfillment_rate(
    weekly_df: pd.DataFrame,
    mature_only: bool = True,
) -> Figure:
    """Line chart of weekly delivered share / fulfillment rate (%) over time."""
    if weekly_df.empty:
        return _empty_chart("Weekly Fulfillment Rate Trend", "No weekly data available.")

    df = weekly_df.copy()
    df["week_dt"] = pd.to_datetime(df["purchase_week_start"])
    if mature_only and "is_mature_full_week" in df.columns:
        plot_df = df.loc[df["is_mature_full_week"] == True].sort_values("week_dt")  # noqa: E712
        note = "Scope: Mature full weeks (2017-01-02 to 2018-08-20)."
    else:
        plot_df = df.sort_values("week_dt")
        note = f"Scope: All {len(plot_df)} observed weeks."

    if plot_df.empty:
        return _empty_chart("Weekly Fulfillment Rate Trend", "No mature weeks in selected range.")

    weighted_fulfillment = (
        plot_df["delivered_orders"].sum() / plot_df["weekly_order_count"].sum() * 100.0
    )

    fig, ax = plt.subplots(figsize=(11.0, 4.8))
    ax.plot(
        plot_df["week_dt"],
        plot_df["weekly_delivered_share_pct"],
        color=NAVY,
        linewidth=2.0,
        marker="o",
        markersize=3.4,
        label="Weekly Fulfillment Rate (%)",
    )
    ax.axhline(
        weighted_fulfillment,
        color=ORANGE,
        linestyle="--",
        linewidth=1.5,
        label=f"Weighted Average: {weighted_fulfillment:.2f}%",
    )
    _apply_clean_axes(ax, grid_axis="y")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.1f}%"))
    min_y = max(0.0, min(plot_df["weekly_delivered_share_pct"].min() - 3.0, 85.0))
    ax.set_ylim(min_y, 101.5)
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    ax.set_title("Weekly Order Fulfillment Rate Trend (% Delivered)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Order Purchase Week (Monday Start)", fontsize=10)
    ax.set_ylabel("Fulfillment Rate (% Delivered)", fontsize=10)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1")
    fig.text(0.01, 0.01, note, fontsize=8.3, color=SLATE)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return fig


def plot_total_delivery_histogram(orders_df: pd.DataFrame) -> Figure:
    """Histogram of clean total order-to-delivery duration (days)."""
    return _plot_duration_histogram(
        series=orders_df["total_delivery_days_clean"],
        title="Total Order-to-Delivery Duration Distribution",
        xlabel="Total Delivery Duration (days from purchase to customer delivery)",
        color=ORANGE,
        display_max_days=55.0,
        bin_width_days=2.0,
        exclusion_note="Restricted to delivered orders with valid non-negative timestamps.",
        save_path=None,
    )

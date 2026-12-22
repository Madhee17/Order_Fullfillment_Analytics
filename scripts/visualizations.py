"""Phase 6: Reusable Matplotlib Data Visualization Functions.

Generates publication-ready charts from the cleaned Olist fulfillment datasets
and saves PNG figures into ``reports/figures/``. Every chart function accepts a
DataFrame, returns a ``matplotlib.figure.Figure`` object for reuse in scripts,
notebooks, or Streamlit dashboards, labels axes with units, handles missing
values safely, and separates order counts from cancellation rates.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

# Ensure Matplotlib uses a writable config/cache directory in restricted environments.
if "MPLCONFIGDIR" not in os.environ:
    _mpl_cache = Path(tempfile.gettempdir()) / "olist_mpl_config"
    _mpl_cache.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(_mpl_cache)

import matplotlib
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.exploratory_analysis import (
    DEFAULT_ORDER_CATEGORY_PATH,
    analyze_by_category,
    analyze_by_region,
    analyze_status_proportions,
    load_eda_inputs,
)
from scripts.kpi_calculations import DEFAULT_ORDERS_PATH, DEFAULT_WEEKLY_OUT_PATH

DEFAULT_FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

# Consistent color palette across all charts
NAVY = "#1F4E78"
STEEL = "#2E75B6"
TEAL = "#0F766E"
AMBER = "#D97706"
CRIMSON = "#C0392B"
EMERALD = "#15803D"
SLATE = "#64748B"
LIGHT_GRAY = "#CBD5E1"


def _apply_clean_axes(ax: plt.Axes, grid_axis: str = "y") -> None:
    """Apply clean corporate styling: remove top/right spines and add subtle grid."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#94A3B8")
    ax.spines["bottom"].set_color("#94A3B8")
    if grid_axis in ("x", "y", "both"):
        ax.grid(axis=grid_axis, linestyle="--", alpha=0.4, color="#CBD5E1")
        ax.set_axisbelow(True)


def _save_if_requested(fig: Figure, save_path: Path | None, dpi: int = 300) -> None:
    """Save figure to disk when ``save_path`` is provided."""
    if save_path is not None:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_path, dpi=dpi, bbox_inches="tight", facecolor="white")


def _empty_chart(title: str, message: str, save_path: Path | None = None) -> Figure:
    """Return a clean placeholder figure when input data has zero valid rows."""
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.text(0.5, 0.5, message, ha="center", va="center", fontsize=11, color=SLATE)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    ax.axis("off")
    _save_if_requested(fig, save_path)
    return fig


def plot_orders_by_region(
    region_df: pd.DataFrame,
    save_path: Path | None = None,
) -> Figure:
    """1. Bar chart of total distinct orders by customer region."""
    if region_df.empty:
        return _empty_chart("Total Distinct Orders by Customer Region", "No regional data available.", save_path)

    df = region_df.sort_values("total_orders", ascending=False).reset_index(drop=True)
    total_orders = int(df["total_orders"].sum())

    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    bars = ax.bar(df["customer_region"], df["total_orders"], color=NAVY, width=0.58)
    _apply_clean_axes(ax, grid_axis="y")

    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.set_ylim(0, df["total_orders"].max() * 1.18)
    ax.set_title(
        f"Total Distinct Orders by Customer Region (n = {total_orders:,})",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Customer Region (Brazil Macro-Region)", fontsize=10.5, labelpad=8)
    ax.set_ylabel("Distinct Orders (count)", fontsize=10.5, labelpad=8)

    for bar, (_, row) in zip(bars, df.iterrows()):
        share = (row["total_orders"] / total_orders * 100.0) if total_orders else 0.0
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + df["total_orders"].max() * 0.02,
            f"{int(row['total_orders']):,}\n({share:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
            color="#1E293B",
        )

    fig.tight_layout()
    _save_if_requested(fig, save_path)
    return fig


def plot_cancellation_rate_by_region(
    region_df: pd.DataFrame,
    save_path: Path | None = None,
) -> Figure:
    """2. Bar chart of cancellation rate (%) by customer region."""
    if region_df.empty or region_df["total_orders"].sum() == 0:
        return _empty_chart("Cancellation Rate by Customer Region", "No regional data available.", save_path)

    df = region_df.sort_values("cancellation_rate_pct", ascending=False).reset_index(drop=True)
    total_orders = int(df["total_orders"].sum())
    total_cancelled = int(df["cancelled_orders"].sum())
    overall_rate = total_cancelled / total_orders * 100.0

    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    colors = [CRIMSON if r > overall_rate else STEEL for r in df["cancellation_rate_pct"]]
    bars = ax.bar(df["customer_region"], df["cancellation_rate_pct"], color=colors, width=0.58)
    _apply_clean_axes(ax, grid_axis="y")

    ax.axhline(
        overall_rate,
        color=SLATE,
        linestyle="--",
        linewidth=1.3,
        label=f"Overall Rate: {overall_rate:.4f}% ({total_cancelled:,} / {total_orders:,})",
    )
    max_rate = max(df["cancellation_rate_pct"].max(), overall_rate, 0.1)
    ax.set_ylim(0, max_rate * 1.25)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.2f}%"))
    ax.set_title(
        "Order Cancellation Rate by Customer Region (with Cancelled / Total Counts)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Customer Region (Brazil Macro-Region)", fontsize=10.5, labelpad=8)
    ax.set_ylabel("Cancellation Rate (% of Distinct Orders)", fontsize=10.5, labelpad=8)
    ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    for bar, (_, row) in zip(bars, df.iterrows()):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + max_rate * 0.025,
            f"{row['cancellation_rate_pct']:.2f}%\n({int(row['cancelled_orders']):,}/{int(row['total_orders']):,})",
            ha="center",
            va="bottom",
            fontsize=9,
            color="#1E293B",
        )

    fig.tight_layout()
    _save_if_requested(fig, save_path)
    return fig


def plot_cancellation_rate_by_category(
    cat_df: pd.DataFrame,
    min_orders: int = 500,
    top_n: int = 15,
    save_path: Path | None = None,
) -> Figure:
    """3. Horizontal bar chart of cancellation rate (%) by product category."""
    filtered = cat_df.loc[cat_df["distinct_orders"] >= min_orders].copy()
    if filtered.empty:
        return _empty_chart(
            f"Top {top_n} Product Categories by Cancellation Rate (Min. {min_orders} Orders)",
            "No product categories meet the selected order-volume threshold.",
            save_path,
        )

    top_df = (
        filtered.sort_values(
            ["cancellation_rate_pct", "distinct_orders"], ascending=[False, False]
        )
        .head(top_n)
        .sort_values("cancellation_rate_pct", ascending=True)
        .reset_index(drop=True)
    )

    fig, ax = plt.subplots(figsize=(10.5, max(5.2, 0.44 * len(top_df) + 1.8)))
    bars = ax.barh(top_df["product_category_clean"], top_df["cancellation_rate_pct"], color=CRIMSON, height=0.68)
    _apply_clean_axes(ax, grid_axis="x")

    max_rate = max(top_df["cancellation_rate_pct"].max(), 0.1)
    ax.set_xlim(0, max_rate * 1.28)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.2f}%"))
    ax.set_title(
        f"Top {len(top_df)} Product Categories by Cancellation Rate (Min. {min_orders:,} Distinct Orders)",
        fontsize=12.5,
        fontweight="bold",
        pad=16,
    )
    ax.set_xlabel("Cancellation Rate (% of Distinct Orders in Category)", fontsize=10.5, labelpad=8)
    ax.set_ylabel("Product Category", fontsize=10.5, labelpad=8)

    for bar, (_, row) in zip(bars, top_df.iterrows()):
        ax.text(
            bar.get_width() + max_rate * 0.015,
            bar.get_y() + bar.get_height() / 2.0,
            f"{row['cancellation_rate_pct']:.2f}%  ({int(row['cancelled_orders']):,} / {int(row['distinct_orders']):,})",
            va="center",
            ha="left",
            fontsize=8.8,
            color="#1E293B",
        )

    fig.text(
        0.01,
        0.01,
        "Note: Excludes categories with <500 orders and 164 cancelled orders lacking item records ('no_item_records') to avoid small-denominator distortion.",
        fontsize=8.3,
        color=SLATE,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    _save_if_requested(fig, save_path)
    return fig


def plot_weekly_order_trends(
    weekly_df: pd.DataFrame,
    save_path: Path | None = None,
) -> Figure:
    """4. Line chart of weekly distinct order volume over time."""
    if weekly_df.empty:
        return _empty_chart("Weekly Order Volume Trend", "No weekly trend data available.", save_path)

    df = weekly_df.copy()
    df["week_dt"] = pd.to_datetime(df["purchase_week_start"])
    df = df.sort_values("week_dt").reset_index(drop=True)

    mature = df.loc[df["is_mature_full_week"] == True]  # noqa: E712
    boundary = df.loc[df["is_mature_full_week"] == False]  # noqa: E712

    fig, ax = plt.subplots(figsize=(11.5, 5.5))
    if not mature.empty:
        ax.plot(
            mature["week_dt"],
            mature["weekly_order_count"],
            color=NAVY,
            linewidth=2.2,
            marker="o",
            markersize=3.2,
            label=f"Mature Full Weeks (n={len(mature)}, 2017-01 to 2018-08)",
        )
    if not boundary.empty:
        ax.scatter(
            boundary["week_dt"],
            boundary["weekly_order_count"],
            color=AMBER,
            s=28,
            zorder=4,
            label=f"Beta / Post-Cutoff Partial Weeks (n={len(boundary)})",
        )

    _apply_clean_axes(ax, grid_axis="y")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")

    peak_idx = df["weekly_order_count"].idxmax()
    peak_row = df.loc[peak_idx]
    ax.annotate(
        f"Peak: {int(peak_row['weekly_order_count']):,} orders\n(Week of {peak_row['purchase_week_start']})",
        xy=(peak_row["week_dt"], peak_row["weekly_order_count"]),
        xytext=(-110, -25),
        textcoords="offset points",
        fontsize=9,
        fontweight="bold",
        color="#1E293B",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#FEF3C7", edgecolor=AMBER),
        arrowprops=dict(arrowstyle="->", color=AMBER, lw=1.3),
    )

    ax.set_ylim(0, df["weekly_order_count"].max() * 1.15)
    ax.set_title(
        f"Weekly Order Volume Trend ({int(df['weekly_order_count'].sum()):,} Total Distinct Orders across {len(df)} Weeks)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Order Purchase Week (Monday Start)", fontsize=10.5, labelpad=8)
    ax.set_ylabel("Distinct Orders per Week (count)", fontsize=10.5, labelpad=8)
    ax.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    fig.tight_layout()
    _save_if_requested(fig, save_path)
    return fig


def plot_weekly_cancellation_trends(
    weekly_df: pd.DataFrame,
    mature_only: bool = True,
    save_path: Path | None = None,
) -> Figure:
    """5. Line chart of weekly cancellation rate (%) over time."""
    if weekly_df.empty:
        return _empty_chart("Weekly Cancellation Rate Trend", "No weekly trend data available.", save_path)

    df = weekly_df.copy()
    df["week_dt"] = pd.to_datetime(df["purchase_week_start"])
    if mature_only and "is_mature_full_week" in df.columns:
        plot_df = df.loc[df["is_mature_full_week"] == True].sort_values("week_dt")  # noqa: E712
        cohort_note = (
            "Scope: 86 mature full weeks (2017-01-02 to 2018-08-20). "
            "Excludes sparse 2016 beta and Sep-Oct 2018 cutoff weeks (19/20 cancelled, 0 delivered)."
        )
    else:
        plot_df = df.sort_values("week_dt")
        cohort_note = f"Scope: All {len(plot_df)} observed weeks."

    if plot_df.empty:
        return _empty_chart("Weekly Cancellation Rate Trend", "No weeks match the selected scope.", save_path)

    weighted_rate = (
        plot_df["cancelled_orders"].sum() / plot_df["weekly_order_count"].sum() * 100.0
    )

    fig, ax = plt.subplots(figsize=(11.5, 5.5))
    ax.plot(
        plot_df["week_dt"],
        plot_df["weekly_cancellation_rate_pct"],
        color=CRIMSON,
        linewidth=2.0,
        marker="o",
        markersize=3.6,
        label="Weekly Cancellation Rate (%)",
    )
    ax.axhline(
        weighted_rate,
        color=NAVY,
        linestyle="--",
        linewidth=1.3,
        label=f"Cohort Weighted Average: {weighted_rate:.4f}%",
    )

    _apply_clean_axes(ax, grid_axis="y")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.2f}%"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")

    # Annotate highest cancellation spike in the plotted period
    spike_row = plot_df.sort_values(
        ["weekly_cancellation_rate_pct", "cancelled_orders"], ascending=[False, False]
    ).iloc[0]
    ax.annotate(
        f"High: {spike_row['weekly_cancellation_rate_pct']:.2f}% ({int(spike_row['cancelled_orders'])}/{int(spike_row['weekly_order_count'])})\nWeek of {spike_row['purchase_week_start']}",
        xy=(spike_row["week_dt"], spike_row["weekly_cancellation_rate_pct"]),
        xytext=(24, -8),
        textcoords="offset points",
        fontsize=8.8,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#FEE2E2", edgecolor=CRIMSON),
        arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=1.2),
    )

    max_y = max(plot_df["weekly_cancellation_rate_pct"].max(), weighted_rate, 0.5)
    ax.set_ylim(0, max_y * 1.22)
    ax.set_title(
        "Weekly Order Cancellation Rate Trend (%)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Order Purchase Week (Monday Start)", fontsize=10.5, labelpad=8)
    ax.set_ylabel("Cancellation Rate (% of Weekly Orders)", fontsize=10.5, labelpad=8)
    ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1")
    fig.text(0.01, 0.01, cohort_note, fontsize=8.3, color=SLATE)

    fig.tight_layout(rect=(0, 0.04, 1, 1))
    _save_if_requested(fig, save_path)
    return fig


def plot_order_status_distribution(
    raw_status_df: pd.DataFrame,
    save_path: Path | None = None,
) -> Figure:
    """6. Bar chart of distinct orders across all 8 Olist order statuses."""
    if raw_status_df.empty:
        return _empty_chart("Order Status Distribution", "No status data available.", save_path)

    df = raw_status_df.sort_values("distinct_orders", ascending=False).reset_index(drop=True)
    total_orders = int(df["distinct_orders"].sum())

    color_map = {
        "delivered": EMERALD,
        "canceled": CRIMSON,
        "incomplete": AMBER,
    }
    colors = [color_map.get(grp, SLATE) for grp in df["status_group"]]

    fig, ax = plt.subplots(figsize=(10.5, 5.8))
    bars = ax.bar(df["order_status"], df["distinct_orders"], color=colors, width=0.62)
    _apply_clean_axes(ax, grid_axis="y")

    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.set_ylim(0, df["distinct_orders"].max() * 1.18)
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right")

    for bar, (_, row) in zip(bars, df.iterrows()):
        pct = (row["distinct_orders"] / total_orders * 100.0) if total_orders else 0.0
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + df["distinct_orders"].max() * 0.018,
            f"{int(row['distinct_orders']):,}\n({pct:.2f}%)",
            ha="center",
            va="bottom",
            fontsize=8.8,
            color="#1E293B",
        )

    legend_handles = [
        Patch(facecolor=EMERALD, label="Delivered"),
        Patch(facecolor=AMBER, label="Incomplete (Shipped & Pending)"),
        Patch(facecolor=CRIMSON, label="Cancelled"),
    ]
    ax.legend(handles=legend_handles, loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1")
    ax.set_title(
        f"Order Status Distribution across All {total_orders:,} Distinct Orders",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Order Status (Raw Olist Classification)", fontsize=10.5, labelpad=8)
    ax.set_ylabel("Distinct Orders (count)", fontsize=10.5, labelpad=8)

    fig.tight_layout()
    _save_if_requested(fig, save_path)
    return fig


def _plot_duration_histogram(
    series: pd.Series,
    title: str,
    xlabel: str,
    color: str,
    display_max_days: float,
    bin_width_days: float,
    exclusion_note: str,
    save_path: Path | None = None,
) -> Figure:
    """Shared histogram builder for clean duration distributions."""
    valid = pd.to_numeric(series, errors="coerce").dropna()
    valid = valid[valid >= 0]
    if valid.empty:
        return _empty_chart(title, "No valid non-negative duration observations available.", save_path)

    n_valid = len(valid)
    mean_val = float(valid.mean())
    median_val = float(valid.median())
    max_val = float(valid.max())
    tail_count = int((valid > display_max_days).sum())

    # Plot up to display_max_days so the main bulk (>99%) is clearly readable.
    clipped = valid[valid <= display_max_days]
    bins = np.arange(0.0, display_max_days + bin_width_days, bin_width_days)

    fig, ax = plt.subplots(figsize=(10.0, 5.5))
    ax.hist(clipped, bins=bins, color=color, edgecolor="white", alpha=0.88)
    _apply_clean_axes(ax, grid_axis="y")

    ax.axvline(
        mean_val,
        color=CRIMSON,
        linestyle="--",
        linewidth=1.8,
        label=f"Mean (all n={n_valid:,}): {mean_val:.2f} days",
    )
    ax.axvline(
        median_val,
        color="#0F172A",
        linestyle=":",
        linewidth=1.8,
        label=f"Median (all n={n_valid:,}): {median_val:.2f} days",
    )

    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.set_xlim(0, display_max_days)
    ax.set_title(
        f"{title} (Valid n = {n_valid:,})",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel(xlabel, fontsize=10.5, labelpad=8)
    ax.set_ylabel("Order Count (frequency)", fontsize=10.5, labelpad=8)
    ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    note = (
        f"{exclusion_note}  |  Displayed range: 0–{display_max_days:.0f} days "
        f"({tail_count:,} long-tail orders >{display_max_days:.0f}d up to max {max_val:.2f}d)."
    )
    fig.text(0.01, 0.01, note, fontsize=8.3, color=SLATE)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    _save_if_requested(fig, save_path)
    return fig


def plot_order_to_ship_histogram(
    orders_df: pd.DataFrame,
    save_path: Path | None = None,
) -> Figure:
    """7. Histogram of clean order-to-ship duration (days)."""
    return _plot_duration_histogram(
        series=orders_df["order_to_ship_days_clean"],
        title="Order-to-Ship Duration Distribution",
        xlabel="Order-to-Ship Duration (days from purchase to carrier handover)",
        color=STEEL,
        display_max_days=20.0,
        bin_width_days=0.5,
        exclusion_note="Excludes missing timestamps, cancelled orders, and negative durations.",
        save_path=save_path,
    )


def plot_ship_to_delivery_histogram(
    orders_df: pd.DataFrame,
    save_path: Path | None = None,
) -> Figure:
    """8. Histogram of clean ship-to-delivery duration (days)."""
    return _plot_duration_histogram(
        series=orders_df["ship_to_delivery_days_clean"],
        title="Ship-to-Delivery Duration Distribution",
        xlabel="Ship-to-Delivery Duration (days from carrier handover to customer delivery)",
        color=TEAL,
        display_max_days=45.0,
        bin_width_days=1.5,
        exclusion_note="Restricted to delivered orders with valid non-negative timestamps.",
        save_path=save_path,
    )


def plot_fulfillment_funnel(
    orders_df: pd.DataFrame,
    save_path: Path | None = None,
) -> Figure:
    """9. Horizontal fulfillment funnel showing order progression and drop-offs."""
    if orders_df.empty:
        return _empty_chart("Order Fulfillment Funnel", "No order data available.", save_path)

    total_placed = int(orders_df["order_id"].nunique())
    not_cancelled = int((~orders_df["is_canceled"]).sum())
    cleared_pre_ship = int(orders_df["order_status"].isin(["shipped", "delivered"]).sum())
    delivered = int(orders_df["is_delivered"].sum())

    cancelled_drop = total_placed - not_cancelled
    pending_drop = not_cancelled - cleared_pre_ship
    in_transit_drop = cleared_pre_ship - delivered

    stages = [
        ("1. Orders Placed (All)", total_placed, "Starting cohort (100.00%)", NAVY),
        ("2. Not Cancelled", not_cancelled, f"-{cancelled_drop:,} cancelled", STEEL),
        ("3. Shipped or Delivered", cleared_pre_ship, f"-{pending_drop:,} pending/unavailable", TEAL),
        ("4. Delivered to Customer", delivered, f"-{in_transit_drop:,} still in transit (shipped)", EMERALD),
    ]

    fig, ax = plt.subplots(figsize=(11.0, 5.4))
    y_positions = np.arange(len(stages))[::-1]

    for y, (label, count, drop_note, color) in zip(y_positions, stages):
        pct = count / total_placed * 100.0 if total_placed else 0.0
        left_offset = (total_placed - count) / 2.0
        ax.barh(y, count, left=left_offset, height=0.62, color=color, edgecolor="white", linewidth=1.2)
        ax.text(
            total_placed / 2.0,
            y,
            f"{label}\n{count:,} orders ({pct:.2f}%)  |  {drop_note}",
            ha="center",
            va="center",
            fontsize=9.6,
            fontweight="bold",
            color="white",
        )

    ax.set_xlim(0, total_placed)
    ax.set_ylim(-0.6, len(stages) - 0.4)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ("top", "right", "left", "bottom"):
        ax.spines[spine].set_visible(False)
    ax.set_xlabel("Bar width proportional to distinct order count (centered)", fontsize=10, color=SLATE, labelpad=6)
    ax.set_title(
        f"E-Commerce Order Fulfillment Funnel (n = {total_placed:,} Distinct Orders)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )

    fig.tight_layout()
    _save_if_requested(fig, save_path)
    return fig


def generate_all_phase6_figures(
    orders_path: Path = DEFAULT_ORDERS_PATH,
    order_category_path: Path = DEFAULT_ORDER_CATEGORY_PATH,
    weekly_path: Path = DEFAULT_WEEKLY_OUT_PATH,
    figures_dir: Path = DEFAULT_FIGURES_DIR,
) -> dict[str, Path]:
    """Generate and save all 9 required Phase 6 Matplotlib figures to disk."""
    matplotlib.use("Agg")
    figures_dir.mkdir(parents=True, exist_ok=True)

    inputs = load_eda_inputs(orders_path, order_category_path, weekly_path)
    orders_df = inputs["orders"]
    order_cat_df = inputs["order_category"]
    weekly_df = inputs["weekly"]

    region_df = analyze_by_region(orders_df)
    cat_df = analyze_by_category(order_cat_df)["all_categories"]
    raw_status_df = analyze_status_proportions(orders_df)["raw_status"]

    outputs: dict[str, Path] = {
        "orders_by_region": figures_dir / "01_orders_by_region.png",
        "cancellation_rate_by_region": figures_dir / "02_cancellation_rate_by_region.png",
        "cancellation_rate_by_category": figures_dir / "03_cancellation_rate_by_category.png",
        "weekly_order_trends": figures_dir / "04_weekly_order_trends.png",
        "weekly_cancellation_trends": figures_dir / "05_weekly_cancellation_trends.png",
        "order_status_distribution": figures_dir / "06_order_status_distribution.png",
        "order_to_ship_duration_hist": figures_dir / "07_order_to_ship_duration_hist.png",
        "ship_to_delivery_duration_hist": figures_dir / "08_ship_to_delivery_duration_hist.png",
        "fulfillment_funnel": figures_dir / "09_fulfillment_funnel.png",
    }

    figures = [
        plot_orders_by_region(region_df, outputs["orders_by_region"]),
        plot_cancellation_rate_by_region(region_df, outputs["cancellation_rate_by_region"]),
        plot_cancellation_rate_by_category(cat_df, min_orders=500, top_n=15, save_path=outputs["cancellation_rate_by_category"]),
        plot_weekly_order_trends(weekly_df, outputs["weekly_order_trends"]),
        plot_weekly_cancellation_trends(weekly_df, mature_only=True, save_path=outputs["weekly_cancellation_trends"]),
        plot_order_status_distribution(raw_status_df, outputs["order_status_distribution"]),
        plot_order_to_ship_histogram(orders_df, outputs["order_to_ship_duration_hist"]),
        plot_ship_to_delivery_histogram(orders_df, outputs["ship_to_delivery_duration_hist"]),
        plot_fulfillment_funnel(orders_df, outputs["fulfillment_funnel"]),
    ]
    for fig in figures:
        plt.close(fig)

    return outputs


def main() -> int:
    """CLI entry point to build all 9 Phase 6 figures."""
    parser = argparse.ArgumentParser(
        description="Generate Phase 6 Matplotlib visualizations in reports/figures/."
    )
    parser.add_argument("--orders-path", type=Path, default=DEFAULT_ORDERS_PATH)
    parser.add_argument(
        "--order-category-path", type=Path, default=DEFAULT_ORDER_CATEGORY_PATH
    )
    parser.add_argument("--weekly-path", type=Path, default=DEFAULT_WEEKLY_OUT_PATH)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    args = parser.parse_args()

    outputs = generate_all_phase6_figures(
        orders_path=args.orders_path,
        order_category_path=args.order_category_path,
        weekly_path=args.weekly_path,
        figures_dir=args.figures_dir,
    )
    print(f"Generated {len(outputs)} figures in {args.figures_dir}:")
    for name, path in outputs.items():
        size_kb = path.stat().st_size / 1024.0
        print(f"  - {name}: {path.name} ({size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

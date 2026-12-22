"""Phase 7: Interactive Order Fulfillment & Cancellation Analytics Dashboard.

Run with:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import datetime as dt
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any

# Ensure Matplotlib uses a writable config/cache directory on Windows/sandboxes.
if "MPLCONFIGDIR" not in os.environ:
    _mpl_cache = Path(tempfile.gettempdir()) / "olist_mpl_config"
    _mpl_cache.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(_mpl_cache)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.chart_helpers import (
    plot_category_order_counts,
    plot_state_cancellation_rates,
    plot_state_delivery_performance,
    plot_state_orders,
    plot_total_delivery_histogram,
    plot_weekly_fulfillment_rate,
)
from scripts.exploratory_analysis import (
    DEFAULT_ORDER_CATEGORY_PATH,
    analyze_by_category,
    analyze_by_region,
    analyze_by_state,
    analyze_status_proportions,
)
from scripts.kpi_calculations import (
    REFERENCE_SNAPSHOT_DATE,
    REPORTING_COHORT_END,
    REPORTING_COHORT_START,
    calculate_summary_kpis,
    calculate_weekly_kpis,
)
from scripts.sql_analysis import DEFAULT_DB_PATH
from scripts.visualizations import (
    plot_cancellation_rate_by_category,
    plot_cancellation_rate_by_region,
    plot_fulfillment_funnel,
    plot_order_status_distribution,
    plot_order_to_ship_histogram,
    plot_orders_by_region,
    plot_ship_to_delivery_histogram,
    plot_weekly_cancellation_trends,
    plot_weekly_order_trends,
)

SECTION_OPTIONS = (
    "All Sections (Full Overview)",
    "1. Executive Overview",
    "2. Regional Analysis",
    "3. Category Analysis",
    "4. Fulfillment Analysis",
    "5. Delivery Analysis",
    "6. Filtered Orders & CSV Export",
)


def load_dashboard_sources(
    db_path: Path | None = None,
    order_category_path: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load validated order-grain and order-category tables with error checks.

    Reads ``orders`` joined 1:1 with ``customers`` from SQLite
    ``database/orders.db`` and loads ``data/processed/order_category_analysis.csv``.
    """
    resolved_db = DEFAULT_DB_PATH if db_path is None else db_path
    resolved_cat = (
        DEFAULT_ORDER_CATEGORY_PATH
        if order_category_path is None
        else order_category_path
    )

    missing: list[str] = []
    if not resolved_db.is_file():
        missing.append(str(resolved_db))
    if not resolved_cat.is_file():
        missing.append(str(resolved_cat))
    if missing:
        raise FileNotFoundError(
            "Required dataset/database file(s) not found: "
            + ", ".join(missing)
            + ". Run `python scripts\\data_cleaning.py` and `python scripts\\sql_analysis.py` first."
        )

    query = """
    SELECT
        o.order_id,
        o.customer_id,
        c.customer_unique_id,
        c.customer_city,
        c.customer_state,
        c.customer_region,
        o.order_status,
        o.status_group,
        o.is_delivered,
        o.is_canceled,
        o.is_incomplete,
        o.order_purchase_timestamp,
        o.order_approved_at,
        o.order_delivered_carrier_date,
        o.order_delivered_customer_date,
        o.order_estimated_delivery_date,
        o.purchase_date,
        o.purchase_week_start,
        o.purchase_year_month,
        o.order_to_ship_days_raw,
        o.ship_to_delivery_days_raw,
        o.total_delivery_days_raw,
        o.order_to_ship_days_clean,
        o.ship_to_delivery_days_clean,
        o.total_delivery_days_clean,
        o.has_date_sequence_issue,
        o.has_item_records,
        o.item_count,
        o.distinct_product_count,
        o.distinct_category_count,
        o.order_items_price_total,
        o.order_freight_total,
        o.order_gross_value
    FROM orders o
    INNER JOIN customers c ON o.customer_id = c.customer_id
    """
    with sqlite3.connect(resolved_db) as conn:
        orders_df = pd.read_sql_query(query, conn)

    if orders_df.empty:
        raise ValueError(f"Loaded 0 rows from database table 'orders' in {resolved_db}.")

    for ts_col in (
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ):
        orders_df[ts_col] = pd.to_datetime(orders_df[ts_col], errors="coerce")

    for bool_col in (
        "is_delivered",
        "is_canceled",
        "is_incomplete",
        "has_date_sequence_issue",
        "has_item_records",
    ):
        orders_df[bool_col] = orders_df[bool_col].astype(bool)
    orders_df["is_multi_category_order"] = orders_df["distinct_category_count"] > 1

    order_cat_df = pd.read_csv(resolved_cat)
    if order_cat_df.empty:
        raise ValueError(f"Loaded 0 rows from {resolved_cat}.")
    for bool_col in ("is_delivered", "is_canceled", "is_incomplete", "has_item_records"):
        if bool_col in order_cat_df.columns:
            order_cat_df[bool_col] = order_cat_df[bool_col].astype(bool)

    return orders_df, order_cat_df


@st.cache_data(show_spinner="Loading validated SQLite & processed datasets...")
def get_cached_data(
    db_path_str: str,
    order_category_path_str: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Cached wrapper around ``load_dashboard_sources`` keyed by file paths."""
    return load_dashboard_sources(Path(db_path_str), Path(order_category_path_str))


def apply_dashboard_filters(
    orders_df: pd.DataFrame,
    order_cat_df: pd.DataFrame,
    start_date: dt.date,
    end_date: dt.date,
    selected_regions: list[str],
    selected_statuses: list[str],
    selected_categories: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Filter order-grain and order-category tables without duplicating orders."""
    purchase_dates = orders_df["order_purchase_timestamp"].dt.date
    mask = (purchase_dates >= start_date) & (purchase_dates <= end_date)

    if selected_regions:
        mask &= orders_df["customer_region"].isin(selected_regions)
    if selected_statuses:
        mask &= orders_df["order_status"].isin(selected_statuses)

    # Filter by category via distinct order_id lookup so multi-category orders
    # are never duplicated in the order-grain DataFrame.
    if selected_categories:
        matching_order_ids = order_cat_df.loc[
            order_cat_df["product_category_clean"].isin(selected_categories),
            "order_id",
        ].unique()
        mask &= orders_df["order_id"].isin(matching_order_ids)

    filtered_orders = orders_df.loc[mask].copy()
    filtered_cat = order_cat_df.loc[
        order_cat_df["order_id"].isin(filtered_orders["order_id"])
    ].copy()
    if selected_categories:
        filtered_cat = filtered_cat.loc[
            filtered_cat["product_category_clean"].isin(selected_categories)
        ].copy()

    return filtered_orders, filtered_cat


def _inject_custom_css() -> None:
    """Apply clean white, navy blue, and orange corporate analytics CSS."""
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #FFFFFF;
            color: #0F172A;
        }
        [data-testid="stSidebar"] {
            background-color: #F8FAFC;
            border-right: 1px solid #E2E8F0;
        }
        .dashboard-banner {
            background: linear-gradient(90deg, #1F4E78 0%, #163A59 100%);
            color: #FFFFFF;
            padding: 1.2rem 1.5rem;
            border-radius: 10px;
            border-left: 6px solid #EA580C;
            margin-bottom: 1.2rem;
        }
        .dashboard-banner h1 {
            margin: 0;
            font-size: 1.65rem;
            color: #FFFFFF;
        }
        .dashboard-banner p {
            margin: 0.35rem 0 0 0;
            color: #E2E8F0;
            font-size: 0.95rem;
        }
        .section-header {
            border-left: 5px solid #EA580C;
            padding-left: 0.75rem;
            margin-top: 1.4rem;
            margin-bottom: 0.6rem;
            color: #1F4E78;
            font-weight: 700;
            font-size: 1.3rem;
        }
        [data-testid="stMetric"] {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-top: 3px solid #1F4E78;
            border-radius: 8px;
            padding: 0.75rem 0.9rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_fig(fig: plt.Figure) -> None:
    """Display a Matplotlib figure cleanly and close it to prevent memory leaks."""
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def _fmt_days(duration_stats: dict[str, Any]) -> tuple[str, str]:
    """Format mean duration and sample-size caption safely."""
    mean_val = duration_stats["mean_days"]
    n_obs = duration_stats["valid_observations"]
    if mean_val is None or n_obs == 0:
        return "N/A", "0 valid observations"
    return f"{mean_val:.2f} days", f"n = {n_obs:,} valid orders"


def render_kpi_cards(kpis: dict[str, Any]) -> None:
    """Render top KPI metric cards using dynamic Phase 3 KPI calculations."""
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Total Orders",
        f"{kpis['total_distinct_orders']:,}",
        delta="Distinct order_id count",
        delta_color="off",
        help="Count of unique order_id records in the filtered selection (never inflated by multi-item rows).",
    )
    col2.metric(
        "Delivered Orders",
        f"{kpis['delivered_distinct_orders']:,}",
        delta=f"{kpis['delivered_share_pct']:.2f}% fulfillment rate",
        delta_color="normal",
        help="Distinct orders with order_status = 'delivered' divided by Total Orders.",
    )
    col3.metric(
        "Cancellation Rate",
        f"{kpis['cancellation_rate_pct']:.2f}%",
        delta=f"{kpis['cancelled_distinct_orders']:,} cancelled orders",
        delta_color="inverse",
        help="Distinct orders with order_status = 'canceled' divided by Total Orders (including incomplete orders in denominator).",
    )
    col4.metric(
        "Incomplete Orders",
        f"{kpis['total_incomplete_orders']:,}",
        delta=(
            f"Shipped: {kpis['shipped_not_delivered_orders']:,} | "
            f"Pending: {kpis['pending_and_other_incomplete_orders']:,}"
        ),
        delta_color="off",
        help="Non-delivered, non-cancelled orders (shipped, unavailable, invoiced, processing, created, approved).",
    )

    d_col1, d_col2, d_col3 = st.columns(3)
    ots_val, ots_note = _fmt_days(kpis["order_to_ship_duration"])
    std_val, std_note = _fmt_days(kpis["ship_to_delivery_duration"])
    tot_val, tot_note = _fmt_days(kpis["total_order_to_delivery_duration"])

    d_col1.metric(
        "Avg Order-to-Ship Duration",
        ots_val,
        delta=ots_note,
        delta_color="off",
        help="Mean non-negative days from purchase to carrier handover (delivered + shipped; excludes missing & negative timestamps).",
    )
    d_col2.metric(
        "Avg Ship-to-Delivery Duration",
        std_val,
        delta=std_note,
        delta_color="off",
        help="Mean non-negative days from carrier handover to customer delivery (delivered orders only).",
    )
    d_col3.metric(
        "Avg Total Delivery Duration",
        tot_val,
        delta=tot_note,
        delta_color="off",
        help="Mean non-negative days from purchase timestamp to customer delivery (delivered orders only).",
    )


def build_filtered_orders_export_df(
    filtered_orders: pd.DataFrame,
    filtered_cat: pd.DataFrame,
) -> pd.DataFrame:
    """Build 1-row-per-order table enriched with matched product categories."""
    base_cols = [
        "order_id",
        "order_status",
        "status_group",
        "customer_state",
        "customer_region",
        "order_purchase_timestamp",
        "item_count",
        "distinct_category_count",
        "order_gross_value",
        "order_to_ship_days_clean",
        "ship_to_delivery_days_clean",
        "total_delivery_days_clean",
        "has_date_sequence_issue",
    ]
    base = filtered_orders[base_cols].copy()

    if not filtered_cat.empty:
        cat_lookup = (
            filtered_cat.groupby("order_id")["product_category_clean"]
            .apply(lambda s: ", ".join(sorted(set(s.dropna().astype(str)))))
            .rename("matched_categories")
            .reset_index()
        )
        export_df = base.merge(cat_lookup, on="order_id", how="left", validate="one_to_one")
    else:
        export_df = base
        export_df["matched_categories"] = "no_item_records"

    export_df["matched_categories"] = export_df["matched_categories"].fillna("no_item_records")
    return export_df.sort_values("order_purchase_timestamp", ascending=False).reset_index(drop=True)


def render_grain_scope_banner(
    filtered_orders: pd.DataFrame,
    filtered_cat: pd.DataFrame,
    selected_categories: list[str],
) -> None:
    """Clearly distinguish order-level counts from category-level counts."""
    distinct_orders = int(filtered_orders["order_id"].nunique())
    cat_rows = int(len(filtered_cat))
    multi_cat_in_scope = int(filtered_orders["is_multi_category_order"].sum())
    cat_filter_note = (
        f"Filtered to categories `{', '.join(selected_categories)}` via distinct `order_id` lookup. "
        if selected_categories
        else ""
    )
    st.info(
        f"**Order-Level vs. Category-Level Grain:** {cat_filter_note}"
        f"Top KPI cards, regional/fulfillment charts, and the order export table count "
        f"**{distinct_orders:,} distinct orders** (1 row = 1 `order_id`). "
        f"Category-level tables cover **{cat_rows:,} `(order_id, category)` pairs** "
        f"(**{multi_cat_in_scope:,}** orders contain 2+ categories and appear once per category in Category Analysis)."
    )


def render_executive_overview(
    filtered_orders: pd.DataFrame,
    kpis: dict[str, Any],
) -> None:
    """Section 1: Executive Overview."""
    st.markdown('<div class="section-header">1. Executive Overview</div>', unsafe_allow_html=True)
    st.caption(
        f"Snapshot Reference Date: `{REFERENCE_SNAPSHOT_DATE}` | "
        f"Active Filter Span: `{kpis['cohort_start'][:10]}` to `{kpis['cohort_end'][:10]}` | "
        f"Orders: `{kpis['total_distinct_orders']:,}`"
    )

    region_df = analyze_by_region(filtered_orders)
    c1, c2 = st.columns(2)
    with c1:
        _render_fig(plot_orders_by_region(region_df))
    with c2:
        _render_fig(plot_fulfillment_funnel(filtered_orders))


def render_filtered_orders_section(
    filtered_orders: pd.DataFrame,
    filtered_cat: pd.DataFrame,
) -> None:
    """Section 6: Filtered Order Details Table & CSV Export."""
    st.markdown(
        '<div class="section-header">6. Filtered Order Details & CSV Export</div>',
        unsafe_allow_html=True,
    )
    export_df = build_filtered_orders_export_df(filtered_orders, filtered_cat)
    st.caption(
        f"Order-level grain (`1 row = 1 distinct order_id`): showing up to 500 preview rows "
        f"out of **{len(export_df):,}** filtered orders. The CSV download exports all **{len(export_df):,}** filtered rows."
    )
    st.dataframe(
        export_df.head(500),
        width="stretch",
        hide_index=True,
    )
    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=f"Download Filtered Orders CSV ({len(export_df):,} rows)",
        data=csv_bytes,
        file_name="olist_filtered_orders.csv",
        mime="text/csv",
        key="download_filtered_orders_csv",
    )


def render_regional_analysis(filtered_orders: pd.DataFrame) -> None:
    """Section 2: State and Regional Volume, Cancellations & Delivery Speed."""
    st.markdown('<div class="section-header">2. Regional & State Analysis</div>', unsafe_allow_html=True)

    min_state_orders = st.slider(
        "Minimum Distinct Orders per State (for Cancellation & Delivery Rate Charts)",
        min_value=0,
        max_value=2000,
        value=500,
        step=50,
        key="min_state_orders",
        help="Filters out low-volume states whose cancellation percentages fluctuate from 1-2 cancelled orders.",
    )

    state_res = analyze_by_state(filtered_orders, min_orders_threshold=min_state_orders)
    all_states_df = state_res["all_states"]
    hv_states_df = state_res["high_volume_states"]
    region_df = analyze_by_region(filtered_orders)

    st.caption(
        f"**{len(hv_states_df)} of {len(all_states_df)}** customer states in the current filter "
        f"have at least `{min_state_orders:,}` orders."
    )

    c1, c2 = st.columns(2)
    with c1:
        _render_fig(plot_state_orders(all_states_df, top_n=12))
    with c2:
        _render_fig(plot_state_cancellation_rates(all_states_df, min_orders=min_state_orders, top_n=12))

    c3, c4 = st.columns(2)
    with c3:
        _render_fig(plot_state_delivery_performance(all_states_df, min_orders=min_state_orders, top_n=12))
    with c4:
        _render_fig(plot_cancellation_rate_by_region(region_df))

    with st.expander("View Complete Customer State & Region Metrics Table", expanded=False):
        st.dataframe(
            all_states_df[
                [
                    "customer_state",
                    "customer_region",
                    "total_orders",
                    "delivered_orders",
                    "cancelled_orders",
                    "total_incomplete_orders",
                    "cancellation_rate_pct",
                    "fulfillment_rate_pct",
                    "avg_order_to_ship_days",
                    "avg_ship_to_delivery_days",
                    "avg_total_delivery_days",
                    "tot_valid_n",
                ]
            ],
            width="stretch",
            hide_index=True,
        )


def render_category_analysis(filtered_cat: pd.DataFrame) -> None:
    """Section 3: Category Order Counts & Cancellation Rates."""
    st.markdown('<div class="section-header">3. Product Category Analysis</div>', unsafe_allow_html=True)

    cat_res = analyze_by_category(filtered_cat)
    all_cats = cat_res["all_categories"]
    no_items_row = cat_res["no_item_orders_summary"].iloc[0]

    if int(no_items_row["distinct_orders"]) > 0:
        st.info(
            f"Note: **{int(no_items_row['distinct_orders']):,}** filtered orders have no item records "
            f"(`no_item_records`, including **{int(no_items_row['cancelled_orders']):,}** cancelled orders — "
            f"**{no_items_row['cancellation_rate_pct']:.2f}%**). Category charts below reflect orders with "
            "item records (`COUNT(DISTINCT order_id)` per category)."
        )

    if all_cats.empty:
        st.warning("No product-item records exist for the current filter selection.")
        return

    ctrl1, ctrl2 = st.columns(2)
    with ctrl1:
        min_cat_orders = st.slider(
            "Minimum Distinct Orders per Category (for Rate Chart)",
            min_value=0,
            max_value=2000,
            value=500,
            step=50,
            key="min_cat_orders",
            help="Prevents tiny categories (e.g., 8 orders with 1 cancellation = 12.5%) from dominating cancellation rankings.",
        )
    with ctrl2:
        top_n_cats = st.slider(
            "Number of Categories to Display",
            min_value=5,
            max_value=25,
            value=15,
            step=5,
            key="top_n_cats",
        )

    c1, c2 = st.columns(2)
    with c1:
        _render_fig(plot_category_order_counts(all_cats, top_n=top_n_cats))
    with c2:
        _render_fig(
            plot_cancellation_rate_by_category(
                all_cats, min_orders=min_cat_orders, top_n=top_n_cats
            )
        )

    with st.expander("View Complete Product Category Metrics Table & Category CSV Export", expanded=False):
        st.dataframe(
            all_cats[
                [
                    "product_category_clean",
                    "distinct_orders",
                    "delivered_orders",
                    "cancelled_orders",
                    "total_incomplete_orders",
                    "cancellation_rate_pct",
                    "fulfillment_rate_pct",
                    "total_line_items",
                    "total_gross_value",
                    "avg_total_delivery_days",
                ]
            ],
            width="stretch",
            hide_index=True,
        )
        cat_csv_bytes = all_cats.to_csv(index=False).encode("utf-8")
        st.download_button(
            label=f"Download Category Summary CSV ({len(all_cats):,} categories)",
            data=cat_csv_bytes,
            file_name="olist_filtered_category_summary.csv",
            mime="text/csv",
            key="download_category_summary_csv",
        )


def render_fulfillment_analysis(filtered_orders: pd.DataFrame) -> None:
    """Section 4: Funnel, Order Status Distribution, and Weekly Fulfillment Trends."""
    st.markdown('<div class="section-header">4. Fulfillment & Weekly Trend Analysis</div>', unsafe_allow_html=True)

    status_df = analyze_status_proportions(filtered_orders)["raw_status"]
    weekly_df = calculate_weekly_kpis(filtered_orders)

    c1, c2 = st.columns(2)
    with c1:
        _render_fig(plot_fulfillment_funnel(filtered_orders))
    with c2:
        _render_fig(plot_order_status_distribution(status_df))

    mature_only_trends = st.checkbox(
        "Show Mature Full Weeks Only (2017-01-02 to 2018-08-20) on Rate Trends",
        value=True,
        key="mature_only_trends",
        help="Excludes sparse 2016 beta weeks and post-August 2018 cutoff weeks (where 19/20 orders were cancelled with 0 deliveries).",
    )
    has_mature_weeks = bool(weekly_df["is_mature_full_week"].any())
    effective_mature_only = mature_only_trends and has_mature_weeks
    if mature_only_trends and not has_mature_weeks:
        st.info(
            "The active date filter contains only early-beta or post-cutoff boundary weeks, "
            "so all filtered weeks are shown on the rate trends below."
        )
    _render_fig(plot_weekly_order_trends(weekly_df))

    c3, c4 = st.columns(2)
    with c3:
        _render_fig(plot_weekly_fulfillment_rate(weekly_df, mature_only=effective_mature_only))
    with c4:
        _render_fig(plot_weekly_cancellation_trends(weekly_df, mature_only=effective_mature_only))


def render_delivery_analysis(
    filtered_orders: pd.DataFrame,
    kpis: dict[str, Any],
) -> None:
    """Section 5: Order-to-Ship, Ship-to-Delivery, and Total Delivery Distributions."""
    st.markdown('<div class="section-header">5. Delivery Duration Analysis</div>', unsafe_allow_html=True)

    ots = kpis["order_to_ship_duration"]
    std = kpis["ship_to_delivery_duration"]
    tot = kpis["total_order_to_delivery_duration"]

    summary_rows = [
        {
            "Duration Stage": "Order-to-Ship (Purchase → Carrier)",
            "Valid Sample Size (n)": ots["valid_observations"],
            "Mean (Days)": ots["mean_days"],
            "Median (Days)": ots["median_days"],
            "Min (Days)": ots["min_days"],
            "Max (Days)": ots["max_days"],
            "Excluded Missing (Eligible Cohort)": ots["missing_required_timestamps_in_eligible"],
            "Excluded Negative (Eligible Cohort)": ots["negative_durations_in_eligible"],
        },
        {
            "Duration Stage": "Ship-to-Delivery (Carrier → Customer)",
            "Valid Sample Size (n)": std["valid_observations"],
            "Mean (Days)": std["mean_days"],
            "Median (Days)": std["median_days"],
            "Min (Days)": std["min_days"],
            "Max (Days)": std["max_days"],
            "Excluded Missing (Eligible Cohort)": std["missing_required_timestamps_in_eligible"],
            "Excluded Negative (Eligible Cohort)": std["negative_durations_in_eligible"],
        },
        {
            "Duration Stage": "Total Delivery (Purchase → Customer)",
            "Valid Sample Size (n)": tot["valid_observations"],
            "Mean (Days)": tot["mean_days"],
            "Median (Days)": tot["median_days"],
            "Min (Days)": tot["min_days"],
            "Max (Days)": tot["max_days"],
            "Excluded Missing (Eligible Cohort)": tot["missing_required_timestamps_in_eligible"],
            "Excluded Negative (Eligible Cohort)": tot["negative_durations_in_eligible"],
        },
    ]
    st.dataframe(pd.DataFrame(summary_rows), width="stretch", hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        _render_fig(plot_order_to_ship_histogram(filtered_orders))
    with c2:
        _render_fig(plot_ship_to_delivery_histogram(filtered_orders))

    _render_fig(plot_total_delivery_histogram(filtered_orders))


def main() -> None:
    """Streamlit application entry point."""
    st.set_page_config(
        page_title="Order Fulfillment & Cancellation Analytics",
        page_icon="📦",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_custom_css()

    st.markdown(
        """
        <div class="dashboard-banner">
            <h1>Order Fulfillment & Cancellation Analytics Dashboard</h1>
            <p>Brazilian E-Commerce Public Dataset by Olist &bull; Distinct-Order KPIs, Regional Logistics, Category Trends & Delivery Diagnostics</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    db_override = os.environ.get("OLIST_DB_PATH")
    cat_override = os.environ.get("OLIST_ORDER_CATEGORY_PATH")
    active_db_path = Path(db_override) if db_override else DEFAULT_DB_PATH
    active_cat_path = Path(cat_override) if cat_override else DEFAULT_ORDER_CATEGORY_PATH

    try:
        orders_df, order_cat_df = get_cached_data(
            str(active_db_path), str(active_cat_path)
        )
    except (FileNotFoundError, sqlite3.Error, ValueError, pd.errors.ParserError, KeyError) as exc:
        st.error(
            f"Unable to load prepared analytics data: {exc}\n\n"
            "Verify `data/processed/order_category_analysis.csv` and `database/orders.db` exist."
        )
        st.stop()

    # Sidebar Navigation & Filters
    st.sidebar.title("Navigation & Filters")
    selected_section = st.sidebar.radio(
        "Dashboard Section",
        options=SECTION_OPTIONS,
        index=0,
        key="nav_section",
        help="View all sections together or focus on a specific analytical section.",
    )

    st.sidebar.markdown("---")
    min_ts_date = orders_df["order_purchase_timestamp"].min().date()
    max_ts_date = orders_df["order_purchase_timestamp"].max().date()

    def _sync_cohort_dates() -> None:
        preset = st.session_state.get("cohort_preset", "Full Dataset (All Orders)")
        if preset.startswith("Mature"):
            st.session_state["date_range_filter"] = (
                pd.Timestamp(REPORTING_COHORT_START).date(),
                pd.Timestamp(REPORTING_COHORT_END).date(),
            )
        else:
            st.session_state["date_range_filter"] = (min_ts_date, max_ts_date)

    cohort_preset = st.sidebar.radio(
        "Reporting Cohort Preset",
        options=(
            "Full Dataset (All Orders)",
            "Mature Cohort (2017-01-01 to 2018-08-31)",
        ),
        index=0,
        key="cohort_preset",
        on_change=_sync_cohort_dates,
        help="Mature Cohort excludes sparse late-2016 beta orders and post-August 2018 extraction-cutoff orders.",
    )

    if "date_range_filter" not in st.session_state:
        st.session_state["date_range_filter"] = (min_ts_date, max_ts_date)

    date_selection = st.sidebar.date_input(
        "Order Purchase Date Range",
        min_value=min_ts_date,
        max_value=max_ts_date,
        key="date_range_filter",
        help="Filters orders by purchase timestamp.",
    )
    if isinstance(date_selection, (tuple, list)) and len(date_selection) == 2:
        start_date, end_date = date_selection[0], date_selection[1]
    elif isinstance(date_selection, (tuple, list)) and len(date_selection) == 1:
        start_date = end_date = date_selection[0]
    else:
        start_date = end_date = date_selection

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    all_regions = sorted(orders_df["customer_region"].dropna().unique().tolist())
    selected_regions = st.sidebar.multiselect(
        "Customer Region",
        options=all_regions,
        default=[],
        key="region_filter",
        placeholder="All regions",
        help="Leave empty to include all 5 Brazilian macro-regions.",
    )

    all_statuses = (
        orders_df["order_status"].value_counts().index.tolist()
    )
    selected_statuses = st.sidebar.multiselect(
        "Order Status",
        options=all_statuses,
        default=[],
        key="status_filter",
        placeholder="All statuses",
        help="Filter by raw Olist order status (incomplete statuses stay separate from 'canceled').",
    )

    all_categories = sorted(
        order_cat_df["product_category_clean"].dropna().unique().tolist()
    )
    selected_categories = st.sidebar.multiselect(
        "Product Category",
        options=all_categories,
        default=[],
        key="category_filter",
        placeholder="All categories",
        help="Filters to distinct orders containing at least one selected category (no duplicate order counting).",
    )

    def _reset_all_filters() -> None:
        st.session_state["cohort_preset"] = "Full Dataset (All Orders)"
        st.session_state["date_range_filter"] = (min_ts_date, max_ts_date)
        st.session_state["region_filter"] = []
        st.session_state["status_filter"] = []
        st.session_state["category_filter"] = []
        for widget_key, default_val in (
            ("min_state_orders", 500),
            ("min_cat_orders", 500),
            ("top_n_cats", 15),
            ("mature_only_trends", True),
        ):
            if widget_key in st.session_state:
                st.session_state[widget_key] = default_val

    st.sidebar.button(
        "Reset Filters",
        key="reset_filters",
        on_click=_reset_all_filters,
        type="primary",
        width="stretch",
        help="Reset date range, region, status, category, and chart threshold filters back to full dataset defaults.",
    )

    filtered_orders, filtered_cat = apply_dashboard_filters(
        orders_df=orders_df,
        order_cat_df=order_cat_df,
        start_date=start_date,
        end_date=end_date,
        selected_regions=selected_regions,
        selected_statuses=selected_statuses,
        selected_categories=selected_categories,
    )

    st.sidebar.markdown("---")
    st.sidebar.caption(
        f"**Source:** `database/orders.db` + `order_category_analysis.csv`  \n"
        f"**Filtered Orders:** `{len(filtered_orders):,}` of `{len(orders_df):,}`"
    )

    if filtered_orders.empty:
        st.warning(
            "No orders match the current filter combination. "
            "Adjust the date range, region, status, or product category filters in the sidebar or click **Reset Filters**."
        )
        st.stop()

    kpis = calculate_summary_kpis(filtered_orders)
    render_kpi_cards(kpis)
    render_grain_scope_banner(filtered_orders, filtered_cat, selected_categories)

    show_all = selected_section == "All Sections (Full Overview)"
    if show_all or selected_section == "1. Executive Overview":
        render_executive_overview(filtered_orders, kpis)
    if show_all or selected_section == "2. Regional Analysis":
        render_regional_analysis(filtered_orders)
    if show_all or selected_section == "3. Category Analysis":
        render_category_analysis(filtered_cat)
    if show_all or selected_section == "4. Fulfillment Analysis":
        render_fulfillment_analysis(filtered_orders)
    if show_all or selected_section == "5. Delivery Analysis":
        render_delivery_analysis(filtered_orders, kpis)
    if show_all or selected_section == "6. Filtered Orders & CSV Export":
        render_filtered_orders_section(filtered_orders, filtered_cat)


if __name__ == "__main__":
    main()

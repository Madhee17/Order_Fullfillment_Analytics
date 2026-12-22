"""Phase 6 tests verifying reusable Matplotlib chart functions and saved figures."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import numpy as np
import pandas as pd

from scripts.visualizations import (
    DEFAULT_FIGURES_DIR,
    generate_all_phase6_figures,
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

EXPECTED_FIGURE_FILES = (
    "01_orders_by_region.png",
    "02_cancellation_rate_by_region.png",
    "03_cancellation_rate_by_category.png",
    "04_weekly_order_trends.png",
    "05_weekly_cancellation_trends.png",
    "06_order_status_distribution.png",
    "07_order_to_ship_duration_hist.png",
    "08_ship_to_delivery_duration_hist.png",
    "09_fulfillment_funnel.png",
)


def test_saved_figures_exist_and_are_valid_pngs() -> None:
    """Verify all 9 required PNG figures exist in reports/figures/."""
    for filename in EXPECTED_FIGURE_FILES:
        path = DEFAULT_FIGURES_DIR / filename
        assert path.is_file(), f"Missing Phase 6 figure: {path}"
        assert path.stat().st_size > 10_000, f"Unexpectedly small PNG: {path}"
        assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_reusable_chart_functions_handle_missing_and_empty_inputs(tmp_path: Path) -> None:
    """Verify chart functions handle NaN/negative/empty inputs cleanly."""
    region_df = pd.DataFrame(
        {
            "customer_region": ["Southeast", "South"],
            "total_orders": [100, 50],
            "cancelled_orders": [2, 1],
            "cancellation_rate_pct": [2.0, 2.0],
        }
    )
    cat_df = pd.DataFrame(
        {
            "product_category_clean": ["books", "toys"],
            "distinct_orders": [600, 700],
            "cancelled_orders": [6, 3],
            "cancellation_rate_pct": [1.0, 0.43],
        }
    )
    weekly_df = pd.DataFrame(
        {
            "purchase_week_start": ["2018-01-01", "2018-01-08"],
            "weekly_order_count": [100, 120],
            "cancelled_orders": [1, 2],
            "weekly_cancellation_rate_pct": [1.0, 1.6667],
            "is_mature_full_week": [True, True],
        }
    )
    status_df = pd.DataFrame(
        {
            "order_status": ["delivered", "shipped", "canceled"],
            "status_group": ["delivered", "incomplete", "canceled"],
            "distinct_orders": [90, 6, 4],
        }
    )
    orders_df = pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O3", "O4"],
            "order_status": ["delivered", "delivered", "shipped", "canceled"],
            "is_delivered": [True, True, False, False],
            "is_canceled": [False, False, False, True],
            "order_to_ship_days_clean": [2.0, np.nan, -1.0, 4.0],
            "ship_to_delivery_days_clean": [5.0, 7.0, np.nan, -2.0],
        }
    )

    chart_calls = [
        ("r1.png", plot_orders_by_region(region_df, tmp_path / "r1.png")),
        ("r2.png", plot_cancellation_rate_by_region(region_df, tmp_path / "r2.png")),
        ("c1.png", plot_cancellation_rate_by_category(cat_df, min_orders=500, save_path=tmp_path / "c1.png")),
        ("w1.png", plot_weekly_order_trends(weekly_df, tmp_path / "w1.png")),
        ("w2.png", plot_weekly_cancellation_trends(weekly_df, mature_only=True, save_path=tmp_path / "w2.png")),
        ("s1.png", plot_order_status_distribution(status_df, tmp_path / "s1.png")),
        ("d1.png", plot_order_to_ship_histogram(orders_df, tmp_path / "d1.png")),
        ("d2.png", plot_ship_to_delivery_histogram(orders_df, tmp_path / "d2.png")),
        ("f1.png", plot_fulfillment_funnel(orders_df, tmp_path / "f1.png")),
    ]

    for fname, fig in chart_calls:
        assert isinstance(fig, Figure)
        assert (tmp_path / fname).is_file()
        assert fig.axes[0].get_title() != ""
        plt.close(fig)

    # Duration histograms should exclude NaN and negative values from Valid n.
    fig_ots = plot_order_to_ship_histogram(orders_df)
    assert "Valid n = 2" in fig_ots.axes[0].get_title()
    plt.close(fig_ots)

    fig_std = plot_ship_to_delivery_histogram(orders_df)
    assert "Valid n = 2" in fig_std.axes[0].get_title()
    plt.close(fig_std)

    # Empty DataFrame safety check
    empty_fig = plot_orders_by_region(region_df.iloc[0:0])
    assert isinstance(empty_fig, Figure)
    plt.close(empty_fig)


def test_generate_all_phase6_figures_batch(tmp_path: Path) -> None:
    """Verify full dataset batch chart generation into an arbitrary output dir."""
    outputs = generate_all_phase6_figures(figures_dir=tmp_path)
    assert len(outputs) == 9
    for path in outputs.values():
        assert path.is_file()
        assert path.stat().st_size > 10_000

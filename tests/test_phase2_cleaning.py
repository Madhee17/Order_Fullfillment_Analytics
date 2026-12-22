"""Phase 2 tests verifying data cleaning, grain integrity, flags, and exports."""

from __future__ import annotations

import pandas as pd

from scripts.data_cleaning import (
    DEFAULT_PROCESSED_DIR,
    DEFAULT_RAW_DIR,
    DEFAULT_REPORT_PATH,
    classify_order_status,
)


def test_processed_outputs_and_quality_report_exist() -> None:
    """Verify all Phase 2 cleaned CSVs and quality report were generated."""
    expected_files = [
        DEFAULT_PROCESSED_DIR / "orders_cleaned.csv",
        DEFAULT_PROCESSED_DIR / "order_items_cleaned.csv",
        DEFAULT_PROCESSED_DIR / "order_category_analysis.csv",
        DEFAULT_REPORT_PATH,
    ]
    for path in expected_files:
        assert path.is_file(), f"Missing Phase 2 deliverable: {path}"
        assert path.stat().st_size > 0, f"Empty Phase 2 deliverable: {path}"


def test_orders_cleaned_grain_and_status_separation() -> None:
    """Verify 1 row per unique order_id and strict delivered/canceled/incomplete split."""
    raw_orders = pd.read_csv(DEFAULT_RAW_DIR / "olist_orders_dataset.csv")
    orders_clean = pd.read_csv(DEFAULT_PROCESSED_DIR / "orders_cleaned.csv")

    # Zero duplicate order counting after joining customers and aggregated items.
    assert len(orders_clean) == len(raw_orders) == 99_441
    assert orders_clean["order_id"].nunique() == 99_441
    assert orders_clean["order_id"].duplicated().sum() == 0

    # Status groups must be mutually exclusive and never classify incomplete as canceled.
    assert int(orders_clean["is_delivered"].sum()) == 96_478
    assert int(orders_clean["is_canceled"].sum()) == 625
    assert int(orders_clean["is_incomplete"].sum()) == 2_338
    assert (
        orders_clean["is_delivered"].astype(int)
        + orders_clean["is_canceled"].astype(int)
        + orders_clean["is_incomplete"].astype(int)
        == 1
    ).all()
    assert classify_order_status("shipped") == "incomplete"
    assert classify_order_status("unavailable") == "incomplete"
    assert classify_order_status("canceled") == "canceled"

    # All 27 Brazilian states mapped to a valid region (no Unknown).
    assert (orders_clean["customer_region"] != "Unknown").all()
    assert orders_clean["customer_region"].nunique() == 5


def test_negative_and_missing_durations_flagged_not_deleted() -> None:
    """Verify invalid durations are preserved in raw columns and excluded from clean KPIs."""
    orders_clean = pd.read_csv(DEFAULT_PROCESSED_DIR / "orders_cleaned.csv")

    # Negative sequence counts observed from raw timestamps.
    assert int(orders_clean["flag_approved_before_purchase"].sum()) == 0
    assert int(orders_clean["flag_carrier_before_purchase"].sum()) == 166
    assert int(orders_clean["flag_carrier_before_approved"].sum()) == 1_359
    assert int(orders_clean["flag_customer_before_carrier"].sum()) == 23
    assert int(orders_clean["flag_customer_before_approved"].sum()) == 61
    assert int(orders_clean["flag_customer_before_purchase"].sum()) == 0
    assert int(orders_clean["flag_non_delivered_with_delivery_date"].sum()) == 6

    # Clean duration averages exclude unavailable timestamps, negative values, and canceled orders.
    for col in (
        "order_to_ship_days_clean",
        "ship_to_delivery_days_clean",
        "total_delivery_days_clean",
    ):
        valid = orders_clean[col].dropna()
        assert (valid >= 0).all(), f"Negative clean duration found in {col}"

    assert int(orders_clean["order_to_ship_days_clean"].notna().sum()) == 97_417
    assert int(orders_clean["ship_to_delivery_days_clean"].notna().sum()) == 96_446
    assert int(orders_clean["total_delivery_days_clean"].notna().sum()) == 96_470
    assert (
        orders_clean.loc[orders_clean["is_canceled"], "order_to_ship_days_clean"]
        .isna()
        .all()
    )
    assert (
        orders_clean.loc[orders_clean["is_canceled"], "total_delivery_days_clean"]
        .isna()
        .all()
    )


def test_order_items_and_order_category_grains_and_translations() -> None:
    """Verify item-grain and order-category-grain tables prevent false order duplication."""
    items_clean = pd.read_csv(DEFAULT_PROCESSED_DIR / "order_items_cleaned.csv")
    order_cat = pd.read_csv(DEFAULT_PROCESSED_DIR / "order_category_analysis.csv")

    assert len(items_clean) == 112_650
    assert items_clean.duplicated(subset=["order_id", "order_item_id"]).sum() == 0
    assert items_clean["order_id"].nunique() == 98_666

    # Every (order_id, product_category_clean) pair is unique, and all 99,441 orders appear.
    assert order_cat.duplicated(subset=["order_id", "product_category_clean"]).sum() == 0
    assert order_cat["order_id"].nunique() == 99_441
    assert len(order_cat) == 100_245

    # Untranslated categories preserved explicitly; missing categories labeled 'uncategorized'.
    assert "pc_gamer" in set(items_clean["product_category_clean"])
    assert "portateis_cozinha_e_preparadores_de_alimentos" in set(
        items_clean["product_category_clean"]
    )
    assert "uncategorized" in set(items_clean["product_category_clean"])
    assert "no_item_records" in set(order_cat["product_category_clean"])

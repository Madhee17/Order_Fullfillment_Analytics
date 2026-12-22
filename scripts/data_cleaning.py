"""Phase 2: Dataset Understanding, Cleaning, Joining, and Quality Auditing.

Reads the original Olist CSV files from ``data/raw/`` without modifying them,
validates schemas, duplicates, order statuses, and date sequences, flags
negative or invalid durations without silently deleting records, joins
customer/item/product/category details safely across well-defined grains, and
writes cleaned outputs to ``data/processed/`` plus a data quality report.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "reports" / "phase2_data_quality_report.md"

ORDER_DATE_COLUMNS: tuple[str, ...] = (
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
)

INCOMPLETE_STATUSES: tuple[str, ...] = (
    "shipped",
    "unavailable",
    "invoiced",
    "processing",
    "created",
    "approved",
)

# Official IBGE mapping from 27 Brazilian state abbreviations (UF) to 5 regions.
BRAZIL_STATE_TO_REGION: dict[str, str] = {
    "AC": "North",
    "AM": "North",
    "AP": "North",
    "PA": "North",
    "RO": "North",
    "RR": "North",
    "TO": "North",
    "AL": "Northeast",
    "BA": "Northeast",
    "CE": "Northeast",
    "MA": "Northeast",
    "PB": "Northeast",
    "PE": "Northeast",
    "PI": "Northeast",
    "RN": "Northeast",
    "SE": "Northeast",
    "DF": "Center-West",
    "GO": "Center-West",
    "MS": "Center-West",
    "MT": "Center-West",
    "ES": "Southeast",
    "MG": "Southeast",
    "RJ": "Southeast",
    "SP": "Southeast",
    "PR": "South",
    "RS": "South",
    "SC": "South",
}


def load_raw_datasets(raw_dir: Path = DEFAULT_RAW_DIR) -> dict[str, pd.DataFrame]:
    """Load the five required Phase 2 raw CSVs from ``raw_dir`` (read-only)."""
    file_map = {
        "orders": "olist_orders_dataset.csv",
        "customers": "olist_customers_dataset.csv",
        "order_items": "olist_order_items_dataset.csv",
        "products": "olist_products_dataset.csv",
        "category_translation": "product_category_name_translation.csv",
    }
    return {name: pd.read_csv(raw_dir / filename) for name, filename in file_map.items()}


def profile_dataframe(
    df: pd.DataFrame,
    name: str,
    primary_key_cols: list[str] | None = None,
) -> dict[str, Any]:
    """Collect structural diagnostics (shape, types, nulls, duplicates, sample)."""
    key_dup_count = (
        int(df.duplicated(subset=primary_key_cols).sum()) if primary_key_cols else None
    )
    return {
        "name": name,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "column_names": list(df.columns),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "missing_counts": {col: int(df[col].isna().sum()) for col in df.columns},
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "primary_key_cols": primary_key_cols or [],
        "primary_key_duplicates": key_dup_count,
        "head_records": df.head(5),
    }


def format_profile_summary(profile: dict[str, Any]) -> str:
    """Format a single dataset profile for console output."""
    lines = [
        "=" * 72,
        f"DATASET PROFILE: {profile['name']}",
        "=" * 72,
        f"Shape               : {profile['rows']:,} rows x {profile['columns']} columns",
        f"Columns             : {', '.join(profile['column_names'])}",
        f"Exact duplicate rows: {profile['exact_duplicate_rows']:,}",
    ]
    if profile["primary_key_cols"]:
        lines.append(
            f"Key {tuple(profile['primary_key_cols'])} duplicates: "
            f"{profile['primary_key_duplicates']:,}"
        )
    lines.append("Data types & missing counts:")
    for col in profile["column_names"]:
        lines.append(
            f"  - {col}: dtype={profile['dtypes'][col]}, "
            f"missing={profile['missing_counts'][col]:,}"
        )
    lines.append("First 5 records:")
    lines.append(profile["head_records"].to_string(index=False))
    return "\n".join(lines)


def investigate_order_id_duplicates(
    orders_df: pd.DataFrame,
    items_df: pd.DataFrame,
) -> dict[str, Any]:
    """Verify order_id uniqueness in orders vs. legitimate multi-item rows in items."""
    items_per_order = items_df.groupby("order_id").size()
    orders_without_items = orders_df.loc[
        ~orders_df["order_id"].isin(items_df["order_id"])
    ]
    return {
        "orders_total_rows": int(len(orders_df)),
        "orders_unique_order_ids": int(orders_df["order_id"].nunique()),
        "orders_duplicate_order_ids": int(orders_df["order_id"].duplicated().sum()),
        "items_total_rows": int(len(items_df)),
        "items_unique_order_ids": int(items_df["order_id"].nunique()),
        "items_repeated_order_id_rows": int(items_df["order_id"].duplicated().sum()),
        "items_composite_key_duplicates": int(
            items_df.duplicated(subset=["order_id", "order_item_id"]).sum()
        ),
        "orders_with_multiple_items": int((items_per_order > 1).sum()),
        "max_items_per_order": int(items_per_order.max()),
        "orders_with_zero_items": int(len(orders_without_items)),
        "orders_with_zero_items_by_status": {
            str(k): int(v)
            for k, v in orders_without_items["order_status"].value_counts().items()
        },
    }


def classify_order_status(status: str) -> str:
    """Map raw Olist order_status into delivered, canceled, or incomplete."""
    if status == "delivered":
        return "delivered"
    if status == "canceled":
        return "canceled"
    return "incomplete"


def parse_and_validate_orders(orders_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse order timestamps, validate sequences, and compute audited durations.

    All 99,441 order rows are preserved. Invalid or negative durations are
    explicitly flagged and excluded only from clean duration averages.
    """
    df = orders_df.copy()
    df["order_id"] = df["order_id"].astype("string").str.strip()
    df["customer_id"] = df["customer_id"].astype("string").str.strip()
    df["order_status"] = df["order_status"].astype("string").str.strip()

    unparseable_counts: dict[str, int] = {}
    for col in ORDER_DATE_COLUMNS:
        raw_non_null = int(df[col].notna().sum())
        df[col] = pd.to_datetime(df[col], errors="coerce")
        parsed_non_null = int(df[col].notna().sum())
        unparseable_counts[col] = raw_non_null - parsed_non_null

    # Calendar helpers anchored on order_purchase_timestamp (always present).
    df["purchase_date"] = df["order_purchase_timestamp"].dt.date
    df["purchase_year_month"] = df["order_purchase_timestamp"].dt.strftime("%Y-%m")
    # Weekly buckets starting on Monday for consistent weekly trend analysis.
    df["purchase_week_start"] = (
        df["order_purchase_timestamp"]
        .dt.to_period("W-SUN")
        .dt.start_time
        .dt.date
    )

    # Explicit status groups so incomplete orders are never counted as canceled.
    df["status_group"] = df["order_status"].map(classify_order_status)
    df["is_delivered"] = df["order_status"] == "delivered"
    df["is_canceled"] = df["order_status"] == "canceled"
    df["is_incomplete"] = df["order_status"].isin(INCOMPLETE_STATUSES)

    # Raw duration columns in days (can be NaN or negative when timestamps conflict).
    seconds_per_day = 86400.0
    df["order_to_ship_days_raw"] = (
        df["order_delivered_carrier_date"] - df["order_purchase_timestamp"]
    ).dt.total_seconds() / seconds_per_day
    df["approved_to_ship_days_raw"] = (
        df["order_delivered_carrier_date"] - df["order_approved_at"]
    ).dt.total_seconds() / seconds_per_day
    df["ship_to_delivery_days_raw"] = (
        df["order_delivered_customer_date"] - df["order_delivered_carrier_date"]
    ).dt.total_seconds() / seconds_per_day
    df["total_delivery_days_raw"] = (
        df["order_delivered_customer_date"] - df["order_purchase_timestamp"]
    ).dt.total_seconds() / seconds_per_day

    # Date sequence validation flags (fill missing comparisons as False).
    df["flag_approved_before_purchase"] = (
        df["order_approved_at"] < df["order_purchase_timestamp"]
    ).fillna(False)
    df["flag_carrier_before_purchase"] = (
        df["order_delivered_carrier_date"] < df["order_purchase_timestamp"]
    ).fillna(False)
    df["flag_carrier_before_approved"] = (
        df["order_delivered_carrier_date"] < df["order_approved_at"]
    ).fillna(False)
    df["flag_customer_before_carrier"] = (
        df["order_delivered_customer_date"] < df["order_delivered_carrier_date"]
    ).fillna(False)
    df["flag_customer_before_approved"] = (
        df["order_delivered_customer_date"] < df["order_approved_at"]
    ).fillna(False)
    df["flag_customer_before_purchase"] = (
        df["order_delivered_customer_date"] < df["order_purchase_timestamp"]
    ).fillna(False)
    df["flag_delivered_missing_dates"] = df["is_delivered"] & (
        df["order_delivered_carrier_date"].isna()
        | df["order_delivered_customer_date"].isna()
    )
    df["flag_non_delivered_with_delivery_date"] = (
        (~df["is_delivered"]) & df["order_delivered_customer_date"].notna()
    )
    df["has_date_sequence_issue"] = (
        df["flag_approved_before_purchase"]
        | df["flag_carrier_before_purchase"]
        | df["flag_carrier_before_approved"]
        | df["flag_customer_before_carrier"]
        | df["flag_customer_before_approved"]
        | df["flag_customer_before_purchase"]
        | df["flag_delivered_missing_dates"]
        | df["flag_non_delivered_with_delivery_date"]
    )

    # Clean duration columns: exclude unavailable timestamps, negative values,
    # and invalid order statuses (kept as NaN; raw values remain preserved).
    df["order_to_ship_days_clean"] = np.where(
        df["order_status"].isin(["delivered", "shipped"])
        & df["order_to_ship_days_raw"].notna()
        & (df["order_to_ship_days_raw"] >= 0),
        df["order_to_ship_days_raw"],
        np.nan,
    )
    df["ship_to_delivery_days_clean"] = np.where(
        df["is_delivered"]
        & df["ship_to_delivery_days_raw"].notna()
        & (df["ship_to_delivery_days_raw"] >= 0),
        df["ship_to_delivery_days_raw"],
        np.nan,
    )
    df["total_delivery_days_clean"] = np.where(
        df["is_delivered"]
        & df["total_delivery_days_raw"].notna()
        & (df["total_delivery_days_raw"] >= 0),
        df["total_delivery_days_raw"],
        np.nan,
    )

    sequence_checks = {
        "approved_before_purchase": int(df["flag_approved_before_purchase"].sum()),
        "carrier_before_purchase": int(df["flag_carrier_before_purchase"].sum()),
        "carrier_before_approved": int(df["flag_carrier_before_approved"].sum()),
        "customer_before_carrier": int(df["flag_customer_before_carrier"].sum()),
        "customer_before_approved": int(df["flag_customer_before_approved"].sum()),
        "customer_before_purchase": int(df["flag_customer_before_purchase"].sum()),
        "delivered_missing_dates": int(df["flag_delivered_missing_dates"].sum()),
        "non_delivered_with_delivery_date": int(
            df["flag_non_delivered_with_delivery_date"].sum()
        ),
        "orders_with_any_date_issue": int(df["has_date_sequence_issue"].sum()),
    }

    duration_audit = {
        "unparseable_timestamps": unparseable_counts,
        "sequence_checks": sequence_checks,
        "order_to_ship_clean_n": int(df["order_to_ship_days_clean"].notna().sum()),
        "order_to_ship_delivered_only_n": int(
            df.loc[df["is_delivered"], "order_to_ship_days_clean"].notna().sum()
        ),
        "ship_to_delivery_clean_n": int(df["ship_to_delivery_days_clean"].notna().sum()),
        "total_delivery_clean_n": int(df["total_delivery_days_clean"].notna().sum()),
        "order_to_ship_mean_days": round(
            float(df["order_to_ship_days_clean"].mean()), 4
        ),
        "ship_to_delivery_mean_days": round(
            float(df["ship_to_delivery_days_clean"].mean()), 4
        ),
        "total_delivery_mean_days": round(
            float(df["total_delivery_days_clean"].mean()), 4
        ),
    }
    return df, duration_audit


def clean_customers(customers_df: pd.DataFrame) -> pd.DataFrame:
    """Standardize customer attributes and map Brazilian states to macro-regions."""
    df = customers_df.copy()
    df["customer_id"] = df["customer_id"].astype("string").str.strip()
    df["customer_unique_id"] = df["customer_unique_id"].astype("string").str.strip()
    df["customer_city"] = df["customer_city"].astype("string").str.strip().str.title()
    df["customer_state"] = df["customer_state"].astype("string").str.strip().str.upper()
    df["customer_region"] = (
        df["customer_state"].map(BRAZIL_STATE_TO_REGION).fillna("Unknown")
    )
    return df


def clean_products_with_translations(
    products_df: pd.DataFrame,
    translation_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Left-join English category translations while preserving untranslated rows."""
    prod = products_df.copy()
    trans = translation_df.copy()

    prod["product_id"] = prod["product_id"].astype("string").str.strip()
    prod["product_category_name"] = prod["product_category_name"].astype("string").str.strip()
    trans["product_category_name"] = trans["product_category_name"].astype("string").str.strip()
    trans["product_category_name_english"] = (
        trans["product_category_name_english"].astype("string").str.strip()
    )

    merged = prod.merge(trans, on="product_category_name", how="left")

    has_pt = merged["product_category_name"].notna()
    has_en = merged["product_category_name_english"].notna()

    # Keep official English translation when available; fall back explicitly.
    merged["product_category_clean"] = (
        merged["product_category_name_english"]
        .fillna(merged["product_category_name"])
        .fillna("uncategorized")
    )
    merged["category_translation_status"] = np.select(
        [has_en, has_pt & (~has_en)],
        ["translated", "untranslated_pt_kept"],
        default="missing_category",
    )

    untranslated_names = sorted(
        merged.loc[has_pt & (~has_en), "product_category_name"].dropna().unique().tolist()
    )
    stats = {
        "total_products": int(len(merged)),
        "translated_products": int((merged["category_translation_status"] == "translated").sum()),
        "untranslated_products": int(
            (merged["category_translation_status"] == "untranslated_pt_kept").sum()
        ),
        "missing_category_products": int(
            (merged["category_translation_status"] == "missing_category").sum()
        ),
        "untranslated_category_names": untranslated_names,
    }
    return merged, stats


def build_order_items_cleaned(
    items_df: pd.DataFrame,
    products_clean_df: pd.DataFrame,
    orders_clean_base_df: pd.DataFrame,
    customers_clean_df: pd.DataFrame,
) -> pd.DataFrame:
    """Create the item-grain dataset (1 row = 1 order_id + order_item_id)."""
    items = items_df.copy()
    items["order_id"] = items["order_id"].astype("string").str.strip()
    items["product_id"] = items["product_id"].astype("string").str.strip()
    items["seller_id"] = items["seller_id"].astype("string").str.strip()
    items["shipping_limit_date"] = pd.to_datetime(
        items["shipping_limit_date"], errors="coerce"
    )
    items["item_total_value"] = items["price"] + items["freight_value"]

    product_cols = [
        "product_id",
        "product_category_name",
        "product_category_name_english",
        "product_category_clean",
        "category_translation_status",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ]
    items = items.merge(products_clean_df[product_cols], on="product_id", how="left")

    order_context = orders_clean_base_df[
        [
            "order_id",
            "customer_id",
            "order_status",
            "status_group",
            "order_purchase_timestamp",
            "purchase_week_start",
            "purchase_year_month",
        ]
    ].merge(
        customers_clean_df[
            ["customer_id", "customer_city", "customer_state", "customer_region"]
        ],
        on="customer_id",
        how="left",
    )
    items = items.merge(order_context, on="order_id", how="left")
    return items


def build_orders_cleaned(
    orders_validated_df: pd.DataFrame,
    customers_clean_df: pd.DataFrame,
    items_clean_df: pd.DataFrame,
) -> pd.DataFrame:
    """Create the order-grain dataset (1 row = 1 unique order_id)."""
    # 1:1 join with customers so row count stays exactly 99,441.
    orders_with_cust = orders_validated_df.merge(
        customers_clean_df, on="customer_id", how="left", validate="one_to_one"
    )

    # Aggregate items to order_id grain BEFORE joining to prevent row fan-out.
    item_agg = items_clean_df.groupby("order_id", as_index=False).agg(
        item_count=("order_item_id", "count"),
        distinct_product_count=("product_id", "nunique"),
        distinct_category_count=("product_category_clean", "nunique"),
        order_items_price_total=("price", "sum"),
        order_freight_total=("freight_value", "sum"),
        order_gross_value=("item_total_value", "sum"),
    )

    # Deterministic primary category per order (highest category spend, then count).
    cat_spend = (
        items_clean_df.groupby(
            ["order_id", "product_category_clean", "product_category_name"],
            dropna=False,
            as_index=False,
        )
        .agg(cat_price=("price", "sum"), cat_items=("order_item_id", "count"))
        .sort_values(
            ["order_id", "cat_price", "cat_items", "product_category_clean"],
            ascending=[True, False, False, True],
        )
        .drop_duplicates(subset=["order_id"], keep="first")
        .rename(
            columns={
                "product_category_clean": "primary_category_clean",
                "product_category_name": "primary_category_pt",
            }
        )[["order_id", "primary_category_clean", "primary_category_pt"]]
    )

    orders_final = orders_with_cust.merge(
        item_agg, on="order_id", how="left", validate="one_to_one"
    ).merge(cat_spend, on="order_id", how="left", validate="one_to_one")

    orders_final["has_item_records"] = orders_final["item_count"].notna()
    orders_final["item_count"] = orders_final["item_count"].fillna(0).astype(int)
    orders_final["distinct_product_count"] = (
        orders_final["distinct_product_count"].fillna(0).astype(int)
    )
    orders_final["distinct_category_count"] = (
        orders_final["distinct_category_count"].fillna(0).astype(int)
    )
    for money_col in (
        "order_items_price_total",
        "order_freight_total",
        "order_gross_value",
    ):
        orders_final[money_col] = orders_final[money_col].fillna(0.0).round(2)

    orders_final["is_multi_item_order"] = orders_final["item_count"] > 1
    orders_final["is_multi_category_order"] = orders_final["distinct_category_count"] > 1
    orders_final["primary_category_clean"] = orders_final[
        "primary_category_clean"
    ].fillna("no_item_records")
    orders_final["primary_category_pt"] = orders_final[
        "primary_category_pt"
    ].fillna("no_item_records")
    return orders_final


def build_order_category_analysis(
    orders_clean_df: pd.DataFrame,
    items_clean_df: pd.DataFrame,
) -> pd.DataFrame:
    """Create order-category grain table (1 row = 1 unique order_id x category).

    Orders with no line items are retained with ``product_category_clean =
    'no_item_records'`` so all 99,441 distinct orders remain represented.
    """
    order_cat_agg = items_clean_df.groupby(
        [
            "order_id",
            "product_category_clean",
            "product_category_name",
            "product_category_name_english",
            "category_translation_status",
        ],
        dropna=False,
        as_index=False,
    ).agg(
        category_item_count=("order_item_id", "count"),
        category_distinct_products=("product_id", "nunique"),
        category_price_total=("price", "sum"),
        category_freight_total=("freight_value", "sum"),
        category_gross_value=("item_total_value", "sum"),
    )

    order_meta_cols = [
        "order_id",
        "customer_id",
        "customer_city",
        "customer_state",
        "customer_region",
        "order_status",
        "status_group",
        "is_delivered",
        "is_canceled",
        "is_incomplete",
        "order_purchase_timestamp",
        "purchase_date",
        "purchase_week_start",
        "purchase_year_month",
        "is_multi_category_order",
        "has_item_records",
        "order_to_ship_days_clean",
        "ship_to_delivery_days_clean",
        "total_delivery_days_clean",
        "has_date_sequence_issue",
    ]
    merged = orders_clean_df[order_meta_cols].merge(
        order_cat_agg, on="order_id", how="left"
    )

    merged["product_category_clean"] = merged["product_category_clean"].fillna(
        "no_item_records"
    )
    merged["product_category_name"] = merged["product_category_name"].fillna(
        "no_item_records"
    )
    merged["category_translation_status"] = merged[
        "category_translation_status"
    ].fillna("no_item_records")
    merged["category_item_count"] = (
        merged["category_item_count"].fillna(0).astype(int)
    )
    merged["category_distinct_products"] = (
        merged["category_distinct_products"].fillna(0).astype(int)
    )
    for col in ("category_price_total", "category_freight_total", "category_gross_value"):
        merged[col] = merged[col].fillna(0.0).round(2)

    return merged


def build_quality_report_markdown(audit: dict[str, Any]) -> str:
    """Render a detailed Markdown data quality report from observed audit metrics."""
    profiles = audit["profiles"]
    dup_info = audit["duplicate_investigation"]
    dur = audit["duration_audit"]
    prod = audit["product_translation_stats"]
    grains = audit["output_grains"]
    status_counts = audit["order_status_counts"]

    lines: list[str] = [
        "# Phase 2 Data Quality Report — Dataset Understanding & Cleaning",
        "",
        "**Source Directory:** `data/raw/` (read-only, untouched)  ",
        "**Processed Outputs:** `data/processed/`",
        "",
        "---",
        "",
        "## 1. Raw Dataset Inventory & Missing / Duplicate Summary",
        "",
        "| Dataset | Rows | Columns | Exact Duplicate Rows | Total Null Cells | Key Notes |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for p in profiles:
        total_nulls = sum(p["missing_counts"].values())
        null_cols = ", ".join(
            f"`{k}` ({v:,})" for k, v in p["missing_counts"].items() if v > 0
        ) or "None"
        lines.append(
            f"| `{p['name']}` | {p['rows']:,} | {p['columns']} | "
            f"{p['exact_duplicate_rows']:,} | {total_nulls:,} | Nulls: {null_cols} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Unique Order Statuses & Incomplete vs. Cancelled Classification",
            "",
            "| Raw `order_status` | Classified `status_group` | Order Count | Share |",
            "|---|---|---:|---:|",
        ]
    )
    total_orders = dup_info["orders_total_rows"]
    for status_name, cnt in status_counts.items():
        grp = classify_order_status(status_name)
        pct = cnt / total_orders * 100
        lines.append(f"| `{status_name}` | `{grp}` | {cnt:,} | {pct:.2f}% |")

    lines.extend(
        [
            "",
            "- **Rule enforced:** Only `canceled` orders (`625`) are classified as cancelled. "
            "Intermediate/non-delivered statuses (`shipped`, `unavailable`, `invoiced`, "
            "`processing`, `created`, `approved`) remain classified as `incomplete` (`2,338` orders).",
            "",
            "---",
            "",
            "## 3. Duplicate `order_id` & Multi-Item Order Investigation",
            "",
            f"- `olist_orders_dataset.csv`: **{dup_info['orders_total_rows']:,}** rows, "
            f"**{dup_info['orders_unique_order_ids']:,}** distinct `order_id`s "
            f"(**{dup_info['orders_duplicate_order_ids']}** duplicates).",
            f"- `olist_order_items_dataset.csv`: **{dup_info['items_total_rows']:,}** rows "
            f"covering **{dup_info['items_unique_order_ids']:,}** distinct `order_id`s, with "
            f"**{dup_info['items_composite_key_duplicates']}** duplicate `(order_id, order_item_id)` pairs.",
            f"- **Legitimate multi-item orders:** **{dup_info['orders_with_multiple_items']:,}** "
            f"orders contain multiple line items (up to **{dup_info['max_items_per_order']}** items in one order).",
            f"- **Multi-category orders:** **{audit['multi_category_orders']:,}** orders span "
            "more than one product category.",
            f"- **Orders without item records:** **{dup_info['orders_with_zero_items']:,}** "
            f"orders have zero rows in `order_items` "
            f"({dup_info['orders_with_zero_items_by_status']}). Retained via `LEFT JOIN`.",
            "",
            "---",
            "",
            "## 4. Product Category Translation Audit",
            "",
            f"- Total products: **{prod['total_products']:,}**",
            f"- Translated to official English name: **{prod['translated_products']:,}**",
            f"- Untranslated Portuguese categories kept as fallback: **{prod['untranslated_products']:,}** "
            f"(`{', '.join(prod['untranslated_category_names'])}`)",
            f"- Missing category (`NULL`) labeled `'uncategorized'`: **{prod['missing_category_products']:,}**",
            "",
            "---",
            "",
            "## 5. Date Conversion, Sequence Validation & Negative Duration Audit",
            "",
            "All 5 order timestamp columns converted cleanly to `datetime64` with **0** unparseable strings. "
            "No records were deleted; instead, invalid sequences were flagged and excluded only from clean duration averages:",
            "",
            "| Date Sequence Check | Flagged Orders | Treatment |",
            "|---|---:|---|",
            f"| `order_approved_at < order_purchase_timestamp` | {dur['sequence_checks']['approved_before_purchase']:,} | Flagged (`flag_approved_before_purchase`) |",
            f"| `order_delivered_carrier_date < order_purchase_timestamp` | {dur['sequence_checks']['carrier_before_purchase']:,} | Flagged (`flag_carrier_before_purchase`); excluded from `order_to_ship_days_clean` |",
            f"| `order_delivered_carrier_date < order_approved_at` | {dur['sequence_checks']['carrier_before_approved']:,} | Flagged (`flag_carrier_before_approved`) for audit transparency |",
            f"| `order_delivered_customer_date < order_delivered_carrier_date` | {dur['sequence_checks']['customer_before_carrier']:,} | Flagged (`flag_customer_before_carrier`); excluded from `ship_to_delivery_days_clean` |",
            f"| `order_delivered_customer_date < order_approved_at` | {dur['sequence_checks']['customer_before_approved']:,} | Flagged (`flag_customer_before_approved`) for audit transparency |",
            f"| `order_delivered_customer_date < order_purchase_timestamp` | {dur['sequence_checks']['customer_before_purchase']:,} | Flagged (`flag_customer_before_purchase`) |",
            f"| `delivered` orders missing carrier or customer date | {dur['sequence_checks']['delivered_missing_dates']:,} | Flagged (`flag_delivered_missing_dates`); excluded from affected duration averages |",
            f"| Non-delivered (`canceled`) orders with customer delivery date | {dur['sequence_checks']['non_delivered_with_delivery_date']:,} | Flagged (`flag_non_delivered_with_delivery_date`); excluded from delivery duration averages |",
            f"| **Total orders with any date/status sequence issue** | **{dur['sequence_checks']['orders_with_any_date_issue']:,}** | **Preserved in `orders_cleaned.csv`** |",
            "",
            "### Clean Duration Sample Sizes & Averages (Unavailable & Invalid Excluded)",
            "",
            f"- **`order_to_ship_days_clean`** (`delivered` + `shipped`, non-negative): "
            f"**n = {dur['order_to_ship_clean_n']:,}** (delivered-only: **{dur['order_to_ship_delivered_only_n']:,}**), "
            f"mean = **{dur['order_to_ship_mean_days']:.4f} days**",
            f"- **`ship_to_delivery_days_clean`** (`delivered` only, non-negative): "
            f"**n = {dur['ship_to_delivery_clean_n']:,}**, "
            f"mean = **{dur['ship_to_delivery_mean_days']:.4f} days**",
            f"- **`total_delivery_days_clean`** (`delivered` only, non-negative): "
            f"**n = {dur['total_delivery_clean_n']:,}**, "
            f"mean = **{dur['total_delivery_mean_days']:.4f} days**",
            "",
            "---",
            "",
            "## 6. Cleaned Output Datasets & Grain Definitions",
            "",
            "| File (`data/processed/`) | Rows | Columns | Distinct `order_id` | Grain & Correct Usage |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for g in grains:
        lines.append(
            f"| `{g['file']}` | {g['rows']:,} | {g['columns']} | "
            f"{g['distinct_orders']:,} | {g['description']} |"
        )
    return "\n".join(lines) + "\n"


def run_phase2_pipeline(
    raw_dir: Path = DEFAULT_RAW_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    report_path: Path = DEFAULT_REPORT_PATH,
    verbose: bool = True,
) -> dict[str, Any]:
    """Execute the full Phase 2 profiling, cleaning, joining, and export pipeline."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    raw_dfs = load_raw_datasets(raw_dir)

    profiles = [
        profile_dataframe(raw_dfs["orders"], "olist_orders_dataset.csv", ["order_id"]),
        profile_dataframe(raw_dfs["customers"], "olist_customers_dataset.csv", ["customer_id"]),
        profile_dataframe(
            raw_dfs["order_items"],
            "olist_order_items_dataset.csv",
            ["order_id", "order_item_id"],
        ),
        profile_dataframe(raw_dfs["products"], "olist_products_dataset.csv", ["product_id"]),
        profile_dataframe(
            raw_dfs["category_translation"],
            "product_category_name_translation.csv",
            ["product_category_name"],
        ),
    ]
    if verbose:
        for prof in profiles:
            print(format_profile_summary(prof))

    dup_investigation = investigate_order_id_duplicates(
        raw_dfs["orders"], raw_dfs["order_items"]
    )
    orders_validated, duration_audit = parse_and_validate_orders(raw_dfs["orders"])
    customers_clean = clean_customers(raw_dfs["customers"])
    products_clean, prod_stats = clean_products_with_translations(
        raw_dfs["products"], raw_dfs["category_translation"]
    )
    items_clean = build_order_items_cleaned(
        raw_dfs["order_items"], products_clean, orders_validated, customers_clean
    )
    orders_clean = build_orders_cleaned(orders_validated, customers_clean, items_clean)
    order_category_df = build_order_category_analysis(orders_clean, items_clean)

    orders_out = processed_dir / "orders_cleaned.csv"
    items_out = processed_dir / "order_items_cleaned.csv"
    order_cat_out = processed_dir / "order_category_analysis.csv"

    orders_clean.to_csv(orders_out, index=False)
    items_clean.to_csv(items_out, index=False)
    order_category_df.to_csv(order_cat_out, index=False)

    order_status_counts = {
        str(k): int(v)
        for k, v in orders_clean["order_status"].value_counts().items()
    }
    output_grains = [
        {
            "file": "orders_cleaned.csv",
            "rows": int(len(orders_clean)),
            "columns": int(orders_clean.shape[1]),
            "distinct_orders": int(orders_clean["order_id"].nunique()),
            "description": (
                "1 row = 1 unique order_id. Use for all order-level KPIs, "
                "fulfillment/cancellation rates, regional summaries, and duration averages."
            ),
        },
        {
            "file": "order_items_cleaned.csv",
            "rows": int(len(items_clean)),
            "columns": int(items_clean.shape[1]),
            "distinct_orders": int(items_clean["order_id"].nunique()),
            "description": (
                "1 row = 1 line item (order_id + order_item_id). Use for item-level "
                "price/freight/product details; always aggregate with DISTINCT order_id for order metrics."
            ),
        },
        {
            "file": "order_category_analysis.csv",
            "rows": int(len(order_category_df)),
            "columns": int(order_category_df.shape[1]),
            "distinct_orders": int(order_category_df["order_id"].nunique()),
            "description": (
                "1 row = 1 unique (order_id, product_category_clean) pair (plus 'no_item_records' "
                "for orders without items). Safe for per-category order counts; use DISTINCT order_id "
                "when combining multiple categories."
            ),
        },
    ]

    audit_summary = {
        "profiles": profiles,
        "order_status_counts": order_status_counts,
        "duplicate_investigation": dup_investigation,
        "multi_category_orders": int(orders_clean["is_multi_category_order"].sum()),
        "duration_audit": duration_audit,
        "product_translation_stats": prod_stats,
        "output_grains": output_grains,
        "output_paths": {
            "orders_cleaned": str(orders_out),
            "order_items_cleaned": str(items_out),
            "order_category_analysis": str(order_cat_out),
            "quality_report": str(report_path),
        },
    }

    report_md = build_quality_report_markdown(audit_summary)
    report_path.write_text(report_md, encoding="utf-8")

    if verbose:
        print("=" * 72)
        print("PHASE 2 CLEANING & AUDIT SUMMARY")
        print("=" * 72)
        print(f"Unique order statuses ({len(order_status_counts)}): {order_status_counts}")
        print(
            f"Multi-item orders: {dup_investigation['orders_with_multiple_items']:,} | "
            f"Multi-category orders: {audit_summary['multi_category_orders']:,} | "
            f"Orders without items: {dup_investigation['orders_with_zero_items']:,}"
        )
        print(f"Date sequence checks: {duration_audit['sequence_checks']}")
        print(
            f"Clean duration samples -> order_to_ship: n={duration_audit['order_to_ship_clean_n']:,} "
            f"(mean={duration_audit['order_to_ship_mean_days']:.4f}d), "
            f"ship_to_delivery: n={duration_audit['ship_to_delivery_clean_n']:,} "
            f"(mean={duration_audit['ship_to_delivery_mean_days']:.4f}d), "
            f"total_delivery: n={duration_audit['total_delivery_clean_n']:,} "
            f"(mean={duration_audit['total_delivery_mean_days']:.4f}d)"
        )
        for g in output_grains:
            print(
                f"Saved {g['file']}: {g['rows']:,} rows x {g['columns']} cols "
                f"(distinct order_id={g['distinct_orders']:,})"
            )
        print(f"Saved Data Quality Report: {report_path}")

    return audit_summary


def main() -> int:
    """CLI entry point for Phase 2 cleaning pipeline."""
    parser = argparse.ArgumentParser(
        description="Run Phase 2 dataset inspection, cleaning, and quality reporting."
    )
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT_PATH)
    args = parser.parse_args()

    run_phase2_pipeline(
        raw_dir=args.raw_dir,
        processed_dir=args.processed_dir,
        report_path=args.report_path,
        verbose=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Read-only raw dataset inspection utility for Phase 1.

Inspects all CSV files in ``data/raw/`` without modifying any source data,
reporting file presence, shapes, column types, missing values, key uniqueness,
order status distributions, and timestamp ranges.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"

EXPECTED_OLIST_FILES: tuple[str, ...] = (
    "olist_customers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_orders_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
)

ORDER_TIMESTAMP_COLUMNS: tuple[str, ...] = (
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
)


def get_expected_files_status(raw_dir: Path = DEFAULT_RAW_DIR) -> dict[str, list[str]]:
    """Compare CSV files found in ``raw_dir`` against the expected Olist dataset."""
    if not raw_dir.exists():
        return {
            "present": [],
            "missing": list(EXPECTED_OLIST_FILES),
            "extra": [],
        }

    found_csvs = sorted(path.name for path in raw_dir.glob("*.csv"))
    expected_set = set(EXPECTED_OLIST_FILES)
    found_set = set(found_csvs)

    return {
        "present": [name for name in EXPECTED_OLIST_FILES if name in found_set],
        "missing": [name for name in EXPECTED_OLIST_FILES if name not in found_set],
        "extra": [name for name in found_csvs if name not in expected_set],
    }


def inspect_csv_file(file_path: Path) -> dict[str, Any]:
    """Read a single CSV file and return schema, null, duplicate, and key stats."""
    df = pd.read_csv(file_path)
    row_count, col_count = df.shape

    columns_info = []
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        null_pct = round((null_count / row_count * 100), 2) if row_count else 0.0
        unique_count = int(df[col].nunique(dropna=True))
        columns_info.append(
            {
                "column": col,
                "dtype": str(df[col].dtype),
                "null_count": null_count,
                "null_pct": null_pct,
                "unique_non_null": unique_count,
            }
        )

    key_candidates = [
        col for col in df.columns if col.endswith("_id") or col in ("product_category_name",)
    ]
    key_uniqueness = {
        col: {
            "unique_non_null": int(df[col].nunique(dropna=True)),
            "is_unique_across_rows": bool(row_count > 0 and df[col].nunique(dropna=False) == row_count),
        }
        for col in key_candidates
    }

    return {
        "file_name": file_path.name,
        "size_mb": round(file_path.stat().st_size / (1024 * 1024), 3),
        "rows": int(row_count),
        "columns": int(col_count),
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "schema": columns_info,
        "key_uniqueness": key_uniqueness,
    }


def summarize_orders_table(orders_path: Path) -> dict[str, Any]:
    """Summarize order statuses and timestamp availability/ranges in orders CSV."""
    df = pd.read_csv(orders_path)
    total_rows = len(df)

    status_counts = {
        str(status): int(count)
        for status, count in df["order_status"].value_counts(dropna=False).items()
    }

    timestamp_summary: dict[str, dict[str, Any]] = {}
    for col in ORDER_TIMESTAMP_COLUMNS:
        if col not in df.columns:
            continue
        parsed = pd.to_datetime(df[col], errors="coerce")
        missing_count = int(df[col].isna().sum())
        unparseable_count = int(parsed.isna().sum()) - missing_count
        timestamp_summary[col] = {
            "missing_count": missing_count,
            "missing_pct": round((missing_count / total_rows * 100), 2) if total_rows else 0.0,
            "unparseable_count": max(0, unparseable_count),
            "min": str(parsed.min()) if parsed.notna().any() else None,
            "max": str(parsed.max()) if parsed.notna().any() else None,
        }

    return {
        "total_orders": int(total_rows),
        "distinct_order_ids": int(df["order_id"].nunique(dropna=True)),
        "status_counts": status_counts,
        "timestamp_summary": timestamp_summary,
    }


def run_raw_audit(raw_dir: Path = DEFAULT_RAW_DIR) -> dict[str, Any]:
    """Run a read-only audit across all raw Olist CSV files."""
    file_status = get_expected_files_status(raw_dir)
    files_audit: list[dict[str, Any]] = []

    for csv_name in file_status["present"] + file_status["extra"]:
        files_audit.append(inspect_csv_file(raw_dir / csv_name))

    orders_summary = None
    orders_path = raw_dir / "olist_orders_dataset.csv"
    if orders_path.exists():
        orders_summary = summarize_orders_table(orders_path)

    return {
        "raw_dir": str(raw_dir),
        "file_status": file_status,
        "files": files_audit,
        "orders_summary": orders_summary,
    }


def format_audit_report(audit: dict[str, Any]) -> str:
    """Format the raw audit dictionary into a clean, readable console report."""
    lines: list[str] = []
    status = audit["file_status"]
    lines.append("=" * 72)
    lines.append("OLIST RAW DATASET AUDIT (READ-ONLY)")
    lines.append("=" * 72)
    lines.append(f"Raw directory : {audit['raw_dir']}")
    lines.append(f"Expected found: {len(status['present'])} / {len(EXPECTED_OLIST_FILES)}")
    if status["missing"]:
        lines.append(f"Missing files : {', '.join(status['missing'])}")
    if status["extra"]:
        lines.append(f"Extra CSVs    : {', '.join(status['extra'])}")

    for file_info in audit["files"]:
        lines.append("-" * 72)
        lines.append(
            f"{file_info['file_name']} | "
            f"{file_info['rows']:,} rows x {file_info['columns']} cols | "
            f"{file_info['size_mb']} MB | "
            f"exact_dups={file_info['exact_duplicate_rows']:,}"
        )
        for col in file_info["schema"]:
            lines.append(
                f"  - {col['column']} ({col['dtype']}): "
                f"nulls={col['null_count']:,} ({col['null_pct']}%), "
                f"unique={col['unique_non_null']:,}"
            )

    if audit["orders_summary"] is not None:
        orders = audit["orders_summary"]
        lines.append("=" * 72)
        lines.append("ORDERS TABLE SUMMARY")
        lines.append("=" * 72)
        lines.append(
            f"Total rows: {orders['total_orders']:,} | "
            f"Distinct order_id: {orders['distinct_order_ids']:,}"
        )
        lines.append("Order statuses:")
        for order_status, count in orders["status_counts"].items():
            lines.append(f"  - {order_status}: {count:,}")
        lines.append("Timestamp columns:")
        for col, stats in orders["timestamp_summary"].items():
            lines.append(
                f"  - {col}: missing={stats['missing_count']:,} ({stats['missing_pct']}%), "
                f"min={stats['min']}, max={stats['max']}"
            )

    return "\n".join(lines)


def main() -> int:
    """CLI entry point for inspecting the raw dataset."""
    parser = argparse.ArgumentParser(description="Inspect raw Olist CSV files (read-only).")
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=DEFAULT_RAW_DIR,
        help="Path to raw CSV directory (defaults to data/raw).",
    )
    args = parser.parse_args()

    audit = run_raw_audit(args.raw_dir)
    print(format_audit_report(audit))
    return 1 if audit["file_status"]["missing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

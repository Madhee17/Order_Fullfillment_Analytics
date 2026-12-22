"""Phase 1 tests verifying raw dataset presence, immutability, and schema."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from scripts.inspect_raw_data import (
    DEFAULT_RAW_DIR,
    EXPECTED_OLIST_FILES,
    PROJECT_ROOT,
    format_audit_report,
    get_expected_files_status,
    inspect_csv_file,
    run_raw_audit,
    summarize_orders_table,
)

EXPECTED_COLUMNS_BY_FILE: dict[str, list[str]] = {
    "olist_customers_dataset.csv": [
        "customer_id",
        "customer_unique_id",
        "customer_zip_code_prefix",
        "customer_city",
        "customer_state",
    ],
    "olist_geolocation_dataset.csv": [
        "geolocation_zip_code_prefix",
        "geolocation_lat",
        "geolocation_lng",
        "geolocation_city",
        "geolocation_state",
    ],
    "olist_order_items_dataset.csv": [
        "order_id",
        "order_item_id",
        "product_id",
        "seller_id",
        "shipping_limit_date",
        "price",
        "freight_value",
    ],
    "olist_order_payments_dataset.csv": [
        "order_id",
        "payment_sequential",
        "payment_type",
        "payment_installments",
        "payment_value",
    ],
    "olist_order_reviews_dataset.csv": [
        "review_id",
        "order_id",
        "review_score",
        "review_comment_title",
        "review_comment_message",
        "review_creation_date",
        "review_answer_timestamp",
    ],
    "olist_orders_dataset.csv": [
        "order_id",
        "customer_id",
        "order_status",
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "olist_products_dataset.csv": [
        "product_id",
        "product_category_name",
        "product_name_lenght",
        "product_description_lenght",
        "product_photos_qty",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ],
    "olist_sellers_dataset.csv": [
        "seller_id",
        "seller_zip_code_prefix",
        "seller_city",
        "seller_state",
    ],
    "product_category_name_translation.csv": [
        "product_category_name",
        "product_category_name_english",
    ],
}


def test_all_expected_raw_files_present() -> None:
    """Verify all 9 expected Olist CSV files exist in data/raw/."""
    status = get_expected_files_status(DEFAULT_RAW_DIR)
    assert status["missing"] == []
    assert len(status["present"]) == len(EXPECTED_OLIST_FILES)


def test_raw_files_are_non_empty_with_expected_columns() -> None:
    """Verify each raw CSV file has non-zero rows and its exact expected columns."""
    for file_name, expected_cols in EXPECTED_COLUMNS_BY_FILE.items():
        file_path = Path(DEFAULT_RAW_DIR) / file_name
        assert file_path.exists(), f"Missing raw file: {file_path}"
        assert file_path.stat().st_size > 0, f"Empty raw file: {file_path}"

        header_df = pd.read_csv(file_path, nrows=5)
        assert list(header_df.columns) == expected_cols


def test_orders_table_primary_key_and_status_counts() -> None:
    """Verify order_id uniqueness and exact observed order status totals."""
    orders_path = DEFAULT_RAW_DIR / "olist_orders_dataset.csv"
    summary = summarize_orders_table(orders_path)

    assert summary["total_orders"] == 99_441
    assert summary["distinct_order_ids"] == 99_441
    assert sum(summary["status_counts"].values()) == 99_441
    assert summary["status_counts"]["delivered"] == 96_478
    assert summary["status_counts"]["canceled"] == 625


def test_inspect_csv_file_and_report_formatting() -> None:
    """Verify inspect_csv_file and format_audit_report work end-to-end on real files."""
    translation_info = inspect_csv_file(
        DEFAULT_RAW_DIR / "product_category_name_translation.csv"
    )
    assert translation_info["rows"] == 71
    assert translation_info["columns"] == 2
    assert translation_info["key_uniqueness"]["product_category_name"]["is_unique_across_rows"]

    audit = run_raw_audit(DEFAULT_RAW_DIR)
    report = format_audit_report(audit)
    assert "Expected found: 9 / 9" in report
    assert "ORDERS TABLE SUMMARY" in report


def test_required_project_directories_exist() -> None:
    """Verify all Phase 1 project directories exist."""
    expected_dirs = [
        "data/raw",
        "data/processed",
        "notebooks",
        "scripts",
        "sql",
        "database",
        "dashboard",
        "reports",
        "documentation",
        "tests",
    ]
    for rel_path in expected_dirs:
        assert (PROJECT_ROOT / rel_path).is_dir(), f"Missing directory: {rel_path}"


def test_phase1_deliverables_and_dependencies_available() -> None:
    """Verify Phase 1 files exist and required Python packages are importable."""
    expected_files = [
        "requirements.txt",
        ".gitignore",
        "README.md",
        "pyproject.toml",
        "scripts/inspect_raw_data.py",
        "documentation/dataset_documentation.md",
        "reports/phase1_completion_report.md",
    ]
    for rel_path in expected_files:
        assert (PROJECT_ROOT / rel_path).is_file(), f"Missing file: {rel_path}"

    import importlib

    for module_name in [
        "pandas",
        "numpy",
        "matplotlib",
        "seaborn",
        "streamlit",
        "sqlalchemy",
        "jupyter",
        "pytest",
        "openpyxl",
    ]:
        importlib.import_module(module_name)

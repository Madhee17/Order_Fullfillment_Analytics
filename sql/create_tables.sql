-- Phase 4: SQLite Schema Creation Script
-- Creates normalized tables with primary keys, foreign keys, check constraints,
-- and analytical indexes for database/orders.db.

PRAGMA foreign_keys = ON;

-- Drop in child-to-parent order so schema recreation is idempotent.
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id              TEXT PRIMARY KEY,
    customer_unique_id       TEXT NOT NULL,
    customer_zip_code_prefix INTEGER NOT NULL,
    customer_city            TEXT NOT NULL,
    customer_state           TEXT NOT NULL,
    customer_region          TEXT NOT NULL
);

CREATE TABLE products (
    product_id                    TEXT PRIMARY KEY,
    product_category_name         TEXT,
    product_category_name_english TEXT,
    product_category_clean        TEXT NOT NULL,
    category_translation_status   TEXT NOT NULL,
    product_weight_g              REAL,
    product_length_cm             REAL,
    product_height_cm             REAL,
    product_width_cm              REAL
);

CREATE TABLE orders (
    order_id                       TEXT PRIMARY KEY,
    customer_id                    TEXT NOT NULL UNIQUE,
    order_status                   TEXT NOT NULL,
    status_group                   TEXT NOT NULL CHECK (status_group IN ('delivered', 'canceled', 'incomplete')),
    is_delivered                   INTEGER NOT NULL CHECK (is_delivered IN (0, 1)),
    is_canceled                    INTEGER NOT NULL CHECK (is_canceled IN (0, 1)),
    is_incomplete                  INTEGER NOT NULL CHECK (is_incomplete IN (0, 1)),
    order_purchase_timestamp       TEXT NOT NULL,
    order_approved_at              TEXT,
    order_delivered_carrier_date   TEXT,
    order_delivered_customer_date  TEXT,
    order_estimated_delivery_date  TEXT NOT NULL,
    purchase_date                  TEXT NOT NULL,
    purchase_week_start            TEXT NOT NULL,
    purchase_year_month            TEXT NOT NULL,
    order_to_ship_days_raw         REAL,
    ship_to_delivery_days_raw      REAL,
    total_delivery_days_raw        REAL,
    order_to_ship_days_clean       REAL,
    ship_to_delivery_days_clean    REAL,
    total_delivery_days_clean      REAL,
    has_date_sequence_issue        INTEGER NOT NULL CHECK (has_date_sequence_issue IN (0, 1)),
    has_item_records               INTEGER NOT NULL CHECK (has_item_records IN (0, 1)),
    item_count                     INTEGER NOT NULL,
    distinct_product_count         INTEGER NOT NULL,
    distinct_category_count        INTEGER NOT NULL,
    order_items_price_total        REAL NOT NULL,
    order_freight_total            REAL NOT NULL,
    order_gross_value              REAL NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

CREATE TABLE order_items (
    order_id            TEXT NOT NULL,
    order_item_id       INTEGER NOT NULL,
    product_id          TEXT NOT NULL,
    seller_id           TEXT NOT NULL,
    shipping_limit_date TEXT NOT NULL,
    price               REAL NOT NULL,
    freight_value       REAL NOT NULL,
    item_total_value    REAL NOT NULL,
    PRIMARY KEY (order_id, order_item_id),
    FOREIGN KEY (order_id) REFERENCES orders (order_id),
    FOREIGN KEY (product_id) REFERENCES products (product_id)
);

CREATE INDEX idx_customers_region ON customers (customer_region);
CREATE INDEX idx_customers_state ON customers (customer_state);
CREATE INDEX idx_products_category ON products (product_category_clean);
CREATE INDEX idx_orders_status ON orders (order_status);
CREATE INDEX idx_orders_status_group ON orders (status_group);
CREATE INDEX idx_orders_purchase_ts ON orders (order_purchase_timestamp);
CREATE INDEX idx_orders_week_start ON orders (purchase_week_start);
CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_product_id ON order_items (product_id);

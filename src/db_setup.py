from pathlib import Path
import duckdb

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_CSV_DIR = BASE_DIR / "raw_csv"
DB_PATH = BASE_DIR / "data" / "olist_ecommerce.duckdb"

# Maps clean table names to the standard Olist CSV filenames
CSV_FILES = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}


def setup_database() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))

    print(f"Connected to DuckDB at: {DB_PATH}")
    loaded_count = 0

    for table_name, file_name in CSV_FILES.items():
        csv_path = RAW_CSV_DIR / file_name
        if not csv_path.exists():
            print(f"Skipping '{table_name}': missing file {file_name}")
            continue

        # Escape single quotes in path just in case
        safe_path = str(csv_path).replace("'", "''")
        con.execute(
            f"""
            CREATE OR REPLACE TABLE {table_name} AS
            SELECT * FROM read_csv_auto('{safe_path}', header=True);
            """
        )
        row_count = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        print(f"Loaded '{table_name}' ({row_count:,} rows)")
        loaded_count += 1

    # Convert order timestamp columns to proper TIMESTAMP type if orders table exists
    tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
    if "orders" in tables:
        con.execute(
            """
            ALTER TABLE orders
            ALTER COLUMN order_purchase_timestamp TYPE TIMESTAMP;
            """
        )

    # Create a clean semantic view for valid (non-canceled, non-unavailable) sales
    if {"orders", "order_items", "products", "customers"}.issubset(tables):
        con.execute(
            """
            CREATE OR REPLACE VIEW vw_sales_summary AS
            SELECT
                o.order_id,
                o.customer_id,
                c.customer_city,
                c.customer_state,
                o.order_status,
                CAST(o.order_purchase_timestamp AS TIMESTAMP) AS order_purchase_timestamp,
                oi.product_id,
                p.product_category_name,
                oi.seller_id,
                oi.price,
                oi.freight_value,
                (oi.price + oi.freight_value) AS total_item_value
            FROM orders o
            JOIN order_items oi ON o.order_id = oi.order_id
            LEFT JOIN products p ON oi.product_id = p.product_id
            LEFT JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.order_status NOT IN ('canceled', 'unavailable');
            """
        )
        print("Created view 'vw_sales_summary'")

    con.close()
    print(f"Done! Loaded {loaded_count} tables.")


if __name__ == "__main__":
    setup_database()
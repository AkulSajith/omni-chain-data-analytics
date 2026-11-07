PRAGMA foreign_keys = ON;
CREATE TABLE dim_date (
    date_key TEXT PRIMARY KEY, year INTEGER NOT NULL, month INTEGER NOT NULL,
    day INTEGER NOT NULL, weekday INTEGER NOT NULL
);
CREATE TABLE dim_product (
    product_id TEXT PRIMARY KEY, description TEXT NOT NULL,
    description_variants INTEGER NOT NULL, nonstandard_code INTEGER NOT NULL,
    category TEXT NOT NULL DEFAULT ''
);
CREATE TABLE dim_customer (customer_id TEXT PRIMARY KEY);
CREATE TABLE fact_order (
    order_id TEXT PRIMARY KEY, customer_id TEXT REFERENCES dim_customer,
    transaction_date TEXT NOT NULL, date_key TEXT NOT NULL REFERENCES dim_date,
    country TEXT NOT NULL, is_cancellation INTEGER NOT NULL
);
CREATE TABLE fact_transaction (
    source_row INTEGER PRIMARY KEY, order_id TEXT NOT NULL REFERENCES fact_order,
    product_id TEXT NOT NULL REFERENCES dim_product, description TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity != 0),
    unit_price TEXT NOT NULL, line_revenue TEXT NOT NULL,
    sale_eligible INTEGER NOT NULL CHECK(sale_eligible IN (0,1))
);
CREATE INDEX transaction_order_idx ON fact_transaction(order_id);
CREATE INDEX transaction_product_idx ON fact_transaction(product_id);
CREATE VIEW sales_transactions AS
SELECT t.source_row, o.order_id, COALESCE(o.customer_id, '') AS customer_id,
       t.product_id, p.category, '' AS channel, o.transaction_date,
       t.quantity, t.unit_price, t.line_revenue, t.description, o.country,
       o.is_cancellation, p.nonstandard_code
FROM fact_transaction t JOIN fact_order o USING(order_id)
JOIN dim_product p USING(product_id) WHERE t.sale_eligible = 1;

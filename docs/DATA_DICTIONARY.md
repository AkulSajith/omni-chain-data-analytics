# Retail data dictionary — contract version 1

Source and cleaning policy: [DATA_PIPELINE.md](DATA_PIPELINE.md).
Physical schema: [`pipeline/schema.sql`](../pipeline/schema.sql).
All CSV files are UTF-8 with headers; blanks represent missing text/IDs. All monetary
values are in GBP, as decimal strings. Customer identifiers are source pseudonymous
IDs, not proof of irreversible anonymization; keep all source-derived row-level
outputs local and out of Git.

## Source columns

| UCI field | Meaning | Normalized field |
|---|---|---|
| InvoiceNo | Invoice identifier; C prefix denotes cancellation | order_id |
| StockCode | Product identifier, including nonstandard source codes | product_id |
| Description | Line-level product text; may vary for the same code | description |
| Quantity | Signed integral number of units | quantity |
| InvoiceDate | Source-local date and time; timezone unspecified | transaction_date |
| UnitPrice | GBP price per unit | unit_price |
| CustomerID | Source customer identifier; may be missing | customer_id |
| Country | Customer residence, not store/channel | country |

## Staging and dashboard-compatible sales export

`staging/transactions.csv` has one accepted, distinct normalized source line per row.
`curated/transactions.csv` has the same columns, restricted to `sale_eligible=1`.

| Field | Type | Definition |
|---|---|---|
| source_row | integer | 1-based source record position including header (first data row = 2); stable within source checksum |
| order_id | string | Invoice ID, not a globally unique ID across unrelated datasets |
| customer_id | string or blank | Integral source customer ID; no imputation |
| product_id | string | Trimmed source stock code |
| category | blank string | Unavailable in source; never inferred |
| channel | blank string | Unavailable at row level; never inferred |
| transaction_date | ISO timestamp | Naive source-local timestamp with seconds |
| quantity | signed integer | Original valid units; negative quantities preserved in staging |
| unit_price | decimal string | Nonnegative GBP per unit, up to six fractional places |
| line_revenue | decimal string | Exact quantity × unit_price; signed invoiced value, not profit |
| description | string or blank | Original normalized line text, not overwritten by dimension label |
| country | string or blank | Source customer residence |
| is_cancellation | 0/1 integer | Case-insensitive C invoice prefix |
| nonstandard_code | 0/1 integer | Stock code fails five-digit-plus-optional-letters syntax; not a product classifier |

## Warehouse tables and curated table CSVs

| Table | Grain and primary key | Other fields and relationships |
|---|---|---|
| dim_date | One observed calendar day; date_key (ISO date) | year, month (1–12), day, weekday (Monday=0); not a dense calendar |
| dim_product | One product_id | description = first nonempty accepted description in source order; description_variants = count of distinct nonempty accepted descriptions; nonstandard_code; category blank |
| dim_customer | One known customer_id | ID only; no contact details or guessed demographics |
| fact_order | One accepted order_id | customer_id nullable FK → dim_customer; transaction_date; date_key FK → dim_date; country; is_cancellation |
| fact_transaction | One accepted source_row | order_id FK → fact_order; product_id FK → dim_product; description; signed quantity; unit_price; line_revenue; sale_eligible |
| sales_transactions | View, same line grain as facts | Joins facts and dimensions; positive quantity/price and non-cancellation only |

`fact_order` contains both sales invoices and cancellation invoices. Counting it
without filtering does **not** yield sales order count. No order monetary total is
stored, avoiding a second conflicting definition; compute from the chosen facts.
Customer country lives at order grain because the same customer can have different
countries over time. Product labels use deterministic first-known values; this is
not a slowly changing product dimension. Cancellation IDs are not linked to a
guessed original order. SQLite enforces fact foreign keys during loading.

## Rejection report and manifest

`staging/rejections.csv`: `source_row` and `reason`; duplicate rows are listed here
but counted separately from invalid/conflicting rows. Retrieve original details
from the immutable raw source. It deliberately excludes copied customer data.

`manifest.json`: contract_version, source_name, source_sha256, source_url, data_kind,
row_limit, currency, counts, rejection_reasons, warnings, signed_line_value,
positive_sales_line_value, outputs_sha256. Fixture source_url is null. Warning
counts overlap and apply to accepted rows only.

Required reconciliation:

```text
input_rows = accepted_rows + duplicate_rows + rejected_rows
sales_rows <= accepted_rows
```

Reports contain control totals for validation, not customer/basket analysis.

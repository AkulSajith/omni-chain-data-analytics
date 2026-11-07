# H&M retail data dictionary — contract version 2

Source, access terms, and cleaning assumptions: [DATA_PIPELINE.md](DATA_PIPELINE.md).
The source files are Kaggle competition data and must remain local. All values in
`unit_price` and `line_revenue` are normalized price units, with no currency.

## Source mapping

| Source | Normalized field | Meaning |
|---|---|---|
| `transactions_train.t_dat` | `transaction_date` | Purchase date, ISO `YYYY-MM-DD` |
| `transactions_train.customer_id` | `customer_id` | Pseudonymous source customer key |
| `transactions_train.article_id` | `product_id` | H&M article/SKU key |
| `transactions_train.price` | `unit_price`, `line_revenue` | Normalized price value, not currency; quantity is assumed to be 1 |
| `transactions_train.sales_channel_id` | `channel` | `1` → `in_store`; `2` → `online` |
| `articles.product_group_name` | `category` | H&M product group; `Uncategorized` if article lookup is missing |
| `articles.prod_name` | `description` | Product name, when present |

The source has no receipt ID or quantity. `order_id` is constructed as
`customer_id|transaction_date|sales_channel_id`, an explicitly approximate
customer-day-channel basket key. Different receipts may be combined. `country` is
blank because no country is available on the transaction row. Cancellations and
returns are not represented, so all accepted source rows are marked eligible; this
must not be described as net sales.

## Curated export fields

| Field | Definition |
|---|---|
| `source_row` | 1-based data row position in `transactions_train.csv`, with first data row = 2 |
| `order_id` | Customer-date-channel basket proxy; not a source receipt ID |
| `customer_id` | Source pseudonymous customer key |
| `product_id` | Article ID, retained as text |
| `category` | Product group joined from article metadata |
| `channel` | `in_store` or `online` |
| `transaction_date` | ISO calendar date |
| `quantity` | Constant 1; source has no quantity field |
| `unit_price` | Original normalized price value as decimal text; no currency |
| `line_revenue` | Same normalized price value for this one-item source row; relative sales index only |
| `description` | Article product name when present |
| `country` | Blank; source transaction has no country |
| `is_cancellation` | Constant 0; cancellation/return status is not supplied |
| `nonstandard_code` | Constant 0; H&M article IDs are not UCI stock-code syntax |
| `sale_eligible` | Constant 1 for accepted rows; does not imply net sales or return reconciliation |

## Manifest

The adapter writes source-file SHA-256 checksums, row counts, rejection reasons,
unmatched article count, channel mapping, order-grain and value-unit assumptions,
and the output CSV checksum. Prefix samples must not be treated as representative
population results. Keep the manifest and all other generated data local under the
same Kaggle access restrictions as the source.

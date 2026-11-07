# Dashboard data contract

The executive dashboard is available at `/dashboard`. It reads curated line-item transactions through
`GET /api/dashboard/summary` and does not use demo numbers.

## Transaction export

By default, the API reads `data/curated/transactions.csv`. Set `DASHBOARD_TRANSACTIONS_PATH` to use another
local path. `DASHBOARD_CURRENCY` controls the displayed currency (defaults to `INR`); the dashboard does not
perform exchange-rate conversion. The data pipeline should export UTF-8 CSV with these columns:

| Column | Meaning |
|---|---|
| `order_id` | Stable order or invoice identifier |
| `customer_id` | Stable anonymized customer identifier; blank values are excluded from customer counts |
| `product_id` | Stable product or SKU identifier |
| `category` | Product category; blank values are shown as `Uncategorized` |
| `channel` | Sales channel; blank values are shown as `Unspecified` |
| `transaction_date` | ISO date or timestamp; the first ten characters are treated as the calendar date |
| `quantity` | Cleaned net units for the line item |
| `unit_price` | Unit price in the dataset currency |
| `line_revenue` | Optional cleaned line revenue; if absent, the dashboard calculates `quantity × unit_price` |

The pipeline owns cancellation handling, returns, currency normalization, deduplication, privacy treatment and
the meaning of each exported field. The UCI pipeline's curated CSV contains positive invoiced sales before returns,
not net revenue, profit or reconciled accounting sales. The dashboard labels this measure as sales value. All prices
in a report must use the configured currency. The dashboard does not infer a missing channel or customer value.

## Query filters

`GET /api/dashboard/summary` accepts optional `start_date`, `end_date`, `channel` and `category` query values.
Dates use `YYYY-MM-DD`. Invalid dates and reversed ranges return HTTP 422. If the curated export is missing or
invalid, the API returns HTTP 503 with an explanatory message; the dashboard shows that state without mock data.

The response includes KPIs, daily revenue, category performance, channel performance, available filter options,
association rules and a forecast state. Orders are distinct `order_id` values; average order value is revenue
divided by distinct orders. Customers are distinct non-empty `customer_id` values in the filtered rows.
The approved UCI source contains no category or channel values, so its dashboard category/channel breakdowns must
be treated as unavailable rather than as measured omnichannel or merchandise segments.

## Basket analysis

The dashboard optionally reads `data/analytics/association_rules.json`, configurable with
`DASHBOARD_ASSOCIATIONS_PATH`. It must be a JSON list of rules containing `antecedents`, `consequents`,
`support`, `confidence` and `lift`. Antecedents and consequents can be lists or strings. The dashboard displays
the first ten rules supplied by the analytics pipeline and does not calculate or alter the metrics.

## Forecasting

The forecast panel remains unavailable until the team publishes an evaluated forecast. A future forecast API
should include the target period, baseline/model identity, validation split and metrics; the UI must not turn
single observations or assumptions into predicted values.

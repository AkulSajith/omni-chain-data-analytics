# Dashboard data contract

The dashboard at `/dashboard` reads local curated line items from
`DASHBOARD_TRANSACTIONS_PATH` and does not use demo values. The selected H&M source
uses normalized price units, not currency; set `DASHBOARD_CURRENCY` blank and
`DASHBOARD_VALUE_UNIT=normalized price units`.

## Transaction export

The H&M pipeline writes `data/runs/hm/curated/transactions.csv` with the shared
fields documented in [DATA_DICTIONARY.md](DATA_DICTIONARY.md). The price sum is a
relative index from normalized prices. The dashboard must not show a currency sign
or call it actual revenue. `category` is the H&M `product_group_name` and `channel`
is `in_store` or `online`.

The source has no receipt IDs or quantity. `order_id` is a customer-date-channel
basket proxy and `quantity` is assumed as one per item row. Dashboard order/basket
counts and average basket values inherit that limitation. No returns or costs are
supplied, so the displayed sum is not net sales or profit.

## Filters and response

`GET /api/dashboard/summary` accepts optional `start_date`, `end_date`, `channel`,
and `category`. Dates use `YYYY-MM-DD`; invalid dates and reversed ranges return
HTTP 422. Missing/invalid input returns HTTP 503 with an explanatory message.
Response `currency` may be null; `value_unit` identifies a noncurrency measure.

The response contains KPIs, daily value series, category/channel breakdowns,
available filter options, association rules, and forecast status. Customers count
distinct nonempty source customer IDs. The dashboard does not infer channel or
category values.

## Basket analysis

The dashboard optionally reads `data/analytics/association_rules.json`, configured
with `DASHBOARD_ASSOCIATIONS_PATH`. It displays the first ten rules from the
analytics command. Rules are based on customer-date-channel basket proxies, not
source receipt IDs.

## Forecasting

Forecast remains unavailable until an evaluated forecast is published. A forecast
should identify its target period, baseline/model, validation split, and metrics.

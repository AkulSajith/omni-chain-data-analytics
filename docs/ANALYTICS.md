# Retail analytics methods

The analytics commands consume the pipeline's curated positive-sales export. Run
them from the repository root after creating `data/runs/full/curated/transactions.csv`:

```powershell
python -m analytics.customer --input data/runs/full/curated/transactions.csv --output data/analytics/customer_rfm.csv --assumed-future-months 12
python -m analytics.basket --input data/runs/full/curated/transactions.csv --output data/analytics/association_rules.json
```

Outputs remain under ignored `data/` paths and must not be committed. The customer
command also writes `customer_rfm.summary.json`; the basket command writes
`association_rules.summary.json` with the sample counts and thresholds. Customer IDs
are source identifiers; do not publish customer-level rows in the project report.

## RFM and customer value scenario

`analytics.customer` aggregates at customer level. Recency is calendar days since
the last positive-sales invoice as of the selected reference date. If `--as-of` is
omitted, it is the day after the latest transaction date in the file. Frequency is
the count of distinct invoices, and monetary value is the exact `Decimal` sum of
positive `line_revenue` values. Rows with blank customer IDs are excluded from the
customer table and counted in the printed summary. It also excludes rows marked
ineligible or as cancellations. The positive-sales monetary value can still include
nonstandard product-code lines such as postage; it is not merchandise-only revenue.

Each metric receives a relative 1–5 score using the midpoint percentile rank of
the value among customers. Recency is reverse-scored so smaller day counts score
higher. Tied values receive the same score. The segment labels use fixed rules over
recency and frequency scores: Champions, Loyal customers, Potential loyalists, New
customers, At risk, Hibernating, Needs attention, or Regular customers. They are
descriptive heuristics, not learned behavioral classes.

The CSV includes `ltv_scenario_sales`, calculated as historical monthly positive
sales since the customer's first observed month multiplied by the required
`--assumed-future-months` value. For example, `12` means “what if that observed
monthly sales pace continued for 12 more months?” It is not a predicted lifetime
value. The source has no margin, acquisition cost, churn probability, discount rate,
or reconciled returns, so this output is not profit, CLV, or a retention forecast.
Use the printed summary and this limitation in any presentation.

## Pairwise basket analysis

`analytics.basket` treats each distinct invoice as one transaction and counts each
product at most once per invoice. By default, it excludes nonstandard product codes
using the pipeline's `nonstandard_code` flag; when that column is absent it applies
the documented five-digit-plus-optional-letters syntax. This is only a syntax filter,
not a product classifier. Use `--include-nonstandard` for a sensitivity run and
explain any fees or adjustments that remain.

It mines frequent pairs (Apriori itemsets of size two) and emits both directions
of a rule when they meet thresholds. The default minimum support is 0.5% of eligible
invoices, minimum confidence 20%, and minimum lift 1.0. Metrics are:

- `support(A → B) = invoices containing A and B / eligible invoices`
- `confidence(A → B) = invoices containing A and B / invoices containing A`
- `lift(A → B) = confidence(A → B) / support(B)`

Rules are sorted by lift, confidence, and support, then written as a JSON list at
`data/analytics/association_rules.json`, which the dashboard can read directly.
Lift and co-occurrence do not show causation, recommendation quality, substitution,
or current demand. Basket completeness is also limited by the pipeline's documented
deduplication and row-rejection decisions.

## Dataset limits

The selected UCI Online Retail source is one UK online retailer's historical
2010–2011 invoice data in GBP. It has no POS, store, or per-line sales-channel field,
and no authoritative product-category field. These analyses therefore do not
measure omnichannel performance, category performance, contemporary retail demand,
profitability, or customer lifetime value.

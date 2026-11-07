# Retail analytics methods

The analytics commands consume the H&M adapter's curated transaction CSV. Follow
the data-access and local-only instructions in [DATA_PIPELINE.md](DATA_PIPELINE.md).

```powershell
python -m analytics.customer --input data/runs/hm/curated/transactions.csv --output data/analytics/customer_rfm.csv --assumed-future-months 12 --currency "" --value-unit "normalized price units"
python -m analytics.basket --input data/runs/hm/curated/transactions.csv --output data/analytics/association_rules.json
```

Outputs remain under ignored `data/` paths and must not be committed. Customer IDs
are source identifiers; do not publish customer-level rows. Review Kaggle terms
before sharing any data-derived artifacts.

## RFM and customer value scenario

`analytics.customer` aggregates by source customer ID. Recency is calendar days
since the last observed item row. Frequency counts distinct customer-date-channel
basket proxies because the source has no receipt IDs. Monetary value is the sum of
normalized price values, not currency, revenue, or profit. The optional
`ltv_scenario_sales` is only historical average monthly normalized price value
multiplied by an assumed future-month count. It is not predicted lifetime value.
The source provides no disclosed currency, margin, acquisition cost, churn
probability, discount rate, or return reconciliation.

Each RFM metric receives a relative 1–5 score using midpoint percentile ranks.
Recency is reverse-scored; tied values receive the same score. Segment labels are
fixed heuristics, not learned behavioral classes.

## Pairwise basket analysis

`analytics.basket` counts each product at most once per basket proxy. Since a basket
is keyed by customer, date, and channel rather than an actual order, different
receipts can be combined and the resulting association rules are approximate. They
are co-occurrence measures, not recommendation quality, causation, substitution,
or future demand.

The algorithm mines pairs (itemsets of size two) and emits both directions when
they meet thresholds. Default minimum support is 0.5%, confidence 20%, and lift 1.0.

- `support(A → B) = baskets containing A and B / eligible baskets`
- `confidence(A → B) = baskets containing A and B / baskets containing A`
- `lift(A → B) = confidence(A → B) / support(B)`

Rules are sorted by lift, confidence, and support, then written to
`data/analytics/association_rules.json` for the dashboard.

## Dataset limits

H&M supplies real in-store and online channel labels and article product groups,
which allow channel/category comparisons for H&M's historical fashion transactions.
It is a single retailer and category taxonomy. Prices are normalized with no
currency; no profit, geographic store attributes, quantity, receipt ID, or returns
are available. Conclusions must stay within these limits.

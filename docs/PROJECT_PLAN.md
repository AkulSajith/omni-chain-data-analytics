# Omni Chain project plan

## Objective

Build a defensible omnichannel retail analytics platform that converts transaction-level retail data into
reproducible KPIs, customer insights, basket associations, demand forecasts and dashboard views.

## Current baseline

The imported OmniPrice prototype provides a FastAPI application, a price-page parser, a simple web interface,
SQLite tracking and an optional WhatsApp gateway. It does **not** yet provide a retail warehouse, market-basket
analysis, customer LTV, evaluated demand forecasting, semantic search or an executive analytics dashboard.

## Delivery phases

### Phase 1 — Foundation and governance (Akul)

- Reproducible Python and Node setup
- Safe environment template and secret handling
- Working Docker definitions
- Honest unavailable states instead of fabricated values
- Tests, linting and continuous integration
- Team workflow, attribution and project roadmap

### Phase 2 — Data platform (Nihal)

- Select and document the approved transaction dataset
- Create raw, staging and curated layers
- Validate cancellations, missing identifiers, negative quantities and outliers
- Create product, customer, date and channel dimensions
- Create transaction/order fact tables
- Produce a data dictionary and repeatable ETL command

### Phase 3 — Analytics (Pranav)

- Executive revenue, order, customer and product KPIs
- RFM customer segmentation and documented LTV assumptions
- Apriori or FP-Growth market-basket analysis
- Support, confidence and lift evaluation
- Reproducible analysis modules plus concise findings

### Phase 4 — Dashboard and integration (Varun)

- Executive overview and drill-down views
- Time, customer, product, category and channel filters
- Customer segment and basket-association views
- Forecast visualization with uncertainty and evaluation context
- Loading, empty and failure states
- API contract and integration tests

### Phase 5 — Forecasting and final evaluation (team)

- Establish naive and seasonal baselines
- Use time-aware train/validation/test splits
- Evaluate with MAE, RMSE and an appropriate percentage metric
- Compare models rather than reporting one result
- Document data leakage controls and limitations
- Prepare report, demonstration and contribution evidence

## Definition of done

A feature is complete only when its code is reproducible, inputs are documented, tests pass, results are
traceable to real data, limitations are stated, and a reviewed pull request has been merged.

## Non-goals for the first milestone

- Claiming production-grade security or availability
- Treating search snippets as verified product prices
- Producing price forecasts from a single observation
- Implementing every technology in the original idea before the analytical core works
- Storing real customer contact details in the repository

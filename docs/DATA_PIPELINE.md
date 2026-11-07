# Retail data pipeline

## Approved source and cost policy

This workflow uses **only free-to-access data and free, open-source local software**.
Do not introduce paid datasets, paid APIs, subscriptions, paid hosting, or services
that require billing to run it. The imported application's optional AI services are
not part of this workflow and are not called by the pipeline or its tests.

The project user approved UCI **Online Retail** and its local download on 6 November
2026. Source: Chen, D. (2015), Online Retail, UCI Machine Learning Repository,
<https://doi.org/10.24432/C5BW33>. Dataset page:
<https://archive.ics.uci.edu/dataset/352/online+retail>.
Dataset licence: **CC BY 4.0**, separate from the repository's Apache 2.0 code licence.

The source contains 541,909 line-item records from a UK non-store retailer,
1 December 2010 through 9 December 2011, in GBP. The workbook is about 22.6 MB.
It includes wholesale customers and is historical, not representative of current
retail generally. There are **no store, POS, product category, or per-row channel
fields**. Blank category/channel compatibility columns do not create omnichannel
evidence. Country describes customer residence, not store location. No exchange
rate conversion is performed. No cost, margin, acquisition spend, or customer
lifetime is supplied; revenue alone is not profit or a defensible predicted LTV.

## Setup and data acquisition

Use Python 3.11 or 3.12. Everything runs on your own computer; no account, API key,
cloud warehouse, or payment is required. From the repository root:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pipeline.download
```

For pipeline-only use, install `requirements-pipeline.txt` instead. The downloader
uses the official UCI ZIP, extracts only `Online Retail.xlsx`, and verifies SHA-256:

```text
43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d
```

A repeated download reuses a matching file. A different existing file or changed
upstream checksum causes an error; it is never silently overwritten. Alternatively,
download the workbook from the source page into `data/raw/` and verify this hash.
Raw data, warehouse files, run outputs, local environments, and caches stay outside
Git. The small committed CSV in `tests/fixtures/` is hand-authored synthetic data,
not an extract of customers from the source.

## Run the three layers

```powershell
# Synthetic correctness example (not real business results)
.venv\Scripts\python.exe -m pipeline.retail --input tests/fixtures/retail_synthetic.csv --output data/runs/fixture --fixture

# Quick smoke test on the first 1,000 raw records
.venv\Scripts\python.exe -m pipeline.retail --input "data/raw/Online Retail.xlsx" --output data/runs/sample --limit 1000

# Full approved workbook
.venv\Scripts\python.exe -m pipeline.retail --input "data/raw/Online Retail.xlsx" --output data/runs/full
```

Use a **new output directory** for each rerun, for example `data/runs/full-2`.
Existing output directories are refused to preserve work. Identical source and
options generate identical CSVs and manifests; SQLite file bytes are not promised
to match. The input is streamed; duplicate detection and joins use local SQLite.

1. **Raw:** the immutable local workbook and its source checksum.
2. **Staging:** `staging/transactions.csv` contains normalized, validated,
   deduplicated signed line items. `staging/rejections.csv` contains source row
   numbers and reasons, including duplicate references; the raw workbook preserves
   the original values for inspection.
3. **Curated:** `warehouse.sqlite` contains date/product/customer dimensions,
   order and transaction facts, and a positive-sales view. The `curated/` directory
   exports each table plus a dashboard-compatible `transactions.csv` sales view.

`manifest.json` is the completion marker. It contains the source SHA-256, input
kind, row limit, GBP currency, row reconciliation, overlapping warning counts,
rejection reasons, signed/sales line-value control totals and hashes for all CSVs.
It is written only after foreign key, database integrity, row reconciliation and
unchanged-source checks pass. A failed run may leave diagnostic files but no
manifest: do not consume that directory. Choose another directory after fixing it.
Do not publish a directory until the command finishes successfully.

`--limit` is a prefix smoke test, not random sampling. It may truncate an invoice
and must never be used for population findings or complete-order analytics.
`--fixture` explicitly labels synthetic data. Ordinary input must be the approved
dataset or its faithful ISO-dated CSV conversion; the generic reader does not
authenticate arbitrary files as UCI. Check the manifest's source checksum.

## Validation and cleaning contract (version 1)

- Require exactly the eight source headers in their documented order. XLSX must
  contain one worksheet. CSV dates must use ISO format; ambiguous day/month strings
  are rejected. Preserve source-local naive timestamps; no timezone is invented.
- Trim text. Preserve product/order string IDs (including leading zeroes and
  cancellation prefixes). Normalize integral numeric Excel customer IDs to strings.
  Missing customer IDs stay blank in exports and NULL in order foreign keys.
  Present customer IDs must be positive integers. Never impute a customer.
- Require a nonempty order/product, finite nonzero integral quantity within signed
  32-bit range, and finite nonnegative price up to 1 billion GBP with at most six
  decimal places. These numeric bounds guard malformed input, not ordinary outliers.
  Missing/invalid timestamps, malformed numerics, negative prices and zero quantities
  are rejected with source-row references.
- A case-insensitive `C` invoice prefix denotes cancellation. Preserve its negative
  quantities and values; positive quantities on cancellation invoices are rejected.
  Other negative quantities are retained as signed adjustments, not silently
  interpreted as matched returns. There is no original-sale linkage in the source.
- Remove repeat normalized line items (all business fields identical, decimal
  representations canonicalized), keeping the first source row. This is an explicit
  assumption: the source has no line ID, so indistinguishable legitimate repeated
  lines could be removed. Report duplicates separately; do not aggregate them.
- After row validation/deduplication, reject every remaining row of any invoice
  whose customer ID, full timestamp, or country conflicts. Blank versus populated
  values count as conflicting. Do not arbitrarily pick one customer for an order.
  Row-level validation can remove individual lines from otherwise accepted orders;
  rejected records must be reviewed before claiming original basket completeness.
- Keep zero-price rows, blank descriptions/countries and unusually large valid
  prices/quantities in signed facts. Report each separately. Values above 10,000 GBP
  or absolute quantity above 10,000 are warning thresholds, not exclusion rules.
- Flag product codes outside `\d{5}[A-Za-z]*` as `nonstandard_code=1`. This is a
  syntax warning, **not** an authoritative merchandise classifier. Postage, fees,
  discounts or other adjustments may occur. They remain visible; analysts must
  explicitly justify merchandise filters before product/basket interpretation.
- Store money as decimal strings and multiply with Python `Decimal`. Do not round
  each line to pennies or use binary floats. SQLite `SUM` on these strings coerces
  to floating point; use `Decimal` in downstream code for exact financial sums.
- `sale_eligible=1` means quantity > 0, price > 0, and no cancellation prefix.
  The sales export is **positive invoiced line value before returns**, not net
  revenue, profit, or fully reconciled accounting sales. It retains missing-customer
  sales, nonstandard product codes and valid outliers. The signed fact export
  includes negative adjustments/cancellations and zero-price records.

## Handoff to analytics and dashboard

See [DATA_DICTIONARY.md](DATA_DICTIONARY.md) for grains, keys and fields.
Pranav should explicitly choose signed facts or positive sales and document any
further filters. Customer analysis must exclude blank customer IDs, not convert
them into one customer. No segmentation, LTV, basket rules or forecasts are built
by this pipeline.

The sales CSV follows the dashboard contract in
[`DASHBOARD_DATA_CONTRACT.md`](DASHBOARD_DATA_CONTRACT.md). The dashboard is available
on `main`; its default local configuration points at the full pipeline export and
the analytics association-rules output. For an alternate run directory, configure:

```powershell
$env:DASHBOARD_TRANSACTIONS_PATH = "data/runs/full/curated/transactions.csv"
$env:DASHBOARD_CURRENCY = "GBP"
```

The source currency is GBP. The dashboard labels the measure as positive invoiced
sales value before returns. Category/channel remain blank in this source and must not
be reported as actual category or omnichannel comparisons; the dashboard displays
explicit unavailable-value labels. The pipeline does not infer them.

## Verification

```powershell
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m pytest
```

Tests exercise exact money, source IDs, invalid values, missing customers, duplicate
lines, signed cancellations, conflicting invoices, CSV/XLSX reading, empty sources,
foreign keys, deterministic outputs, and preservation of prior files. They use
synthetic data and make no paid API calls. Full-run aggregate evidence is recorded
in [PIPELINE_VALIDATION.md](PIPELINE_VALIDATION.md); generated row-level files remain local.

# Pipeline validation evidence

Executed locally on 6 November 2026 using Python 3.12.14, openpyxl 3.1.5,
pytest 9.2.0 and Ruff 0.17.4. No paid service, API key, or hosted compute was used.
Commands and definitions are in [DATA_PIPELINE.md](DATA_PIPELINE.md).

## Full approved source

Input: UCI `Online Retail.xlsx`, SHA-256
`43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d`.
These are observed ETL control totals, not synthetic business findings.

| Measure | Observed result |
|---|---:|
| Input rows | 541,909 |
| Accepted signed transaction rows | 533,319 |
| Duplicate normalized rows removed | 5,268 |
| Rejected rows | 3,322 |
| Rejected: inconsistent invoice metadata | 3,320 |
| Rejected: invalid unit price | 2 |
| Positive-sales export rows | 521,561 |
| Signed line-value control total (GBP) | 9,685,550.074 |
| Positive-sales line-value control total before returns (GBP) | 10,579,473.704 |

Reconciliation: `533319 + 5268 + 3322 = 541909`.
Accepted-row warnings overlap: 133,304 missing customer IDs; 1,454 missing
descriptions; 10,584 negative-quantity rows (including 9,248 cancellation rows);
2,510 zero-price rows; 2,975 nonstandard stock-code rows; 10 prices above 10,000 GBP;
5 absolute quantities above 10,000. Missing customers therefore materially limit
customer analysis. Valid outliers and nonstandard codes are retained for review.

The signed control total is not a certified net-revenue measure: invalid/conflicting
records were excluded, cancellations are not matched to original purchases, and
some records may be non-merchandise adjustments. The positive-sales total excludes
returns and cancellations and must not be labelled net revenue. Decimal values
retain the source's sub-penny precision; any presentation rounding belongs downstream.

Full-run `curated/transactions.csv` SHA-256:
`84869fcc65b841108de1c4001c90e78327fd58ff5eb949cfcf69a23cfdc2fc51`.
Every CSV's hash and control counts are in the local run manifest. Warehouse
foreign-key and SQLite integrity checks passed.

## Smoke test and synthetic fixture

- First 1,000 source rows: 977 accepted, 23 duplicates, 0 rejected, 966 positive-sales
  rows. This prefix may truncate an invoice and is not representative sampling.
- The hand-authored 13-row fixture: 7 accepted, 1 duplicate, 5 rejected, 4 sales rows.
  Its signed value is GBP 4.75 and positive-sales value GBP 12.25. These are test
  expectations, never observed retail findings.
- Repeated fixture runs produced matching CSV hashes and identical manifests.
- Repository lint and 27 tests passed, including all six existing application tests.

No Node files changed, so Node checks were not run. Hosted CI was intentionally
skipped for this contribution to avoid potentially metered execution; local checks
are the evidence above. Python 3.11 and other operating systems were not exercised
locally. Raw data, customer-level CSVs, the SQLite database, and environments remain
ignored by Git; only aggregate evidence, code, documentation and synthetic tests
are committed.

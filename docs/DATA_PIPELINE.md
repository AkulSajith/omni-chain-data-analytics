# Retail data pipeline

## Selected source

The project now uses H&M's **Personalized Fashion Recommendations** dataset from
the [official Kaggle competition data page](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data).
It provides dated customer/article purchase rows, a `sales_channel_id`, and article
metadata including product groups. Channel 1 is in-store and channel 2 is online.
This supports actual channel and product-group comparisons for this dataset.

Kaggle access requires an account and acceptance of the competition rules. The
rules permit non-commercial academic research and education, and restrict sharing
or redistribution of competition data. Each teammate who needs the data must
obtain it through Kaggle and follow those terms. Never commit, upload, or send the
source CSVs or derived data files to GitHub. The pipeline code and documentation
can be shared; the source and generated data stay local.

This is H&M fashion retail data, not a representative sample of all retailers. The
source contains 2018–2020 transactions and about 31.8 million item rows. Kaggle's
`price` is normalized and has no disclosed currency. Use sums of that field only as
a **relative sales index**, never as INR, GBP, USD, actual revenue, profit, or margin.
Returns and costs are not supplied in the transaction file.

The transactions file has no receipt/order identifier or quantity. The adapter uses
one item per row and creates a `customer-date-channel` basket key. Separate same-day
receipts for the same customer and channel may be merged; this proxy affects basket,
order-frequency, and average-basket metrics. Article categories use
`articles.product_group_name`; this is an H&M product group, not a universal retail
category taxonomy.

## Get the source files

Download `transactions_train.csv` and `articles.csv` from Kaggle after accepting the
competition terms. Place the files in `data/raw/hm/`. Do not place them in a shared
Git branch. Python 3.11 or 3.12 is recommended; no Kaggle API token is needed if you
download the files through the browser.

## Run the adapter

```powershell
python -m pipeline.hm_retail --transactions data/raw/hm/transactions_train.csv --articles data/raw/hm/articles.csv --output data/runs/hm
```

For a small prefix smoke run (not a representative sample):

```powershell
python -m pipeline.hm_retail --transactions data/raw/hm/transactions_train.csv --articles data/raw/hm/articles.csv --output data/runs/hm-sample --limit 100000
```

The adapter streams the large transaction file and holds the smaller article
category lookup in memory. It writes `curated/transactions.csv` and a manifest with
source hashes, mapping assumptions, row counts, rejections, and output hash. Each
run needs a new output directory; existing results are preserved. Unknown article
IDs remain in the export with `Uncategorized` and are counted in the manifest.
Invalid dates, nonpositive/nonfinite normalized prices, blank customer/article IDs,
and unknown channels are rejected. Identical rows are not deduplicated because the
source does not provide a line ID and repeated purchases may be real.

## Dashboard and analytics

The generated CSV follows the shared transaction contract. From the repository
root, generate analytics and start the dashboard:

```powershell
python -m analytics.customer --input data/runs/hm/curated/transactions.csv --output data/analytics/customer_rfm.csv --assumed-future-months 12 --currency "" --value-unit "normalized price units"
python -m analytics.basket --input data/runs/hm/curated/transactions.csv --output data/analytics/association_rules.json
python -m dashboard_index --transactions data/runs/hm/curated/transactions.csv --index data/analytics/dashboard_date_index.json
python -m uvicorn main:app --reload --port 8000
```

The date index is a small local file that lets the dashboard seek directly to the
selected date range instead of scanning the full curated CSV on every Apply click.
Rebuild it whenever the curated transaction file changes. It stays under `data/`
and must not be committed.

The future-month multiplier is only a what-if scenario on historical normalized
price sums, not predicted lifetime value. Basket rules use customer-date-channel
proxies, not known receipts. The dashboard labels values as normalized price units
and displays in-store versus online and H&M product groups.

## Previous UCI adapter

`pipeline.retail` and `pipeline.download` remain for reproducibility of the earlier
UCI Online Retail work. UCI has no channel or category fields, so its output must
not be used to claim omnichannel comparisons. Use `pipeline.hm_retail` for the
project's channel/category analysis.

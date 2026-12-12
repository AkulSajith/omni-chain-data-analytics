# Omni Chain

Omni Chain is a team-built omnichannel retail analytics mini project. It starts from the open-source
[OmniPrice](https://github.com/AkshatRaj00/omniprice) prototype and is being redesigned around reproducible
data engineering, evaluated analytics, honest forecasting, and an executive dashboard.

> **Baseline status:** the price-comparison application is available as a starting point. Forecast values are
> intentionally marked unavailable until a historical dataset and evaluated model are connected.

## Team branches

| Branch | Owner | Scope |
|---|---|---|
| `akul-project-setup` | Akul | Foundation, integration, CI and documentation |
| `nihal-data-pipeline` | Nihal | Ingestion, cleaning, ETL and warehouse schema |
| `pranav-analytics` | Pranav | KPIs, RFM/LTV and market-basket analysis |
| `varun-dashboard` | Varun | Dashboard, visualization and API integration |

All work reaches `main` through a reviewed pull request. See [docs/TEAM_WORKFLOW.md](docs/TEAM_WORKFLOW.md).

## Local quickstart

Python 3.11 or 3.12 is recommended.

```powershell
git clone https://github.com/AkulSajith/omni-chain-data-analytics.git
cd omni-chain
git switch <your-assigned-branch>

py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt

Copy-Item .env.example .env
python -m uvicorn main:app --reload --port 8000
```

Open:

- Application: <http://127.0.0.1:8000>
- Executive analytics dashboard: <http://127.0.0.1:8000/dashboard>
- API documentation: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/api/health>

API keys are optional for startup. A missing key must never be replaced by fabricated analytical results.

## Build the local omnichannel dataset

The selected source is H&M's Kaggle retail dataset, with in-store and online channels
and product groups from article metadata. Kaggle access requires accepting its
academic-use terms. Each teammate must access the source according to those terms;
keep source files and all derived data local. See
[docs/DATA_PIPELINE.md](docs/DATA_PIPELINE.md) before downloading it.

Download `transactions_train.csv` and `articles.csv` from Kaggle into `data/raw/hm/`,
then run the adapter and analytics locally:

```powershell
python -m pipeline.hm_retail --transactions data/raw/hm/transactions_train.csv --articles data/raw/hm/articles.csv --output data/runs/hm
python -m analytics.customer --input data/runs/hm/curated/transactions.csv --output data/analytics/customer_rfm.csv --assumed-future-months 12 --currency "" --value-unit "normalized price units"
python -m analytics.basket --input data/runs/hm/curated/transactions.csv --output data/analytics/association_rules.json
```

The source's price values have no disclosed currency, so the dashboard uses a
normalized sales index. The transaction file lacks actual receipt IDs and quantities;
the adapter creates customer-date-channel basket proxies and assumes one item per
row. RFM and basket findings must describe these limits. The sample future-month
multiplier is a scenario, not predicted customer lifetime value. For Docker, run the
pipeline on the host first; Compose mounts generated data directories read-only.
The earlier UCI ingestion code remains available for reproducibility, but that
single online-only source cannot support omnichannel comparison.

## WhatsApp gateway

WhatsApp is optional during analytics development.

```powershell
cd whatsapp_gateway
npm install
npm start
```

Scan the QR code from WhatsApp only on a development account you are authorized to use. Authentication data
is stored under `whatsapp_gateway/auth_info_baileys/` and is ignored by Git.

## Docker

After installing Docker Desktop:

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose ps
docker compose logs -f
docker compose down
```

The API runs with one worker because the current tracking daemon is in-process. Multi-worker deployment must
wait until tracking is moved into a dedicated worker service.

## Quality checks

```powershell
ruff check .
pytest
cd whatsapp_gateway
npm test
```

## Project documents

- [Free local retail data pipeline](docs/DATA_PIPELINE.md)
- [Retail data dictionary and warehouse contract](docs/DATA_DICTIONARY.md)
- [Project plan](docs/PROJECT_PLAN.md)
- [Team workflow](docs/TEAM_WORKFLOW.md)
- [Dashboard data contract](docs/DASHBOARD_DATA_CONTRACT.md)
- [Retail analytics methods and assumptions](docs/ANALYTICS.md)
- [Original-project attribution](docs/ATTRIBUTION.md)
- [Contributing guide](CONTRIBUTING.md)

## Security

Never commit `.env`, API keys, database files, phone numbers, WhatsApp sessions, raw customer data, or other
credentials. Only `.env.example` with blank values belongs in Git.

## Licence and attribution

This repository is distributed under the Apache License 2.0. Portions are derived from OmniPrice; details are
recorded in [docs/ATTRIBUTION.md](docs/ATTRIBUTION.md). Reuse permission does not replace university academic
integrity requirements, so every external source must also be cited in the project report.

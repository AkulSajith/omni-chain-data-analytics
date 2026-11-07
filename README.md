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
git clone https://github.com/AkulSajith/omni-chain.git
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

## Build the local retail dataset

The dashboard starts with an empty state until the approved UCI workbook is downloaded
and processed. The pipeline uses local files and free software; it does not upload
customer-level data. From the repository root:

```powershell
python -m pipeline.download
python -m pipeline.retail --input data/raw/Online Retail.xlsx --output data/runs/full
python -m analytics.customer --input data/runs/full/curated/transactions.csv --output data/analytics/customer_rfm.csv --assumed-future-months 12
python -m analytics.basket --input data/runs/full/curated/transactions.csv --output data/analytics/association_rules.json
```

The sample `--assumed-future-months 12` value is an explicit scenario assumption,
not a learned retention estimate. See the pipeline and analytics docs before using
results in the report. Restart the API after changing `.env`. For Docker, run the
pipeline on the host first; Compose mounts only the generated run and analytics
directories into the API container as read-only data.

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

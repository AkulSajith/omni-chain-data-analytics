"""Read-only analytics API for the executive dashboard."""

import csv
import json
import os
from bisect import bisect_left
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from dotenv import load_dotenv
from dashboard_index import load_date_index

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
TRANSACTIONS_PATH = Path(
    os.getenv("DASHBOARD_TRANSACTIONS_PATH", str(BASE_DIR / "data" / "curated" / "transactions.csv"))
)
ASSOCIATIONS_PATH = Path(
    os.getenv("DASHBOARD_ASSOCIATIONS_PATH", str(BASE_DIR / "data" / "analytics" / "association_rules.json"))
)
CURRENCY = os.getenv("DASHBOARD_CURRENCY", "").strip().upper() or None
VALUE_UNIT = os.getenv("DASHBOARD_VALUE_UNIT", "normalized price units").strip() or (CURRENCY or "value units")
SUMMARY_CACHE_PATH = BASE_DIR / "data" / "analytics" / "dashboard_summary.json"
DATE_INDEX_PATH = BASE_DIR / "data" / "analytics" / "dashboard_date_index.json"
RFM_SUMMARY_PATH = BASE_DIR / "data" / "analytics" / "customer_rfm.summary.json"
REQUIRED_COLUMNS = {
    "order_id",
    "customer_id",
    "product_id",
    "category",
    "channel",
    "transaction_date",
    "quantity",
    "unit_price",
}


def _parse_date(value: str | None, field: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"{field} must use YYYY-MM-DD format.") from exc


def _load_association_rules() -> list[dict[str, Any]]:
    if not ASSOCIATIONS_PATH.is_file():
        return []
    try:
        payload = json.loads(ASSOCIATIONS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="Association analysis output is unreadable.") from exc
    if not isinstance(payload, list):
        raise HTTPException(status_code=503, detail="Association analysis output must be a JSON list.")
    return [rule for rule in payload if isinstance(rule, dict)]


def _load_customer_segments() -> dict[str, Any]:
    """Load the compact RFM segment summary without exposing customer-level rows."""
    if not RFM_SUMMARY_PATH.is_file():
        return {"status": "not_available", "as_of": None, "customer_count": 0, "segments": []}
    try:
        payload = json.loads(RFM_SUMMARY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="Customer segment summary is unreadable.") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("segments"), dict):
        raise HTTPException(status_code=503, detail="Customer segment summary has an invalid format.")

    segments = []
    for name, count in payload["segments"].items():
        if not isinstance(name, str) or not isinstance(count, int) or count < 0:
            raise HTTPException(status_code=503, detail="Customer segment counts are invalid.")
        segments.append({"segment": name, "customers": count})
    segments.sort(key=lambda row: (-row["customers"], row["segment"]))
    customer_count = payload.get("customer_count", sum(row["customers"] for row in segments))
    if not isinstance(customer_count, int) or customer_count < 0:
        raise HTTPException(status_code=503, detail="Customer count is invalid.")
    return {
        "status": "ready",
        "as_of": payload.get("as_of"),
        "customer_count": customer_count,
        "segments": segments,
    }


def build_dashboard_summary(
    transactions_path: Path,
    associations_path: Path,
    start_date: date | None = None,
    end_date: date | None = None,
    channel: str | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    """Aggregate curated line-item CSV data without inventing missing values.

    The CSV is scanned for each request to avoid keeping an unbounded customer-level
    dataset in process memory. The ETL should export the documented curated contract.
    """
    if not transactions_path.is_file():
        raise HTTPException(
            status_code=503,
            detail="Curated transaction data is not available yet. Run the data pipeline first.",
        )

    revenue = Decimal("0")
    units = 0
    orders: set[str] = set()
    customers: set[str] = set()
    dates: dict[str, dict[str, Decimal | int]] = defaultdict(lambda: {"revenue": Decimal("0"), "orders": 0})
    category_totals: dict[str, dict[str, Decimal | int]] = defaultdict(
        lambda: {"revenue": Decimal("0"), "units": 0}
    )
    channel_totals: dict[str, dict[str, Decimal | int]] = defaultdict(
        lambda: {"revenue": Decimal("0"), "orders": 0}
    )
    category_orders: dict[str, set[str]] = defaultdict(set)
    channel_orders: dict[str, set[str]] = defaultdict(set)
    date_index = load_date_index(transactions_path, DATE_INDEX_PATH) if (start_date or end_date) else None
    indexed_offset = 0
    if date_index and start_date:
        date_position = bisect_left(date_index["dates"], start_date.isoformat())
        indexed_offset = (
            date_index["offsets"][date_position]
            if date_position < len(date_index["dates"])
            else date_index["source_size"]
        )

    available_channels: set[str] = set()
    available_categories: set[str] = set()
    if date_index and SUMMARY_CACHE_PATH.is_file():
        try:
            full_filters = json.loads(SUMMARY_CACHE_PATH.read_text(encoding="utf-8")).get("available_filters", {})
            available_channels.update(full_filters.get("channels", []))
            available_categories.update(full_filters.get("categories", []))
        except (OSError, json.JSONDecodeError, AttributeError):
            pass
    seen_filtered_orders: set[str] = set()

    try:
        with transactions_path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            columns = set(reader.fieldnames or [])
            missing = REQUIRED_COLUMNS - columns
            if missing:
                raise HTTPException(
                    status_code=503,
                    detail=f"Curated transaction export is missing required columns: {', '.join(sorted(missing))}.",
                )

            if date_index and indexed_offset:
                fieldnames = reader.fieldnames
                source.seek(indexed_offset)
                reader = csv.DictReader(source, fieldnames=fieldnames)

            for row in reader:
                row_date = date.fromisoformat(row["transaction_date"][:10])
                if date_index and end_date and row_date > end_date:
                    break
                row_channel = (row.get("channel") or "").strip() or "Unspecified"
                row_category = (row.get("category") or "").strip() or "Uncategorized"
                available_channels.add(row_channel)
                available_categories.add(row_category)

                if start_date and row_date < start_date:
                    continue
                if end_date and row_date > end_date:
                    continue
                if channel and row_channel != channel:
                    continue
                if category and row_category != category:
                    continue

                order_id = (row.get("order_id") or "").strip()
                customer_id = (row.get("customer_id") or "").strip()
                quantity = int(row["quantity"])
                unit_price = Decimal(row["unit_price"])
                line_revenue = Decimal(row["line_revenue"]) if row.get("line_revenue") else quantity * unit_price
                if not unit_price.is_finite() or not line_revenue.is_finite():
                    raise ValueError("Transaction amounts must be finite decimals.")

                revenue += line_revenue
                units += quantity
                if order_id:
                    orders.add(order_id)
                    category_orders[row_category].add(order_id)
                    channel_orders[row_channel].add(order_id)
                    day_bucket = dates[row_date.isoformat()]
                    day_bucket["orders"] = int(day_bucket["orders"]) + (
                        1 if order_id not in seen_filtered_orders else 0
                    )
                    seen_filtered_orders.add(order_id)
                if customer_id:
                    customers.add(customer_id)

                dates[row_date.isoformat()]["revenue"] = dates[row_date.isoformat()]["revenue"] + line_revenue
                category_totals[row_category]["revenue"] = (
                    category_totals[row_category]["revenue"] + line_revenue
                )
                category_totals[row_category]["units"] = int(category_totals[row_category]["units"]) + quantity
                channel_totals[row_channel]["revenue"] = channel_totals[row_channel]["revenue"] + line_revenue
    except HTTPException:
        raise
    except (OSError, csv.Error, ValueError, TypeError, InvalidOperation) as exc:
        raise HTTPException(status_code=503, detail="Curated transaction data could not be read or parsed.") from exc

    for name, bucket in category_totals.items():
        bucket["orders"] = len(category_orders[name])
    for name, bucket in channel_totals.items():
        bucket["orders"] = len(channel_orders[name])

    total_orders = len(orders)
    rules = _load_association_rules()
    return {
        "status": "ready",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "currency": CURRENCY,
        "value_unit": VALUE_UNIT,
        "filters": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "channel": channel,
            "category": category,
        },
        "available_filters": {
            "channels": sorted(available_channels),
            "categories": sorted(available_categories),
        },
        "kpis": {
            "revenue": float(revenue.quantize(Decimal("0.01"))),
            "orders": total_orders,
            "units": units,
            "customers": len(customers),
            "average_order_value": float((revenue / total_orders).quantize(Decimal("0.01"))) if total_orders else 0,
        },
        "revenue_series": [
            {"date": day, "revenue": float(values["revenue"].quantize(Decimal("0.01"))), "orders": int(values["orders"])}
            for day, values in sorted(dates.items())
        ],
        "category_performance": [
            {
                "category": name,
                "revenue": float(values["revenue"].quantize(Decimal("0.01"))),
                "units": values["units"],
                "orders": len(category_orders[name]),
            }
            for name, values in sorted(category_totals.items(), key=lambda item: -item[1]["revenue"])
        ],
        "channel_performance": [
            {
                "channel": name,
                "revenue": float(values["revenue"].quantize(Decimal("0.01"))),
                "orders": len(channel_orders[name]),
            }
            for name, values in sorted(channel_totals.items(), key=lambda item: -item[1]["revenue"])
        ],
        "association_rules": rules[:10],
        "customer_segments": _load_customer_segments(),
        "forecast": {"status": "not_available", "message": "No evaluated forecast has been published yet."},
        "source": "curated transaction export",
    }


@router.get("/summary")
def dashboard_summary(
    start_date_value: str | None = Query(default=None, alias="start_date"),
    end_date_value: str | None = Query(default=None, alias="end_date"),
    channel: str | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    start_date = _parse_date(start_date_value, "start_date")
    end_date = _parse_date(end_date_value, "end_date")
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date.")
    is_unfiltered = not any((start_date, end_date, channel, category))
    if is_unfiltered and TRANSACTIONS_PATH.is_file() and SUMMARY_CACHE_PATH.is_file():
        try:
            source_modified = TRANSACTIONS_PATH.stat().st_mtime_ns
            if ASSOCIATIONS_PATH.is_file():
                source_modified = max(source_modified, ASSOCIATIONS_PATH.stat().st_mtime_ns)
            if SUMMARY_CACHE_PATH.stat().st_mtime_ns >= source_modified:
                cached = json.loads(SUMMARY_CACHE_PATH.read_text(encoding="utf-8"))
                if isinstance(cached, dict) and cached.get("status") == "ready":
                    cached["customer_segments"] = _load_customer_segments()
                    return cached
        except (OSError, json.JSONDecodeError):
            pass

    summary = build_dashboard_summary(
        TRANSACTIONS_PATH,
        ASSOCIATIONS_PATH,
        start_date=start_date,
        end_date=end_date,
        channel=channel,
        category=category,
    )
    if is_unfiltered:
        try:
            SUMMARY_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            SUMMARY_CACHE_PATH.write_text(
                json.dumps(summary, ensure_ascii=False, allow_nan=False),
                encoding="utf-8",
            )
        except OSError:
            # The dashboard remains usable when the local cache cannot be written.
            pass
    return summary

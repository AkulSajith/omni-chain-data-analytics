"""Reproducible RFM and assumption-based customer value scenarios."""

import argparse
import csv
import json
import math
import os
import tempfile
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = {"order_id", "customer_id", "transaction_date", "quantity", "unit_price"}
CENT = Decimal("0.01")


def _atomic_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        Path(temporary_name).replace(path)
    except Exception:
        Path(temporary_name).unlink(missing_ok=True)
        raise


def _atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
        Path(temporary_name).replace(path)
    except Exception:
        Path(temporary_name).unlink(missing_ok=True)
        raise


def _parse_iso_date(value: str) -> date:
    try:
        return date.fromisoformat(value[:10])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid transaction date: {value!r}") from exc


def _score(values: list[int | Decimal], *, higher_is_better: bool) -> list[int]:
    ordered = sorted(values)
    size = len(ordered)
    scores = []
    for value in values:
        lower = bisect_left(ordered, value)
        upper = bisect_right(ordered, value)
        percentile = (lower + upper) / (2 * size)
        score = min(5, max(1, math.ceil(percentile * 5)))
        scores.append(score if higher_is_better else 6 - score)
    return scores


def _segment(recency: int, frequency: int) -> str:
    if recency >= 4 and frequency >= 4:
        return "Champions"
    if recency >= 3 and frequency >= 4:
        return "Loyal customers"
    if recency >= 4 and frequency >= 3:
        return "Potential loyalists"
    if recency >= 4 and frequency <= 2:
        return "New customers"
    if recency <= 2 and frequency >= 3:
        return "At risk"
    if recency <= 2 and frequency <= 2:
        return "Hibernating"
    if recency == 3 and frequency <= 2:
        return "Needs attention"
    return "Regular customers"


def calculate_rfm(
    transactions_path: Path,
    *,
    as_of: date | None,
    assumed_future_months: int,
    currency: str | None = "GBP",
    value_unit: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Aggregate positive sales by customer and return transparent scenario metrics."""
    if assumed_future_months <= 0:
        raise ValueError("assumed_future_months must be positive")

    customers: dict[str, dict[str, dict[str, Any]]] = {}
    latest_date: date | None = None
    input_rows = 0
    missing_customer_rows = 0
    skipped_non_sales_rows = 0
    try:
        with Path(transactions_path).open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            missing_columns = REQUIRED_COLUMNS - set(reader.fieldnames or ())
            if missing_columns:
                raise ValueError(f"Missing required columns: {', '.join(sorted(missing_columns))}")

            for row in reader:
                input_rows += 1
                order_id = (row.get("order_id") or "").strip()
                customer_id = (row.get("customer_id") or "").strip()
                if not order_id:
                    raise ValueError("Transaction export contains a blank order_id")
                try:
                    transaction_date = _parse_iso_date(row.get("transaction_date", ""))
                    quantity = int(row["quantity"])
                    unit_price = Decimal(row["unit_price"])
                    revenue = Decimal(row["line_revenue"]) if row.get("line_revenue") else quantity * unit_price
                except (InvalidOperation, TypeError, ValueError, KeyError) as exc:
                    raise ValueError(f"Malformed transaction row {input_rows + 1}") from exc
                if not unit_price.is_finite() or not revenue.is_finite():
                    raise ValueError(f"Non-finite transaction amount on row {input_rows + 1}")
                sale_eligible = (row.get("sale_eligible") or "1").strip()
                is_cancellation = (row.get("is_cancellation") or "0").strip()
                if (
                    quantity <= 0
                    or unit_price <= 0
                    or revenue <= 0
                    or sale_eligible != "1"
                    or is_cancellation == "1"
                ):
                    skipped_non_sales_rows += 1
                    continue

                latest_date = max(latest_date, transaction_date) if latest_date else transaction_date
                if not customer_id:
                    missing_customer_rows += 1
                    continue

                customer_orders = customers.setdefault(customer_id, {})
                order = customer_orders.setdefault(
                    order_id,
                    {"date": transaction_date, "revenue": Decimal("0")},
                )
                if order["date"] != transaction_date:
                    raise ValueError(f"Order {order_id!r} has inconsistent transaction dates")
                order["revenue"] += revenue
    except OSError as exc:
        raise ValueError(f"Could not read transaction export: {transactions_path}") from exc

    if not customers or latest_date is None:
        raise ValueError("No positive sales with known customer IDs were found")
    reference_date = as_of or (latest_date + timedelta(days=1))
    if reference_date < latest_date:
        raise ValueError("as_of cannot be earlier than the latest transaction date")

    records = []
    for customer_id, orders in customers.items():
        first_date = min(order["date"] for order in orders.values())
        last_date = max(order["date"] for order in orders.values())
        monetary = sum((order["revenue"] for order in orders.values()), Decimal("0"))
        observed_months = (reference_date.year - first_date.year) * 12 + reference_date.month - first_date.month + 1
        monthly_average = monetary / observed_months
        records.append(
            {
                "customer_id": customer_id,
                "as_of": reference_date.isoformat(),
                "currency": currency.upper() if currency else None,
                "value_unit": value_unit or (currency.upper() if currency else "value units"),
                "recency_days": (reference_date - last_date).days,
                "frequency_orders": len(orders),
                "monetary_sales": monetary,
                "observed_months": observed_months,
                "historical_monthly_sales": monthly_average,
                "ltv_scenario_sales": monthly_average * assumed_future_months,
            }
        )

    recency_scores = _score([record["recency_days"] for record in records], higher_is_better=False)
    frequency_scores = _score([record["frequency_orders"] for record in records], higher_is_better=True)
    monetary_scores = _score([record["monetary_sales"] for record in records], higher_is_better=True)
    for record, recency_score, frequency_score, monetary_score in zip(
        records, recency_scores, frequency_scores, monetary_scores, strict=True
    ):
        record["recency_score"] = recency_score
        record["frequency_score"] = frequency_score
        record["monetary_score"] = monetary_score
        record["rfm_score"] = f"{recency_score}{frequency_score}{monetary_score}"
        record["segment"] = _segment(recency_score, frequency_score)
        record["assumed_future_months"] = assumed_future_months

    records.sort(key=lambda record: record["customer_id"])
    output_rows = [
        {
            **record,
            "monetary_sales": format(record["monetary_sales"].quantize(CENT, rounding=ROUND_HALF_UP), "f"),
            "historical_monthly_sales": format(record["historical_monthly_sales"].quantize(CENT, rounding=ROUND_HALF_UP), "f"),
            "ltv_scenario_sales": format(record["ltv_scenario_sales"].quantize(CENT, rounding=ROUND_HALF_UP), "f"),
        }
        for record in records
    ]
    segment_counts = Counter(record["segment"] for record in records)
    summary = {
        "as_of": reference_date.isoformat(),
        "currency": currency.upper() if currency else None,
        "value_unit": value_unit or (currency.upper() if currency else "value units"),
        "customer_count": len(records),
        "input_line_count": input_rows,
        "missing_customer_line_count": missing_customer_rows,
        "non_sales_line_count": skipped_non_sales_rows,
        "assumed_future_months": assumed_future_months,
        "segments": dict(sorted(segment_counts.items())),
        "ltv_interpretation": (
            "Scenario only: historical monthly positive invoiced sales are assumed to continue for the chosen "
            "future months. This is not predicted customer lifetime value; margin, churn, acquisition cost, "
            "discounting and returns are unavailable."
        ),
    }
    return output_rows, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Curated positive-sales transactions CSV")
    parser.add_argument("--output", type=Path, required=True, help="Customer-level CSV output path")
    parser.add_argument("--as-of", type=date.fromisoformat, help="RFM reference date in YYYY-MM-DD format")
    parser.add_argument("--assumed-future-months", type=int, required=True, help="Explicit horizon for the scenario")
    parser.add_argument("--currency", default="GBP", help="ISO 4217 currency code for the source data")
    parser.add_argument("--value-unit", help="Unit label when values are not currency, such as normalized price units")
    args = parser.parse_args()
    rows, summary = calculate_rfm(
        args.input,
        as_of=args.as_of,
        assumed_future_months=args.assumed_future_months,
        currency=args.currency or None,
        value_unit=args.value_unit,
    )
    fieldnames = [
        "customer_id",
        "as_of",
        "currency",
        "value_unit",
        "recency_days",
        "frequency_orders",
        "monetary_sales",
        "recency_score",
        "frequency_score",
        "monetary_score",
        "rfm_score",
        "segment",
        "observed_months",
        "historical_monthly_sales",
        "assumed_future_months",
        "ltv_scenario_sales",
    ]
    _atomic_csv(args.output, fieldnames, rows)
    summary_path = args.output.with_suffix(".summary.json")
    summary["summary_file"] = str(summary_path)
    _atomic_json(summary_path, summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

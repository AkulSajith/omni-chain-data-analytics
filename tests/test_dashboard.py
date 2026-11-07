import csv
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi import HTTPException

from dashboard import build_dashboard_summary


FIELDS = (
    "order_id",
    "customer_id",
    "product_id",
    "category",
    "channel",
    "transaction_date",
    "quantity",
    "unit_price",
    "line_revenue",
)


def write_transactions(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def row(order: str, customer: str, product: str, category: str, channel: str, day: str, quantity: str, price: str):
    return {
        "order_id": order,
        "customer_id": customer,
        "product_id": product,
        "category": category,
        "channel": channel,
        "transaction_date": day,
        "quantity": quantity,
        "unit_price": price,
        "line_revenue": str(Decimal(quantity) * Decimal(price)),
    }


def test_dashboard_aggregates_curated_sales_without_float_drift(tmp_path):
    transactions = tmp_path / "transactions.csv"
    write_transactions(
        transactions,
        [
            row("o1", "c1", "p1", "Books", "online", "2020-01-01T12:00:00", "1", "0.10"),
            row("o1", "c1", "p2", "Books", "online", "2020-01-01T12:00:00", "1", "0.20"),
            row("o2", "c2", "p3", "Home", "store", "2020-01-02T12:00:00", "2", "0.15"),
        ],
    )

    summary = build_dashboard_summary(transactions, tmp_path / "missing-rules.json")

    assert summary["kpis"] == {
        "revenue": 0.60,
        "orders": 2,
        "units": 4,
        "customers": 2,
        "average_order_value": 0.30,
    }
    assert summary["revenue_series"] == [
        {"date": "2020-01-01", "revenue": 0.30, "orders": 1},
        {"date": "2020-01-02", "revenue": 0.30, "orders": 1},
    ]
    assert summary["available_filters"] == {"channels": ["online", "store"], "categories": ["Books", "Home"]}
    assert summary["association_rules"] == []


def test_dashboard_filters_and_counts_distinct_orders(tmp_path):
    transactions = tmp_path / "transactions.csv"
    write_transactions(
        transactions,
        [
            row("o1", "c1", "p1", "Books", "online", "2020-01-01", "1", "0.10"),
            row("o1", "c1", "p2", "Home", "online", "2020-01-01", "1", "0.20"),
            row("o2", "c2", "p3", "Home", "store", "2020-01-02", "2", "0.15"),
        ],
    )

    summary = build_dashboard_summary(transactions, tmp_path / "missing-rules.json", channel="online")

    assert summary["kpis"]["revenue"] == 0.30
    assert summary["kpis"]["orders"] == 1
    assert summary["channel_performance"] == [{"channel": "online", "revenue": 0.30, "orders": 1}]
    assert summary["category_performance"] == [
        {"category": "Home", "revenue": 0.20, "units": 1, "orders": 1},
        {"category": "Books", "revenue": 0.10, "units": 1, "orders": 1},
    ]


def test_dashboard_reports_missing_curated_export(tmp_path):
    with pytest.raises(HTTPException) as error:
        build_dashboard_summary(tmp_path / "missing.csv", tmp_path / "rules.json")

    assert error.value.status_code == 503
    assert "not available yet" in error.value.detail


def test_dashboard_rejects_non_finite_transaction_amounts(tmp_path):
    transactions = tmp_path / "transactions.csv"
    bad_row = row("o1", "c1", "p1", "Books", "online", "2020-01-01", "1", "0.10")
    bad_row["line_revenue"] = "NaN"
    write_transactions(transactions, [bad_row])

    with pytest.raises(HTTPException) as error:
        build_dashboard_summary(transactions, tmp_path / "rules.json")

    assert error.value.status_code == 503
    assert "could not be read" in error.value.detail

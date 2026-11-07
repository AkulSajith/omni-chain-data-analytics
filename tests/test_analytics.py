import csv
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from analytics.basket import mine_pair_rules
from analytics.customer import calculate_rfm
from analytics import basket as basket_module
from analytics import customer as customer_module


FIELDS = ("order_id", "customer_id", "product_id", "transaction_date", "quantity", "unit_price", "line_revenue")


def write_transactions(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def sales_row(order: str, customer: str, product: str, day: str, quantity: str, price: str) -> dict[str, str]:
    return {
        "order_id": order,
        "customer_id": customer,
        "product_id": product,
        "transaction_date": day,
        "quantity": quantity,
        "unit_price": price,
        "line_revenue": str(Decimal(quantity) * Decimal(price)),
    }


def test_rfm_aggregates_customers_and_labels_ltv_as_scenario(tmp_path):
    source = tmp_path / "transactions.csv"
    write_transactions(
        source,
        [
            sales_row("o1", "c1", "p1", "2011-01-01", "2", "5.05"),
            sales_row("o1", "c1", "p2", "2011-01-01", "1", "2.00"),
            sales_row("o2", "c1", "p1", "2011-01-10", "1", "5.00"),
            sales_row("o3", "c2", "p3", "2011-01-05", "1", "3.00"),
            sales_row("o4", "", "p4", "2011-01-10", "1", "9.00"),
        ],
    )

    rows, summary = calculate_rfm(
        source,
        as_of=date(2011, 1, 11),
        assumed_future_months=12,
    )

    c1, c2 = rows
    assert c1["customer_id"] == "c1"
    assert c1["recency_days"] == 1
    assert c1["frequency_orders"] == 2
    assert c1["monetary_sales"] == "17.10"
    assert c1["segment"] == "Champions"
    assert c1["ltv_scenario_sales"] == "205.20"
    assert c2["customer_id"] == "c2"
    assert c2["segment"] == "Hibernating"
    assert summary["missing_customer_line_count"] == 1
    assert "not predicted customer lifetime value" in summary["ltv_interpretation"]


def test_rfm_requires_positive_sales_and_valid_reference_date(tmp_path):
    source = tmp_path / "transactions.csv"
    write_transactions(source, [sales_row("o1", "c1", "p1", "2011-01-10", "1", "1.00")])

    with pytest.raises(ValueError, match="earlier than the latest"):
        calculate_rfm(source, as_of=date(2011, 1, 9), assumed_future_months=12)
    with pytest.raises(ValueError, match="must be positive"):
        calculate_rfm(source, as_of=None, assumed_future_months=0)


def test_pairwise_apriori_returns_support_confidence_lift_and_excludes_irregular_codes(tmp_path):
    source = tmp_path / "transactions.csv"
    rows = [
        {"order_id": "o1", "product_id": "A", "quantity": "1", "unit_price": "1.00", "nonstandard_code": "0"},
        {"order_id": "o1", "product_id": "B", "quantity": "1", "unit_price": "2.00", "nonstandard_code": "0"},
        {"order_id": "o1", "product_id": "POST", "quantity": "1", "unit_price": "1.00", "nonstandard_code": "1"},
        {"order_id": "o2", "product_id": "A", "quantity": "1", "unit_price": "1.00", "nonstandard_code": "0"},
        {"order_id": "o2", "product_id": "B", "quantity": "1", "unit_price": "2.00", "nonstandard_code": "0"},
        {"order_id": "o3", "product_id": "A", "quantity": "1", "unit_price": "1.00", "nonstandard_code": "0"},
        {"order_id": "o3", "product_id": "C", "quantity": "1", "unit_price": "1.00", "nonstandard_code": "0"},
        {"order_id": "o4", "product_id": "A", "quantity": "1", "unit_price": "1.00", "nonstandard_code": "0"},
        {"order_id": "o5", "product_id": "C", "quantity": "1", "unit_price": "1.00", "nonstandard_code": "0"},
    ]
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS + ("nonstandard_code",))
        writer.writeheader()
        for row in rows:
            writer.writerow({**sales_row(row["order_id"], "", row["product_id"], "2011-01-01", row["quantity"], row["unit_price"]), **row})

    rules, summary = mine_pair_rules(source, min_support=0.4, min_confidence=0.5, min_lift=1.0)

    assert rules[0]["antecedents"] == ["B"]
    assert rules[0]["consequents"] == ["A"]
    assert rules[0]["support"] == 0.4
    assert rules[0]["confidence"] == 1.0
    assert rules[0]["lift"] == 1.25
    assert all("POST" not in rule["antecedents"] + rule["consequents"] for rule in rules)
    assert summary["transaction_count"] == 5
    assert summary["excluded_nonstandard_lines"] == 1


def test_analytics_commands_write_outputs_and_run_summaries(tmp_path, monkeypatch):
    source = tmp_path / "transactions.csv"
    output = tmp_path / "customer_rfm.csv"
    rule_output = tmp_path / "association_rules.json"
    rows = [
        sales_row("o1", "c1", "10001", "2011-01-01", "1", "1.00"),
        sales_row("o1", "c1", "10002", "2011-01-01", "1", "2.00"),
        sales_row("o2", "c2", "10001", "2011-01-02", "1", "1.00"),
        sales_row("o2", "c2", "10002", "2011-01-02", "1", "2.00"),
    ]
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS + ("nonstandard_code",))
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "nonstandard_code": "0"})

    monkeypatch.setattr(
        sys,
        "argv",
        ["customer", "--input", str(source), "--output", str(output), "--assumed-future-months", "12"],
    )
    customer_module.main()
    customer_summary = json.loads(output.with_suffix(".summary.json").read_text(encoding="utf-8"))
    assert customer_summary["customer_count"] == 2
    assert output.is_file()

    monkeypatch.setattr(
        sys,
        "argv",
        ["basket", "--input", str(source), "--output", str(rule_output), "--min-support", "0.5"],
    )
    basket_module.main()
    basket_summary = json.loads(rule_output.with_name("association_rules.summary.json").read_text(encoding="utf-8"))
    rules = json.loads(rule_output.read_text(encoding="utf-8"))
    assert basket_summary["transaction_count"] == 2
    assert len(rules) == 2

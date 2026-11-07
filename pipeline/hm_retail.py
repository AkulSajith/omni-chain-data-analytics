"""Normalize the H&M Kaggle transactions and article metadata into the project contract.

The source has item-level purchase events but no receipt ID. We therefore expose an
explicit customer-date-channel basket proxy; it must not be described as exact orders.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

DATASET_URL = "https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data"
TRANSACTION_COLUMNS = ("t_dat", "customer_id", "article_id", "price", "sales_channel_id")
ARTICLE_COLUMNS = ("article_id", "product_group_name")
OUTPUT_COLUMNS = (
    "source_row", "order_id", "customer_id", "product_id", "category", "channel",
    "transaction_date", "quantity", "unit_price", "line_revenue", "description", "country",
    "is_cancellation", "nonstandard_code", "sale_eligible",
)
CHANNELS = {"1": "in_store", "2": "online"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_articles(path: Path) -> dict[str, tuple[str, str]]:
    articles = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not set(ARTICLE_COLUMNS).issubset(reader.fieldnames or ()):
            raise ValueError(f"articles.csv must contain {ARTICLE_COLUMNS}")
        for row_number, row in enumerate(reader, 2):
            article_id = row["article_id"].strip()
            if not article_id or article_id in articles:
                raise ValueError(f"Blank or duplicate article_id in articles.csv row {row_number}")
            category = row["product_group_name"].strip() or "Uncategorized"
            description = (row.get("prod_name") or "").strip()
            articles[article_id] = category, description
    return articles


def run(transactions_path: Path, articles_path: Path, output: Path, limit: int | None = None) -> dict:
    """Write curated transactions and a source manifest to a new output directory."""
    transactions_path, articles_path, output = map(Path, (transactions_path, articles_path, output))
    if limit is not None and limit <= 0:
        raise ValueError("limit must be positive")
    if not transactions_path.is_file() or not articles_path.is_file():
        raise ValueError("Provide local transactions_train.csv and articles.csv files")
    if output.exists():
        raise ValueError("Output already exists; choose a new directory to preserve prior runs")

    source_hashes = {
        "transactions_train.csv": _sha256(transactions_path),
        "articles.csv": _sha256(articles_path),
    }
    articles = _load_articles(articles_path)
    output.mkdir(parents=True)
    curated = output / "curated"
    curated.mkdir()
    counts = Counter()
    rejections = Counter()
    result_path = curated / "transactions.csv"
    with transactions_path.open("r", encoding="utf-8-sig", newline="") as source, result_path.open(
        "w", encoding="utf-8", newline=""
    ) as target:
        reader = csv.DictReader(source)
        if tuple(reader.fieldnames or ()) != TRANSACTION_COLUMNS:
            raise ValueError(f"transactions_train.csv must have columns in this order: {TRANSACTION_COLUMNS}")
        writer = csv.DictWriter(target, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        for source_row, raw in enumerate(reader, 2):
            if limit is not None and counts["input_rows"] >= limit:
                break
            counts["input_rows"] += 1
            try:
                article_id = raw["article_id"].strip()
                customer_id = raw["customer_id"].strip()
                channel_id = raw["sales_channel_id"].strip()
                transaction_date = date.fromisoformat(raw["t_dat"].strip()).isoformat()
                price = Decimal(raw["price"].strip())
                if not article_id or not customer_id:
                    raise ValueError("missing_customer_or_article")
                if channel_id not in CHANNELS:
                    raise ValueError("unknown_sales_channel")
                if not price.is_finite() or price <= 0:
                    raise ValueError("invalid_normalized_price")
            except (AttributeError, InvalidOperation, TypeError, ValueError) as exc:
                reason = str(exc) if str(exc) in {
                    "missing_customer_or_article", "unknown_sales_channel", "invalid_normalized_price"
                } else "invalid_transaction_fields"
                rejections[reason] += 1
                continue

            category, description = articles.get(article_id, ("Uncategorized", ""))
            # Kaggle omits receipt IDs. This stable proxy groups the same customer's
            # same-day purchases in the same channel, but may merge separate receipts.
            order_id = f"{customer_id}|{transaction_date}|{channel_id}"
            value = format(price, "f")
            writer.writerow({
                "source_row": source_row,
                "order_id": order_id,
                "customer_id": customer_id,
                "product_id": article_id,
                "category": category,
                "channel": CHANNELS[channel_id],
                "transaction_date": transaction_date,
                "quantity": 1,
                "unit_price": value,
                "line_revenue": value,
                "description": description,
                "country": "",
                "is_cancellation": 0,
                "nonstandard_code": 0,
                "sale_eligible": 1,
            })
            counts["accepted_rows"] += 1
            counts["unmatched_articles"] += int(article_id not in articles)

    counts["rejected_rows"] = sum(rejections.values())
    if counts["input_rows"] != counts["accepted_rows"] + counts["rejected_rows"]:
        raise ValueError("Input/output row reconciliation failed")
    if source_hashes["transactions_train.csv"] != _sha256(transactions_path) or source_hashes["articles.csv"] != _sha256(articles_path):
        raise ValueError("A source file changed during the run; outputs are incomplete")
    manifest = {
        "contract_version": 2,
        "source_name": "H&M Personalized Fashion Recommendations",
        "source_url": DATASET_URL,
        "data_kind": "source_prefix_sample" if limit else "full_source",
        "row_limit": limit,
        "source_files_sha256": source_hashes,
        "value_unit": "normalized price units; no currency is disclosed",
        "order_grain": "customer-date-channel basket proxy; separate receipts may be merged",
        "category_field": "articles.product_group_name",
        "channel_mapping": {"1": "in_store", "2": "online"},
        "quantity_assumption": "one unit per transaction row; source has no quantity field",
        "counts": dict(counts),
        "rejection_reasons": dict(sorted(rejections.items())),
        "outputs_sha256": {"curated/transactions.csv": _sha256(result_path)},
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transactions", type=Path, required=True, help="Local transactions_train.csv")
    parser.add_argument("--articles", type=Path, required=True, help="Local articles.csv")
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    parser.add_argument("--limit", type=int, help="First N rows for smoke checks; not a representative sample")
    args = parser.parse_args()
    print(json.dumps(run(args.transactions, args.articles, args.output, args.limit), indent=2))


if __name__ == "__main__":
    main()

"""Mine pairwise Apriori association rules from invoice-level sales baskets."""

import argparse
import csv
import json
import math
import os
import re
import tempfile
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any

STANDARD_PRODUCT_CODE = re.compile(r"\d{5}[A-Za-z]*\Z")
REQUIRED_COLUMNS = {"order_id", "product_id", "quantity", "unit_price"}


def _write_json(path: Path, value: Any) -> None:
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


def mine_pair_rules(
    transactions_path: Path,
    *,
    min_support: float = 0.005,
    min_confidence: float = 0.2,
    min_lift: float = 1.0,
    include_nonstandard: bool = False,
    max_rules: int = 1000,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Count invoice co-occurrences and calculate pairwise support/confidence/lift."""
    if not 0 < min_support <= 1:
        raise ValueError("min_support must be greater than 0 and at most 1")
    if not 0 <= min_confidence <= 1:
        raise ValueError("min_confidence must be between 0 and 1")
    if not math.isfinite(min_lift) or min_lift < 0:
        raise ValueError("min_lift must be a finite nonnegative number")
    if max_rules <= 0:
        raise ValueError("max_rules must be positive")

    baskets: dict[str, set[str]] = defaultdict(set)
    input_rows = 0
    excluded_nonstandard_rows = 0
    excluded_non_sales_rows = 0
    try:
        with Path(transactions_path).open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            missing_columns = REQUIRED_COLUMNS - set(reader.fieldnames or ())
            if missing_columns:
                raise ValueError(f"Missing required columns: {', '.join(sorted(missing_columns))}")

            for row in reader:
                input_rows += 1
                order_id = (row.get("order_id") or "").strip()
                product_id = (row.get("product_id") or "").strip()
                if not order_id or not product_id:
                    raise ValueError(f"Blank order_id or product_id on row {input_rows + 1}")
                try:
                    quantity = int(row["quantity"])
                    unit_price = float(row["unit_price"])
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"Malformed quantity or unit_price on row {input_rows + 1}") from exc
                if not math.isfinite(unit_price):
                    raise ValueError(f"Non-finite unit_price on row {input_rows + 1}")
                sale_eligible = (row.get("sale_eligible") or "1").strip()
                is_cancellation = (row.get("is_cancellation") or "0").strip()
                if quantity <= 0 or unit_price <= 0 or sale_eligible != "1" or is_cancellation == "1":
                    excluded_non_sales_rows += 1
                    continue

                nonstandard = (row.get("nonstandard_code") or "").strip()
                if nonstandard is None or nonstandard == "":
                    nonstandard = "0" if STANDARD_PRODUCT_CODE.fullmatch(product_id) else "1"
                if nonstandard not in {"0", "1"}:
                    raise ValueError(f"Invalid nonstandard_code on row {input_rows + 1}")
                if nonstandard == "1" and not include_nonstandard:
                    excluded_nonstandard_rows += 1
                    continue
                baskets[order_id].add(product_id)
    except OSError as exc:
        raise ValueError(f"Could not read transactions: {transactions_path}") from exc

    eligible_baskets = [basket for basket in baskets.values() if basket]
    transaction_count = len(eligible_baskets)
    if transaction_count == 0:
        raise ValueError("No eligible nonempty sales baskets were found")

    item_counts: Counter[str] = Counter()
    for basket in eligible_baskets:
        item_counts.update(basket)

    frequent_products = {
        product for product, count in item_counts.items() if count / transaction_count >= min_support
    }
    pair_counts: Counter[tuple[str, str]] = Counter()
    for basket in eligible_baskets:
        candidates = sorted(basket & frequent_products)
        pair_counts.update(combinations(candidates, 2))

    candidates = []
    for (first, second), count in pair_counts.items():
        support = count / transaction_count
        if support < min_support:
            continue
        for antecedent, consequent in ((first, second), (second, first)):
            consequent_support = item_counts[consequent] / transaction_count
            confidence = count / item_counts[antecedent]
            lift = confidence / consequent_support
            if confidence < min_confidence or lift < min_lift:
                continue
            candidates.append(
                {
                    "antecedents": [antecedent],
                    "consequents": [consequent],
                    "support": round(support, 6),
                    "confidence": round(confidence, 6),
                    "lift": round(lift, 6),
                    "transactions": count,
                    "antecedent_transactions": item_counts[antecedent],
                    "consequent_transactions": item_counts[consequent],
                }
            )

    candidates.sort(
        key=lambda rule: (
            -rule["lift"],
            -rule["confidence"],
            -rule["support"],
            rule["antecedents"],
            rule["consequents"],
        )
    )
    rules = candidates[:max_rules]
    summary = {
        "algorithm": "pairwise Apriori",
        "transaction_count": transaction_count,
        "distinct_products": len(item_counts),
        "input_line_count": input_rows,
        "excluded_nonstandard_lines": excluded_nonstandard_rows,
        "excluded_non_sales_lines": excluded_non_sales_rows,
        "rules_found": len(candidates),
        "rules_written": len(rules),
        "thresholds": {"min_support": min_support, "min_confidence": min_confidence, "min_lift": min_lift},
        "excluded_nonstandard_products": not include_nonstandard,
        "interpretation": (
            "Rules describe co-occurrence in this filtered historical dataset; they do not establish causation, "
            "substitution, recommendation quality, or current demand."
        ),
    }
    return rules, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Curated positive-sales transactions CSV")
    parser.add_argument("--output", type=Path, default=Path("data/analytics/association_rules.json"))
    parser.add_argument("--min-support", type=float, default=0.005)
    parser.add_argument("--min-confidence", type=float, default=0.2)
    parser.add_argument("--min-lift", type=float, default=1.0)
    parser.add_argument("--max-rules", type=int, default=1000)
    parser.add_argument("--include-nonstandard", action="store_true", help="Include non-merchandise/irregular codes")
    args = parser.parse_args()
    rules, summary = mine_pair_rules(
        args.input,
        min_support=args.min_support,
        min_confidence=args.min_confidence,
        min_lift=args.min_lift,
        max_rules=args.max_rules,
        include_nonstandard=args.include_nonstandard,
    )
    _write_json(args.output, rules)
    summary_path = args.output.with_name(f"{args.output.stem}.summary.json")
    summary["summary_file"] = str(summary_path)
    _write_json(summary_path, summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

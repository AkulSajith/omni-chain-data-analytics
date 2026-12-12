"""Build a small byte-offset index for date-sorted curated H&M transactions."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def build_date_index(transactions_path: Path, index_path: Path) -> dict[str, Any]:
    """Index the first byte offset for every transaction date.

    The index is accepted only when each CSV record occupies one physical line and
    transaction dates are nondecreasing. The current H&M export meets both rules.
    """
    transactions_path = Path(transactions_path)
    index_path = Path(index_path)
    stat = transactions_path.stat()
    dates: list[str] = []
    offsets: list[int] = []
    rows = 0
    previous_date = ""
    with transactions_path.open("rb") as source:
        header = source.readline()
        if not header:
            raise ValueError("Curated transaction file is empty")
        header_fields = next(csv.reader([header.decode("utf-8-sig").rstrip("\r\n")]))
        try:
            date_column = header_fields.index("transaction_date")
        except ValueError as exc:
            raise ValueError("Curated transaction file lacks transaction_date") from exc

        while True:
            offset = source.tell()
            line = source.readline()
            if not line:
                break
            rows += 1
            # The date field precedes all free-text fields in the curated contract.
            fields = line.rstrip(b"\r\n").split(b",", date_column + 1)
            if len(fields) <= date_column:
                raise ValueError(f"Malformed CSV row {rows + 1} while building date index")
            current_date = fields[date_column].decode("ascii", "strict")
            if len(current_date) != 10 or current_date[4] != "-" or current_date[7] != "-":
                raise ValueError(f"Invalid transaction date on CSV row {rows + 1}")
            if current_date < previous_date:
                raise ValueError("Transaction dates are not sorted; date index cannot be used")
            if current_date != previous_date:
                dates.append(current_date)
                offsets.append(offset)
                previous_date = current_date

    result = {
        "version": 1,
        "source_size": stat.st_size,
        "source_mtime_ns": stat.st_mtime_ns,
        "data_rows": rows,
        "dates": dates,
        "offsets": offsets,
    }
    index_path.parent.mkdir(parents=True, exist_ok=True)
    temp = index_path.with_suffix(index_path.suffix + ".tmp")
    temp.write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
    temp.replace(index_path)
    return result


def load_date_index(transactions_path: Path, index_path: Path) -> dict[str, Any] | None:
    """Return a matching index, or None when it is missing or stale."""
    transactions_path = Path(transactions_path)
    index_path = Path(index_path)
    try:
        source_stat = transactions_path.stat()
        value = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if (
        not isinstance(value, dict)
        or value.get("version") != 1
        or value.get("source_size") != source_stat.st_size
        or value.get("source_mtime_ns") != source_stat.st_mtime_ns
        or not isinstance(value.get("dates"), list)
        or not isinstance(value.get("offsets"), list)
        or len(value["dates"]) != len(value["offsets"])
    ):
        return None
    return value


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transactions", type=Path, required=True)
    parser.add_argument("--index", type=Path, default=Path("data/analytics/dashboard_date_index.json"))
    args = parser.parse_args()
    built = build_date_index(args.transactions, args.index)
    print(json.dumps({"dates": len(built["dates"]), "data_rows": built["data_rows"], "index": str(args.index)}))

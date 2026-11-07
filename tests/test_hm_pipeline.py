import csv

import pytest

from pipeline.hm_retail import OUTPUT_COLUMNS, run


def write_csv(path, headers, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def source_files(tmp_path, rows):
    transactions = tmp_path / "transactions_train.csv"
    articles = tmp_path / "articles.csv"
    write_csv(
        transactions,
        ["t_dat", "customer_id", "article_id", "price", "sales_channel_id"],
        rows,
    )
    write_csv(
        articles,
        ["article_id", "product_group_name", "prod_name"],
        [
            {"article_id": "001", "product_group_name": "Garment Upper body", "prod_name": "Top"},
            {"article_id": "002", "product_group_name": "Garment Lower body", "prod_name": "Trousers"},
        ],
    )
    return transactions, articles


def test_hm_adapter_maps_channels_categories_and_preserves_rows(tmp_path):
    rows = [
        {"t_dat": "2020-01-01", "customer_id": "customer-a", "article_id": "001", "price": "0.025", "sales_channel_id": "1"},
        {"t_dat": "2020-01-01", "customer_id": "customer-a", "article_id": "002", "price": "0.030", "sales_channel_id": "1"},
        {"t_dat": "2020-01-01", "customer_id": "customer-a", "article_id": "001", "price": "0.025", "sales_channel_id": "2"},
        {"t_dat": "2020-01-01", "customer_id": "customer-a", "article_id": "001", "price": "0.025", "sales_channel_id": "1"},
    ]
    transactions, articles = source_files(tmp_path, rows)

    report = run(transactions, articles, tmp_path / "run")

    with (tmp_path / "run" / "curated" / "transactions.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        output = list(reader)
        assert tuple(reader.fieldnames) == OUTPUT_COLUMNS
    assert report["counts"] == {
        "input_rows": 4,
        "accepted_rows": 4,
        "unmatched_articles": 0,
        "rejected_rows": 0,
    }
    assert [row["channel"] for row in output] == ["in_store", "in_store", "online", "in_store"]
    assert [row["category"] for row in output] == [
        "Garment Upper body", "Garment Lower body", "Garment Upper body", "Garment Upper body"
    ]
    assert len({row["order_id"] for row in output}) == 2
    assert output[0]["order_id"] == output[1]["order_id"] == output[3]["order_id"]
    assert output[0]["quantity"] == "1"
    assert output[0]["unit_price"] == "0.025"
    assert report["value_unit"] == "normalized price units; no currency is disclosed"


def test_hm_adapter_rejects_invalid_rows_and_keeps_unknown_articles(tmp_path):
    rows = [
        {"t_dat": "not-a-date", "customer_id": "customer-a", "article_id": "001", "price": "0.025", "sales_channel_id": "1"},
        {"t_dat": "2020-01-01", "customer_id": "customer-a", "article_id": "001", "price": "0", "sales_channel_id": "1"},
        {"t_dat": "2020-01-01", "customer_id": "customer-a", "article_id": "999", "price": "0.050", "sales_channel_id": "2"},
    ]
    transactions, articles = source_files(tmp_path, rows)

    report = run(transactions, articles, tmp_path / "run")

    with (tmp_path / "run" / "curated" / "transactions.csv").open(encoding="utf-8", newline="") as handle:
        output = list(csv.DictReader(handle))
    assert report["counts"]["input_rows"] == 3
    assert report["counts"]["accepted_rows"] == 1
    assert report["counts"]["rejected_rows"] == 2
    assert report["counts"]["unmatched_articles"] == 1
    assert report["rejection_reasons"] == {"invalid_normalized_price": 1, "invalid_transaction_fields": 1}
    assert output[0]["category"] == "Uncategorized"
    assert output[0]["description"] == ""


def test_hm_adapter_limits_rows_and_refuses_overwrite(tmp_path):
    rows = [
        {"t_dat": "2020-01-01", "customer_id": "customer-a", "article_id": "001", "price": "0.025", "sales_channel_id": "1"},
        {"t_dat": "2020-01-02", "customer_id": "customer-a", "article_id": "002", "price": "0.030", "sales_channel_id": "2"},
    ]
    transactions, articles = source_files(tmp_path, rows)
    output_dir = tmp_path / "sample"

    report = run(transactions, articles, output_dir, limit=1)

    assert report["data_kind"] == "source_prefix_sample"
    assert report["row_limit"] == 1
    assert report["counts"]["input_rows"] == 1
    with pytest.raises(ValueError, match="Output already exists"):
        run(transactions, articles, output_dir, limit=1)

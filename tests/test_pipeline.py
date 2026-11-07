import csv
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest

from pipeline.download import download
from pipeline.retail import SOURCE_COLUMNS, normalize, run
from dashboard import build_dashboard_summary

FIXTURE = Path(__file__).parent / 'fixtures' / 'retail_synthetic.csv'


def sample(**changes):
    row = dict(zip(SOURCE_COLUMNS, ('10', '10001', 'Test item', 3, '2011-01-01T12:00:00', '0.1', '1', 'UK')))
    return row | changes


def test_money_is_exact_and_ids_are_stable():
    row = normalize(sample(CustomerID=1.0, StockCode='00123'), 2)
    assert row['line_revenue'] == '0.3'
    assert row['customer_id'] == '1'
    assert row['product_id'] == '00123'


@pytest.mark.parametrize('changes,reason', [
    ({'Quantity': 0}, 'invalid_quantity'),
    ({'Quantity': '1.5'}, 'invalid_quantity'),
    ({'Quantity': 'NaN'}, 'invalid_quantity'),
    ({'Quantity': 'Infinity'}, 'invalid_quantity'),
    ({'UnitPrice': -1}, 'invalid_unit_price'),
    ({'UnitPrice': 'NaN'}, 'invalid_unit_price'),
    ({'UnitPrice': '0.0000001'}, 'invalid_unit_price'),
    ({'InvoiceDate': '01/02/2011'}, 'invalid_invoice_date'),
    ({'InvoiceDate': '2011-01-01T00:00:00+00:00'}, 'unexpected_timezone'),
    ({'InvoiceNo': 'C123'}, 'positive_cancellation_quantity'),
    ({'CustomerID': '-1'}, 'invalid_customer_id'),
    ({'CustomerID': '1.5'}, 'invalid_customer_id'),
    ({'StockCode': ''}, 'missing_order_or_product'),
])
def test_invalid_values_are_rejected(changes, reason):
    with pytest.raises(ValueError, match=reason):
        normalize(sample(**changes), 2)


def test_fixture_reconciles_sales_returns_duplicates_and_rejections(tmp_path):
    output = tmp_path / 'run'
    report = run(FIXTURE, output, fixture=True)
    assert report['counts'] == {
        'input_rows': 13, 'duplicate_rows': 1, 'rejected_rows': 5, 'accepted_rows': 7, 'sales_rows': 4,
    }
    assert Decimal(report['signed_line_value']) == Decimal('4.75')
    assert Decimal(report['positive_sales_line_value']) == Decimal('12.25')
    assert report['rejection_reasons']['inconsistent_order_metadata'] == 2
    assert report['warnings']['missing_customer'] == 2
    assert report['data_kind'] == 'synthetic_test_fixture'
    assert report['source_url'] is None
    with sqlite3.connect(output / 'warehouse.sqlite') as db:
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
        assert db.execute('SELECT COUNT(*) FROM dim_customer').fetchone()[0] == 2
        assert db.execute('SELECT COUNT(*) FROM fact_order WHERE order_id="100010"').fetchone()[0] == 0
        assert db.execute('SELECT quantity FROM fact_transaction WHERE order_id="C100002"').fetchone()[0] == -1
        assert db.execute('SELECT COUNT(*) FROM sales_transactions WHERE quantity <= 0').fetchone()[0] == 0
    with (output / 'curated' / 'transactions.csv').open(newline='', encoding='utf-8') as handle:
        rows = list(csv.DictReader(handle))
    assert all(row['category'] == row['channel'] == '' for row in rows)
    assert sum(not row['customer_id'] for row in rows) == 1


def test_curated_pipeline_export_is_consumable_by_dashboard(tmp_path):
    output = tmp_path / 'run'
    run(FIXTURE, output, fixture=True)

    summary = build_dashboard_summary(
        output / 'curated' / 'transactions.csv',
        tmp_path / 'missing-rules.json',
    )

    assert summary['kpis'] == {
        'revenue': 12.25,
        'orders': 3,
        'units': 5,
        'customers': 2,
        'average_order_value': 4.08,
    }
    assert summary['available_filters'] == {
        'channels': ['Unspecified'],
        'categories': ['Uncategorized'],
    }


def test_runs_are_reproducible_and_existing_output_is_preserved(tmp_path):
    first = run(FIXTURE, tmp_path / 'a', fixture=True)
    second = run(FIXTURE, tmp_path / 'b', fixture=True)
    assert first == second
    with pytest.raises(ValueError, match='already exists'):
        run(FIXTURE, tmp_path / 'a', fixture=True)


def test_sample_limits_source_rows_and_labels_partial_orders(tmp_path):
    report = run(FIXTURE, tmp_path / 'sample', limit=2)
    assert report['counts']['input_rows'] == 2
    assert report['data_kind'] == 'source_prefix_sample'
    assert report['row_limit'] == 2


def test_xlsx_matches_csv_reader(tmp_path):
    from openpyxl import Workbook
    from datetime import datetime
    workbook = Workbook()
    workbook.active.append(SOURCE_COLUMNS)
    row = sample(InvoiceDate=datetime(2011, 1, 1, 12))
    workbook.active.append(list(row.values()))
    source = tmp_path / 'test.xlsx'
    workbook.save(source)
    workbook.close()
    report = run(source, tmp_path / 'xlsx', fixture=True)
    assert report['counts']['accepted_rows'] == 1
    assert Decimal(report['signed_line_value']) == Decimal('0.3')


def test_bad_headers_fail_without_success_manifest(tmp_path):
    source = tmp_path / 'bad.csv'
    source.write_text('wrong,columns\n1,2\n', encoding='utf-8')
    with pytest.raises(ValueError, match='Expected columns'):
        run(source, tmp_path / 'output')
    assert not (tmp_path / 'output' / 'manifest.json').exists()


def test_empty_input_has_zero_counts(tmp_path):
    source = tmp_path / 'empty.csv'
    source.write_text(','.join(SOURCE_COLUMNS) + '\n', encoding='utf-8')
    report = run(source, tmp_path / 'empty', fixture=True)
    assert report['counts']['input_rows'] == 0
    assert report['counts']['accepted_rows'] == 0


def test_downloader_preserves_unrecognized_existing_file(tmp_path):
    source = tmp_path / 'Online Retail.xlsx'
    source.write_bytes(b'preserve me')
    with pytest.raises(ValueError, match='unexpected checksum'):
        download(tmp_path)
    assert source.read_bytes() == b'preserve me'

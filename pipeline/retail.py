"""UCI Online Retail ingestion. Money uses Decimal, never binary-float arithmetic."""

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from itertools import islice
from pathlib import Path

SOURCE_COLUMNS = (
    'InvoiceNo', 'StockCode', 'Description', 'Quantity', 'InvoiceDate',
    'UnitPrice', 'CustomerID', 'Country',
)
FIELDS = (
    'source_row', 'order_id', 'customer_id', 'product_id', 'category', 'channel',
    'transaction_date', 'quantity', 'unit_price', 'line_revenue', 'description',
    'country', 'is_cancellation', 'nonstandard_code',
)
DATASET_URL = 'https://archive.ics.uci.edu/dataset/352/online+retail'


def text(value):
    if value is None:
        return ''
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def number(value, field):
    try:
        result = Decimal(text(value))
    except InvalidOperation as exc:
        raise ValueError(f'invalid_{field}') from exc
    if not result.is_finite():
        raise ValueError(f'invalid_{field}')
    return result


def normalize(row, source_row):
    order_id, product_id = text(row['InvoiceNo']), text(row['StockCode'])
    if not order_id or not product_id:
        raise ValueError('missing_order_or_product')
    customer = text(row['CustomerID'])
    if customer:
        customer_number = number(customer, 'customer_id')
        if customer_number <= 0 or customer_number != customer_number.to_integral_value():
            raise ValueError('invalid_customer_id')
        customer = str(int(customer_number))
    quantity = number(row['Quantity'], 'quantity')
    if quantity == 0 or quantity != quantity.to_integral_value() or abs(quantity) > 2**31 - 1:
        raise ValueError('invalid_quantity')
    price = number(row['UnitPrice'], 'unit_price')
    if price < 0 or price > Decimal('1000000000') or price.normalize().as_tuple().exponent < -6:
        raise ValueError('invalid_unit_price')
    date = row['InvoiceDate']
    try:
        stamp = date if isinstance(date, datetime) else datetime.fromisoformat(text(date))
    except (TypeError, ValueError) as exc:
        raise ValueError('invalid_invoice_date') from exc
    if stamp.tzinfo is not None:
        raise ValueError('unexpected_timezone')
    cancelled = int(order_id.lower().startswith('c'))
    if cancelled and quantity > 0:
        raise ValueError('positive_cancellation_quantity')
    return dict(zip(FIELDS, (
        source_row, order_id, customer, product_id, '', '', stamp.isoformat(timespec='seconds'),
        int(quantity), format(price, 'f'), format(quantity * price, 'f'),
        text(row['Description']), text(row['Country']), cancelled,
        int(re.fullmatch(r'\d{5}[A-Za-z]*', product_id) is None),
    )))


def read_rows(path):
    """Stream workbook or explicitly ISO-dated UTF-8 CSV without modifying the source."""
    if path.suffix.lower() == '.xlsx':
        from openpyxl import load_workbook
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            if len(workbook.worksheets) != 1:
                raise ValueError('Expected one worksheet; select the intended dataset explicitly')
            rows = workbook.active.iter_rows(values_only=True)
            headers = next(rows, ())
            if tuple(headers) != SOURCE_COLUMNS:
                raise ValueError(f'Expected columns: {SOURCE_COLUMNS}')
            for source_row, values in enumerate(rows, 2):
                yield source_row, dict(zip(headers, values))
        finally:
            workbook.close()
    elif path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.DictReader(handle)
            if tuple(reader.fieldnames or ()) != SOURCE_COLUMNS:
                raise ValueError(f'Expected columns: {SOURCE_COLUMNS}')
            for source_row, row in enumerate(reader, 2):
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f'Malformed CSV row {source_row}')
                yield source_row, row
    else:
        raise ValueError('Input must be .xlsx or .csv')


def sha256(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def export_csv(path, headers, rows):
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


def run(source, output, limit=None, fixture=False):
    """Build into a new directory. A manifest is written only after integrity checks pass."""
    source, output = Path(source).resolve(), Path(output).resolve()
    if limit is not None and limit <= 0:
        raise ValueError('limit must be positive')
    if not source.is_file():
        raise ValueError('Source file does not exist')
    if output.exists():
        raise ValueError('Output already exists; choose a new directory to preserve earlier runs')
    digest = sha256(source)
    output.mkdir(parents=True)
    staging = output / 'staging'
    curated = output / 'curated'
    staging.mkdir()
    curated.mkdir()
    counts = Counter()
    reasons = Counter()
    warnings = Counter()
    # Disk-backed staging avoids retaining the full workbook and duplicate set in RAM.
    connection = sqlite3.connect(output / 'warehouse.sqlite')
    try:
        connection.execute('PRAGMA foreign_keys=ON')
        connection.execute('CREATE TABLE staging_rows (source_row INTEGER PRIMARY KEY, fingerprint TEXT UNIQUE, '
                           'order_id TEXT, customer_id TEXT, transaction_date TEXT, country TEXT, payload TEXT)')
        with (staging / 'rejections.csv').open('w', newline='', encoding='utf-8') as reject_file:
            rejects = csv.writer(reject_file)
            rejects.writerow(('source_row', 'reason'))
            iterator = read_rows(source)
            try:
                for source_row, raw in islice(iterator, limit):
                    counts['input_rows'] += 1
                    try:
                        row = normalize(raw, source_row)
                    except ValueError as exc:
                        reason = str(exc)
                        reasons[reason] += 1
                        rejects.writerow((source_row, reason))
                        counts['rejected_rows'] += 1
                        continue
                    # Canonical decimals ensure equivalent numeric representations deduplicate.
                    canonical = [row[field] for field in FIELDS if field != 'source_row']
                    canonical[7] = str(Decimal(row['unit_price']).normalize())
                    canonical[8] = str(Decimal(row['line_revenue']).normalize())
                    fingerprint = hashlib.sha256(json.dumps(canonical).encode()).hexdigest()
                    try:
                        connection.execute('INSERT INTO staging_rows VALUES (?,?,?,?,?,?,?)', (
                            source_row, fingerprint, row['order_id'], row['customer_id'],
                            row['transaction_date'], row['country'], json.dumps(row),
                        ))
                    except sqlite3.IntegrityError:
                        counts['duplicate_rows'] += 1
                        rejects.writerow((source_row, 'duplicate_normalized_line'))
            finally:
                iterator.close()
            connection.execute('CREATE INDEX staging_order_idx ON staging_rows(order_id)')
            connection.execute('CREATE TEMP TABLE conflicting_orders AS SELECT order_id FROM staging_rows '
                               'GROUP BY order_id HAVING COUNT(DISTINCT customer_id) > 1 '
                               'OR COUNT(DISTINCT transaction_date) > 1 OR COUNT(DISTINCT country) > 1')
            for (source_row,) in connection.execute(
                'SELECT source_row FROM staging_rows WHERE order_id IN (SELECT order_id FROM conflicting_orders)'
            ):
                counts['rejected_rows'] += 1
                reasons['inconsistent_order_metadata'] += 1
                rejects.writerow((source_row, 'inconsistent_order_metadata'))
            connection.execute('DELETE FROM staging_rows WHERE order_id IN (SELECT order_id FROM conflicting_orders)')
        connection.executescript(Path(__file__).with_name('schema.sql').read_text(encoding='utf-8'))
        connection.execute('CREATE TEMP TABLE descriptions (product_id TEXT, description TEXT, '
                           'PRIMARY KEY(product_id, description))')
        money_total = Decimal(0)
        sales_total = Decimal(0)
        with (staging / 'transactions.csv').open('w', newline='', encoding='utf-8') as stage_file:
            writer = csv.DictWriter(stage_file, fieldnames=FIELDS)
            writer.writeheader()
            for (payload,) in connection.execute('SELECT payload FROM staging_rows ORDER BY source_row'):
                row = json.loads(payload)
                writer.writerow(row)
                counts['accepted_rows'] += 1
                for warning, condition in (
                    ('missing_customer', not row['customer_id']),
                    ('missing_description', not row['description']),
                    ('missing_country', not row['country']),
                    ('nonstandard_product_code', row['nonstandard_code']),
                    ('zero_price', Decimal(row['unit_price']) == 0),
                    ('negative_quantity', row['quantity'] < 0),
                    ('cancellation', row['is_cancellation']),
                    ('large_quantity', abs(row['quantity']) > 10000),
                    ('large_price', Decimal(row['unit_price']) > 10000),
                ):
                    if condition:
                        warnings[warning] += 1
                stamp = datetime.fromisoformat(row['transaction_date'])
                connection.execute('INSERT OR IGNORE INTO dim_date VALUES (?,?,?,?,?)', (
                    stamp.date().isoformat(), stamp.year, stamp.month, stamp.day, stamp.weekday(),
                ))
                connection.execute('INSERT OR IGNORE INTO dim_product VALUES (?,?,?,?,?)', (
                    row['product_id'], row['description'], 0, row['nonstandard_code'], '',
                ))
                if row['description']:
                    connection.execute('INSERT OR IGNORE INTO descriptions VALUES (?,?)',
                                       (row['product_id'], row['description']))
                    connection.execute("UPDATE dim_product SET description=? WHERE product_id=? AND description=''",
                                       (row['description'], row['product_id']))
                if row['customer_id']:
                    connection.execute('INSERT OR IGNORE INTO dim_customer VALUES (?)', (row['customer_id'],))
                connection.execute('INSERT OR IGNORE INTO fact_order VALUES (?,?,?,?,?,?)', (
                    row['order_id'], row['customer_id'] or None, row['transaction_date'],
                    stamp.date().isoformat(), row['country'], row['is_cancellation'],
                ))
                eligible = int(row['quantity'] > 0 and Decimal(row['unit_price']) > 0 and not row['is_cancellation'])
                connection.execute('INSERT INTO fact_transaction VALUES (?,?,?,?,?,?,?,?)', (
                    row['source_row'], row['order_id'], row['product_id'], row['description'],
                    row['quantity'], row['unit_price'], row['line_revenue'], eligible,
                ))
                money_total += Decimal(row['line_revenue'])
                if eligible:
                    counts['sales_rows'] += 1
                    sales_total += Decimal(row['line_revenue'])
        connection.execute('UPDATE dim_product SET description_variants = '
                           '(SELECT COUNT(*) FROM descriptions d WHERE d.product_id=dim_product.product_id)')
        connection.execute('DROP TABLE staging_rows')
        for table in ('dim_date', 'dim_product', 'dim_customer', 'fact_order', 'fact_transaction'):
            cursor = connection.execute(f'SELECT * FROM {table} ORDER BY 1')
            export_csv(curated / f'{table}.csv', [col[0] for col in cursor.description], cursor)
        cursor = connection.execute('SELECT * FROM sales_transactions ORDER BY source_row')
        export_csv(curated / 'transactions.csv', [col[0] for col in cursor.description], cursor)
        if connection.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('Warehouse foreign key check failed')
        if connection.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Warehouse integrity check failed')
        for key in ('input_rows', 'accepted_rows', 'rejected_rows', 'duplicate_rows', 'sales_rows'):
            counts.setdefault(key, 0)
        if counts['input_rows'] != counts['accepted_rows'] + counts['rejected_rows'] + counts['duplicate_rows']:
            raise ValueError('Input/output row reconciliation failed')
        connection.commit()
    finally:
        connection.close()
    if sha256(source) != digest:
        raise ValueError('Source changed during the run; outputs are incomplete')
    report = {
        'contract_version': 1, 'source_name': source.name, 'source_sha256': digest,
        'source_url': None if fixture else DATASET_URL,
        'data_kind': 'synthetic_test_fixture' if fixture else ('source_prefix_sample' if limit else 'full_source'),
        'row_limit': limit, 'currency': 'GBP', 'counts': dict(counts),
        'rejection_reasons': dict(sorted(reasons.items())), 'warnings': dict(sorted(warnings.items())),
        'signed_line_value': format(money_total, 'f'), 'positive_sales_line_value': format(sales_total, 'f'),
        'outputs_sha256': {str(path.relative_to(output)).replace('\\', '/'): sha256(path)
                           for path in sorted(output.rglob('*.csv'))},
    }
    (output / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New run directory; existing directories are preserved')
    parser.add_argument('--limit', type=int, help='First N source rows; not a representative sample')
    parser.add_argument('--fixture', action='store_true', help='Label input as synthetic test data')
    args = parser.parse_args()
    print(json.dumps(run(args.input, args.output, args.limit, args.fixture), indent=2))


if __name__ == '__main__':
    main()

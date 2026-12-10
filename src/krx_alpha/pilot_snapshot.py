"""Publish and independently verify a content-addressed pilot snapshot."""

import errno
import hashlib
import json
import re
from datetime import date, time
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from .pilot import END, INSTRUMENTS, KIWOOM_MINUTE_INTERVAL, START, VERSIONS
from .pilot_calendar import pilot_calendar
from .pilot_storage import canonical_json, digest

FORMAT_VERSION = 1
TABLES = {
    'instruments': 'SELECT * FROM snapshot_instruments',
    'sources': 'SELECT * FROM snapshot_sources',
    'trading_calendar': 'SELECT * FROM snapshot_calendar',
    'price_bars': 'SELECT * FROM snapshot_prices',
    'ingest_batches': """
        SELECT b.* FROM ingest_batches b
        SEMI JOIN (SELECT DISTINCT batch_id FROM snapshot_prices) p USING (batch_id)
    """,
    'daily_source_coverage': """
        SELECT ticker, trade_date,
               count(*) FILTER (source_id = 'kis') AS kis_daily_rows,
               count(*) FILTER (source_id = 'kiwoom') AS kiwoom_five_rows
        FROM snapshot_prices GROUP BY ticker, trade_date
    """,
}


def scope():
    return {'from': str(START), 'to': str(END), 'tickers': sorted(INSTRUMENTS), 'sources': sorted(VERSIONS)}


def initialize_snapshot(db):
    db.execute("""
        CREATE TEMP TABLE snapshot_calendar (
            trade_date DATE, market_status VARCHAR, planned_open_kst TIME,
            planned_close_kst TIME, reason VARCHAR, evidence_url VARCHAR
        )
    """)
    schedule = list(pilot_calendar())
    db.executemany('INSERT INTO snapshot_calendar VALUES (?, ?, ?, ?, ?, ?)', schedule)
    db.execute("""
        CREATE TEMP TABLE snapshot_instruments AS
        SELECT * FROM instruments WHERE ticker IN (SELECT unnest(?::VARCHAR[]))
    """, [list(INSTRUMENTS)])
    db.execute("""
        CREATE TEMP TABLE snapshot_sources AS
        SELECT * FROM sources WHERE source_id IN (SELECT unnest(?::VARCHAR[]))
    """, [list(VERSIONS)])
    if dict(db.execute('SELECT source_id, interval_minutes FROM snapshot_sources').fetchall()) != {
        'kis': 1440, 'kiwoom': KIWOOM_MINUTE_INTERVAL,
    }:
        raise ValueError('cached source intervals differ from the requested snapshot')
    db.execute("""
        CREATE TEMP VIEW snapshot_prices AS
        SELECT b.* FROM current_price_bars b
        SEMI JOIN snapshot_instruments USING (ticker)
        SEMI JOIN snapshot_sources USING (source_id)
        SEMI JOIN snapshot_calendar USING (trade_date)
    """)
    scheduled = {(day, ticker) for day, status, *_ in schedule if status.startswith('open_')
                 for ticker in INSTRUMENTS}
    coverage = db.execute(TABLES['daily_source_coverage']).fetchall()
    observed = {(day, ticker) for ticker, day, *_ in coverage}
    incomplete = sum(kis != 1 or kiwoom == 0 for _, _, kis, kiwoom in coverage)
    missing, unexpected = len(scheduled - observed), len(observed - scheduled)
    if missing or unexpected or incomplete:
        raise ValueError(f'pilot coverage mismatch (missing={missing}, unexpected={unexpected}, '
                         f'incomplete={incomplete})')


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(db, path):
    check = db.execute('DESCRIBE SELECT * FROM read_parquet(?)', [str(path)])
    schema = [[name, kind] for name, kind, *_ in check.fetchall()]
    cursor = db.execute('SELECT * FROM read_parquet(?) ORDER BY ALL', [str(path)])
    logical = hashlib.sha256()
    rows = 0
    while chunk := cursor.fetchmany(2048):
        rows += len(chunk)
        for row in chunk:
            cells = [value.isoformat() if isinstance(value, (date, time)) else value for value in row]
            logical.update((canonical_json(cells) + '\n').encode('utf-8'))
    return {'columns': schema, 'rows': rows, 'logical_sha256': logical.hexdigest(),
            'file_sha256': file_hash(path)}


def logical_manifest(files, snapshot_scope):
    return {
        'format_version': FORMAT_VERSION, 'scope': snapshot_scope,
        'files': {name: {k: v for k, v in entry.items() if k != 'file_sha256'}
                  for name, entry in files.items()},
    }


def read_manifest(folder):
    path = folder / 'manifest.json'
    if folder.is_symlink() or not path.is_file() or path.is_symlink():
        raise ValueError('missing or invalid snapshot manifest')
    return json.loads(path.read_text(encoding='utf-8'))


def verify_snapshot(folder, expected_id):
    if not re.fullmatch(r'[0-9a-f]{64}', expected_id):
        raise ValueError('invalid snapshot ID')
    try:
        manifest = read_manifest(folder)
        files = manifest['files']
        if set(files) != {f'{table}.parquet' for table in TABLES}:
            raise ValueError('invalid snapshot file set')
        logical = logical_manifest(files, manifest['scope'])
        dataset_id = digest(canonical_json(logical))
        if manifest != {**logical, 'files': files, 'dataset_id': dataset_id} or dataset_id != expected_id:
            raise ValueError('snapshot identity does not match its manifest')
        with duckdb.connect() as db:
            db.execute("SET TimeZone = 'UTC'")
            for name, entry in files.items():
                path = folder / name
                if path.is_symlink() or not path.is_file() or file_hash(path) != entry['file_sha256']:
                    raise ValueError(f'snapshot file hash mismatch: {name}')
                if inventory(db, path) != entry:
                    raise ValueError(f'snapshot logical contents mismatch: {name}')
        return manifest
    except (TypeError, KeyError, AttributeError, duckdb.Error) as error:
        raise ValueError('invalid snapshot contents') from error


def create_snapshot(database, output):
    if database.is_symlink() or not database.is_file():
        raise ValueError('pilot database is missing or is a symbolic link')
    if output.is_symlink():
        raise ValueError('snapshot root must be a private local directory')
    output.mkdir(mode=0o700, exist_ok=True)
    with TemporaryDirectory(prefix='.building-', dir=output) as temp:
        staging = Path(temp)
        with duckdb.connect(str(database), read_only=True) as db:
            db.execute("SET TimeZone = 'UTC'")
            db.begin()
            initialize_snapshot(db)
            files = {}
            for table, query in TABLES.items():
                path = staging / f'{table}.parquet'
                copied, = db.execute(f'COPY ({query} ORDER BY ALL) TO ? (FORMAT PARQUET)',
                                     [str(path)]).fetchone()
                entry = inventory(db, path)
                if copied != entry['rows']:
                    raise ValueError(f'snapshot row count mismatch: {table}')
                files[path.name] = entry
            db.commit()
        logical = logical_manifest(files, scope())
        dataset_id = digest(canonical_json(logical))
        manifest = {**logical, 'files': files, 'dataset_id': dataset_id}
        (staging / 'manifest.json').write_text(canonical_json(manifest) + '\n', encoding='utf-8')
        target = output / dataset_id
        if not target.exists() and not target.is_symlink():
            verify_snapshot(staging, dataset_id)
            try:
                staging.rename(target)
            except OSError as error:
                if error.errno not in {errno.EEXIST, errno.ENOTEMPTY}:
                    raise
            else:
                return manifest
        return verify_snapshot(target, dataset_id)

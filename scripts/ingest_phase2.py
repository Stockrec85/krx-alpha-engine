"""Load the approved four-instrument KRX pilot into an external private DuckDB."""

import argparse
import json
import logging
import os
from pathlib import Path
from uuid import uuid4

import duckdb
import requests
import yaml
from dotenv import load_dotenv

from krx_alpha.ingestion.common import (
    AuthenticationFailed, Blocked, Checkpoints, CollectorError, Pace, Transport, private_root,
)
from krx_alpha.ingestion.kis_collector import KisCollector
from krx_alpha.ingestion.kiwoom_collector import KiwoomCollector
from krx_alpha.pilot import VERSIONS, fetch_batch, units
from krx_alpha.pilot_storage import fail_attempt, initialize, start_attempt, store_batch

ROOT = Path(__file__).resolve().parents[1]
COLLECTORS = {'kis': KisCollector, 'kiwoom': KiwoomCollector}


def ingest(db, checkpoints, config, *, refresh=False, cached_only=False):
    run_id = str(uuid4())
    failures = 0
    with requests.Session() as session:
        for provider, factory in COLLECTORS.items():
            transport = Transport(
                Pace(config['min_interval_seconds'][provider + '_live'], config['max_attempts']),
                config['request_timeout_seconds'], session,
            )
            collector = None
            unavailable = None
            for ticker, first, last in units(provider):
                attempt = (run_id, provider, ticker, first, last)
                start_attempt(db, attempt)

                def collect():
                    nonlocal collector
                    if cached_only:
                        raise CollectorError('checkpoint_missing')
                    if unavailable:
                        raise Blocked(unavailable)
                    if collector is None:
                        collector = factory(transport, 'live')
                    return fetch_batch(provider, collector, ticker, first, last)

                try:
                    result, retrieved_at, cached = checkpoints.run(
                        provider, VERSIONS[provider], [ticker, str(first), str(last)], collect,
                        refresh=refresh,
                    )
                    store_batch(db, attempt, result, retrieved_at, cached)
                except CollectorError as error:
                    fail_attempt(db, attempt, error.code)
                    failures += 1
                    if isinstance(error, (AuthenticationFailed, Blocked)) or error.code in {
                            'http_401', 'http_403', 'http_429', 'kis_EGW00201'}:
                        unavailable = error.code
                except (ValueError, TypeError, KeyError, OverflowError, duckdb.Error):
                    fail_attempt(db, attempt, 'invalid_batch_or_write_failed')
                    failures += 1
                except KeyboardInterrupt:
                    fail_attempt(db, attempt, 'interrupted')
                    raise
    return run_id, failures


def summary(db, run_id):
    attempts = db.execute("""
        SELECT outcome, count(*) FROM ingest_attempts WHERE run_id = ? GROUP BY outcome
    """, [run_id]).fetchall()
    source_rows = db.execute("""
        SELECT source_id, count(*) FROM current_price_bars GROUP BY source_id
    """).fetchall()
    coverage = db.execute("""
        SELECT ticker,
               count(*) FILTER (kis_daily_rows > 0),
               count(*) FILTER (kiwoom_five_rows > 0),
               count(*) FILTER (kis_daily_rows > 0 AND kiwoom_five_rows > 0)
        FROM daily_source_coverage GROUP BY ticker ORDER BY ticker
    """).fetchall()
    revisions, = db.execute("""
        SELECT coalesce(sum(inserted_revisions), 0) FROM ingest_attempts WHERE run_id = ?
    """, [run_id]).fetchone()
    return {
        'run_id': run_id, 'attempts': dict(attempts), 'inserted_revisions': revisions,
        'current_rows': dict(source_rows),
        'coverage': [{'ticker': ticker, 'kis_days': kis, 'kiwoom_days': kiwoom, 'shared_days': shared}
                     for ticker, kis, kiwoom, shared in coverage],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--refresh', action='store_true', help='Fetch the approved scope again')
    mode.add_argument('--cached-only', action='store_true', help='Replay without provider requests')
    args = parser.parse_args()
    if os.name != 'nt':
        os.umask(0o077)
    load_dotenv(ROOT / '.env', interpolate=False)
    logging.basicConfig(level=logging.WARNING, format='%(levelname)s %(message)s')
    config = yaml.safe_load((ROOT / 'config/data_sources.yaml').read_text(encoding='utf-8'))
    folder = private_root(args.private_dir, ROOT)
    path = folder / 'market.duckdb'
    checkpoints_path = folder / 'checkpoints'
    if path.is_symlink() or path.with_suffix('.duckdb.wal').is_symlink() or checkpoints_path.is_symlink():
        parser.error('database and checkpoints must reside directly in the private folder')
    checkpoints_path.mkdir(mode=0o700, exist_ok=True)
    try:
        with duckdb.connect(str(path)) as db, Checkpoints(checkpoints_path) as checkpoints:
            if os.name != 'nt':
                path.chmod(0o600)
            initialize(db)
            run_id, failures = ingest(db, checkpoints, config,
                                      refresh=args.refresh, cached_only=args.cached_only)
            print(json.dumps(summary(db, run_id), ensure_ascii=False, indent=2))
    except KeyboardInterrupt:
        return 130
    return 2 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

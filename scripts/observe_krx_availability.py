"""Record when official KRX inputs were actually visible to this collector."""

import argparse
from datetime import date, datetime, time, timezone
import json
import os
from pathlib import Path
import sqlite3
from time import monotonic, sleep

import requests
from dotenv import load_dotenv

from audit_krx_daily import ROUTES, daily_trades
from ingest_phase2 import ROOT
from krx_alpha.historical_universe import KRX_HOST, MARKETS, decode_day
from krx_alpha.ingestion.common import CollectorError, Pace, Transport, private_root, records, require_env
from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.pilot_calendar import pilot_calendar
from krx_alpha.pilot_storage import canonical_json, digest


SCHEMA = """
CREATE TABLE IF NOT EXISTS payloads (sha256 TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS observations (
    trade_date TEXT, dataset TEXT, market TEXT, observed_at TEXT, status TEXT NOT NULL,
    row_count INTEGER, payload_sha256 TEXT REFERENCES payloads(sha256),
    PRIMARY KEY (trade_date, dataset, market, observed_at)
);
CREATE TABLE IF NOT EXISTS input_snapshots (
    trade_date TEXT, fingerprint TEXT, observed_available_at TEXT NOT NULL, matched_rows INTEGER NOT NULL,
    calendar_basis TEXT NOT NULL, source_receipts TEXT NOT NULL, PRIMARY KEY (trade_date, fingerprint)
);
"""


def session_close(day):
    for calendar_day, status, _, close, *_ in pilot_calendar():
        if calendar_day == day:
            if not status.startswith('open_'):
                raise ValueError('the KRX calendar identifies a closure on the requested day')
            return datetime.combine(day, close, SEOUL), 'verified_calendar'
    # The maintained pilot calendar ends December 4. Preserve the assumption in the evidence.
    return datetime.combine(day, time(15, 30), SEOUL), 'standard_close_assumption'


def collect_once(day, transport, key):
    observations = []
    for dataset, routes in (('members', MARKETS), ('trades', ROUTES)):
        for market, route in routes.items():
            payload, rows = None, None
            try:
                payload, _ = transport.request(
                    'GET', f'{KRX_HOST}/svc/apis/sto/{route}', label=f'krx:availability:{dataset}:{market}',
                    params={'basDd': day.strftime('%Y%m%d')}, headers={'AUTH_KEY': key},
                )
                observed = datetime.now(timezone.utc)
                rows = records(payload, 'OutBlock_1')
                status = 'returned' if rows else 'empty'
            except CollectorError as error:
                observed = datetime.now(timezone.utc)
                status = error.code
            observations.append({'dataset': dataset, 'market': market, 'observed_at': observed,
                                 'status': status, 'rows': len(rows) if rows is not None else None,
                                 'payload': payload})
    return observations


def record_observations(db, day, observations, close, calendar_basis):
    returned = {(item['dataset'], item['market']): item for item in observations if item['status'] == 'returned'}
    by_market = {market: returned['members', market]['payload']
                 for market in MARKETS if ('members', market) in returned}
    members = None
    issues = []
    if set(by_market) == MARKETS.keys():
        try:
            members = decode_day(day, by_market)
        except CollectorError as error:
            issues.append(error.code)
    trades = {}
    for market in ROUTES:
        if ('trades', market) in returned:
            item = returned['trades', market]
            try:
                trades[market] = daily_trades(item['payload'], day)
            except CollectorError as error:
                issues.append(error.code)

    receipts, summary = [], []
    with db:
        for item in observations:
            dataset, market = item['dataset'], item['market']
            observed = item['observed_at'].astimezone(timezone.utc).isoformat(timespec='microseconds')
            valid = (dataset == 'members' and members is not None or
                     dataset == 'trades' and market in trades)
            status = item['status']
            sha = None
            if valid:
                status = 'verified'
                body = canonical_json(item['payload'])
                sha = digest(body)
                db.execute('INSERT OR IGNORE INTO payloads VALUES (?, ?)', [sha, body])
                receipts.append({'dataset': dataset, 'market': market, 'observed_at': observed, 'sha256': sha})
            db.execute('INSERT INTO observations VALUES (?, ?, ?, ?, ?, ?, ?)',
                       [str(day), dataset, market, observed, status, item['rows'], sha])
            summary.append({'dataset': dataset, 'market': market, 'observed_at': observed,
                            'status': status, 'rows': item['rows']})

        available = None
        matched = None
        if len(receipts) == 4 and all(item['observed_at'] >= close for item in observations):
            matched = sum(ticker in trades[market] for _, ticker, market, *_ in members)
            if matched:
                fingerprint = digest(canonical_json([(r['dataset'], r['market'], r['sha256']) for r in receipts]))
                available = max(r['observed_at'] for r in receipts)
                db.execute("""
                    INSERT INTO input_snapshots VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT (trade_date, fingerprint) DO UPDATE SET
                        observed_available_at = excluded.observed_available_at,
                        matched_rows = excluded.matched_rows, calendar_basis = excluded.calendar_basis,
                        source_receipts = excluded.source_receipts
                    WHERE excluded.observed_available_at < input_snapshots.observed_available_at
                """,
                           [str(day), fingerprint, available, matched, calendar_basis, canonical_json(receipts)])
                available, = db.execute("""
                    SELECT min(observed_available_at) FROM input_snapshots WHERE trade_date = ?
                """, [str(day)]).fetchone()
    return {'trade_date': str(day), 'calendar_basis': calendar_basis, 'issues': issues,
            'observations': summary, 'matched_rows': matched, 'first_observed_available_at': available}


def snapshot_as_of(db, day, cutoff):
    if cutoff.utcoffset() is None:
        raise ValueError('as-of timestamp must include a UTC offset')
    row = db.execute("""
        SELECT fingerprint, observed_available_at, matched_rows, calendar_basis
        FROM input_snapshots WHERE trade_date = ? AND observed_available_at <= ?
        ORDER BY observed_available_at DESC, fingerprint DESC LIMIT 1
    """, [str(day), cutoff.astimezone(timezone.utc).isoformat(timespec='microseconds')]).fetchone()
    return (dict(zip(('fingerprint', 'observed_available_at', 'matched_rows', 'calendar_basis'), row, strict=True))
            if row else None)


def read_snapshot_payloads(db, day, snapshot):
    stored, = db.execute('SELECT source_receipts FROM input_snapshots WHERE trade_date = ? AND fingerprint = ?',
                         [str(day), snapshot['fingerprint']]).fetchone()
    receipts = json.loads(stored)
    fingerprint = digest(canonical_json([(r['dataset'], r['market'], r['sha256']) for r in receipts]))
    if fingerprint != snapshot['fingerprint'] or max(r['observed_at'] for r in receipts) != snapshot['observed_available_at']:
        raise ValueError('KRX snapshot receipts do not match the recorded availability')
    payloads = {}
    for receipt in receipts:
        body, = db.execute('SELECT body FROM payloads WHERE sha256 = ?', [receipt['sha256']]).fetchone()
        if digest(body) != receipt['sha256']:
            raise ValueError('KRX snapshot payload does not match the recorded hash')
        payloads[receipt['dataset'], receipt['market']] = json.loads(body)
    if set(payloads) != {(dataset, market) for dataset in ('members', 'trades') for market in MARKETS}:
        raise ValueError('KRX snapshot requires both markets and both sources')
    return payloads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    parser.add_argument('--date', type=date.fromisoformat, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--watch-minutes', type=int, default=0)
    mode.add_argument('--as-of', type=datetime.fromisoformat, help='Read only a snapshot actually observed by this time')
    parser.add_argument('--poll-seconds', type=int, default=60, help='Seconds between observations while watching')
    args = parser.parse_args()
    if not 0 <= args.watch_minutes or args.date > datetime.now(SEOUL).date():
        parser.error('provide a nonnegative watch duration and a date no later than today in Asia/Seoul')
    if args.poll_seconds < 1:
        parser.error('poll interval must be positive')
    os.umask(0o077)
    try:
        close, basis = session_close(args.date)
        folder = private_root(args.private_dir, ROOT)
        store = folder / 'krx-availability.sqlite3'
        if store.is_symlink():
            raise ValueError('availability database must stay in the private folder')
        if args.as_of is not None:
            with sqlite3.connect(f'{store.as_uri()}?mode=ro', uri=True) as db:
                snapshot = snapshot_as_of(db, args.date, args.as_of)
            print(json.dumps({'trade_date': str(args.date), 'as_of': args.as_of.isoformat(), 'snapshot': snapshot}))
            return 0 if snapshot else 2
        load_dotenv(ROOT / '.env', interpolate=False)
        key, = require_env('KRX_API_KEY')
        with requests.Session() as session, sqlite3.connect(store, timeout=30) as db:
            db.executescript(SCHEMA)
            transport = Transport(Pace(1.1, 2), 20, session)
            deadline = monotonic() + args.watch_minutes * 60
            while True:
                result = record_observations(db, args.date, collect_once(args.date, transport, key), close, basis)
                print(json.dumps(result), flush=True)
                if result['first_observed_available_at']:
                    return 0
                if monotonic() >= deadline or any(row['status'] in {'http_401', 'http_403', 'http_429'}
                                                  for row in result['observations']):
                    return 2
                sleep(min(args.poll_seconds, max(0, deadline - monotonic())))
    except CollectorError as error:
        parser.error(error.code)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    raise SystemExit(main())

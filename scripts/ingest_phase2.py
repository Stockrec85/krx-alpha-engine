"""Load the KRX pilot or a dated expansion cohort into an external private DuckDB."""

import argparse
import json
import logging
import os
from datetime import date, datetime, time
from pathlib import Path
from uuid import uuid4

import duckdb
import requests
import yaml
from dotenv import load_dotenv

from krx_alpha.expansion_plan import PER_MARKET, plan_id, read_plan, select_dated_cohort
from krx_alpha.ingestion.common import (
    AuthenticationFailed, Blocked, Checkpoints, CollectorError, Pace, Transport, private_root,
)
from krx_alpha.ingestion.kis_collector import KisCollector
from krx_alpha.ingestion.kiwoom_collector import KiwoomCollector
from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.pilot import VERSIONS, fetch_batch, units
from krx_alpha.pilot_storage import fail_attempt, initialize, start_attempt, store_batch

ROOT = Path(__file__).resolve().parents[1]
COLLECTORS = {'kis': KisCollector, 'kiwoom': KiwoomCollector}


def load_expansion_plan(plan_path):
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    identifier = plan.pop('plan_id')
    total = 2 * PER_MARKET
    if plan_id(plan) != identifier or len(plan['securities']) != total:
        raise ValueError('invalid 100-stock plan')
    instruments = {entry['isin'] for entry in plan['securities']}
    if len(instruments) != total:
        raise ValueError('100-stock plan contains repeated instruments')
    return plan, instruments


def universe_database(folder):
    database = folder / 'universe.duckdb'
    if database.is_symlink() or not database.is_file():
        raise ValueError('private KRX universe database is missing')
    return database


def expansion_cohort(folder, plan_path, day):
    _, instruments = load_expansion_plan(plan_path)
    with duckdb.connect(str(universe_database(folder)), read_only=True) as db:
        roster = db.execute("""
            SELECT isin, ticker, market, snapshot_id, share_class, name
            FROM latest_universe_members WHERE trade_date = ?
        """, [day]).fetchall()
    if {row[2] for row in roster} != {'KOSPI', 'KOSDAQ'}:
        raise ValueError('verified KRX roster for both markets is missing for the requested date')
    cohort = select_dated_cohort([(isin, ticker, market, share_class, name)
                                  for isin, ticker, market, _, share_class, name in roster], instruments)
    replaced = sum(isin not in instruments for isin, _, _ in cohort.values())
    return cohort, roster[0][3], replaced


def historical_batches(folder, plan_path):
    plan, _ = load_expansion_plan(plan_path)
    with duckdb.connect(str(universe_database(folder)), read_only=True) as db:
        if read_plan(db) != plan:
            raise ValueError('historical plan differs from the verified trading-day snapshots')
        identities = db.execute("""
            SELECT ticker, isin, arg_max(name, trade_date), arg_max(market, trade_date)
            FROM latest_universe_members
            WHERE trade_date BETWEEN ? AND ? AND share_class = '보통주'
              AND ticker IN (SELECT unnest(?::VARCHAR[]))
            GROUP BY ticker, isin
        """, [plan['from'], plan['to'], sorted({job['ticker'] for job in plan['jobs']})]).fetchall()
    identity_by_pair = {(ticker, isin): (name, market) for ticker, isin, name, market in identities}
    cohort = {job['ticker']: (job['isin'], *identity_by_pair[job['ticker'], job['isin']]) for job in plan['jobs']}
    batches = {provider: [] for provider in VERSIONS}
    expected = {provider: set() for provider in VERSIONS}
    days = sorted(plan['universe_snapshots'])
    for job in plan['jobs']:
        ticker, first, last, provider = (job[k] for k in ('ticker', 'from', 'to', 'provider'))
        batches[provider].append((ticker, date.fromisoformat(first), date.fromisoformat(last)))
        expected[provider].update((ticker, date.fromisoformat(day)) for day in days if first <= day <= last)
    return cohort, batches, expected, plan


def ingest(db, checkpoints, config, *, refresh=False, cached_only=False, day=None, cohort=None,
           historical=None):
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
            if historical is not None:
                batches = historical[provider]
            elif cohort is not None:
                batches = ((ticker, day, day) for ticker in sorted(cohort))
            else:
                batches = units(provider)
            for ticker, first, last in batches:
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
                    return fetch_batch(provider, collector, ticker, first, last, stop_at_start=cohort is not None)

                try:
                    task = [ticker, str(first), str(last)]
                    if cohort is not None:
                        task.append(cohort[ticker][0])
                    result, retrieved_at, cached = checkpoints.run(
                        provider, VERSIONS[provider], task, collect,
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
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--date', type=date.fromisoformat, help='Date of the verified KRX roster for the expansion run')
    scope.add_argument('--backfill', action='store_true', help='Execute the historical jobs in the verified plan')
    parser.add_argument('--plan', type=Path, help='Private 100-stock plan generated by plan_universe_expansion.py')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--refresh', action='store_true', help='Fetch the approved scope again')
    mode.add_argument('--cached-only', action='store_true', help='Replay without provider requests')
    args = parser.parse_args()
    if bool(args.date or args.backfill) != bool(args.plan):
        parser.error('--date or --backfill requires --plan, and --plan requires one scope')
    now = datetime.now(SEOUL)
    if args.date and (args.date > now.date() or (args.date == now.date() and now.time() < time(15, 30))):
        parser.error('expansion requires a completed trading session in Asia/Seoul')
    if os.name != 'nt':
        os.umask(0o077)
    load_dotenv(ROOT / '.env', interpolate=False)
    logging.basicConfig(level=logging.WARNING, format='%(levelname)s %(message)s')
    config = yaml.safe_load((ROOT / 'config/data_sources.yaml').read_text(encoding='utf-8'))
    folder = private_root(args.private_dir, ROOT)
    cohort = None
    historical = None
    if args.plan:
        if args.plan.resolve().is_relative_to(ROOT):
            parser.error('the expansion plan must be outside the Git checkout')
        try:
            if args.backfill:
                cohort, historical, expected, plan = historical_batches(folder, args.plan)
            else:
                cohort, snapshot, replaced = expansion_cohort(folder, args.plan, args.date)
        except (ValueError, TypeError, KeyError, OSError, duckdb.Error) as error:
            parser.error(str(error))
    path = folder / ('expansion-market.duckdb' if args.plan else 'market.duckdb')
    checkpoints_path = folder / ('expansion-checkpoints' if args.plan else 'checkpoints')
    if path.is_symlink() or path.with_suffix('.duckdb.wal').is_symlink() or checkpoints_path.is_symlink():
        parser.error('database and checkpoints must reside directly in the private folder')
    checkpoints_path.mkdir(mode=0o700, exist_ok=True)
    try:
        with duckdb.connect(str(path)) as db, Checkpoints(checkpoints_path) as checkpoints:
            if os.name != 'nt':
                path.chmod(0o600)
            if cohort is None:
                initialize(db)
            else:
                initialize(db, instruments={})
                db.execute('CREATE TABLE IF NOT EXISTS expansion_ticker_identity (ticker VARCHAR PRIMARY KEY, isin VARCHAR NOT NULL)')
                prior = dict(db.execute('SELECT ticker, isin FROM expansion_ticker_identity').fetchall())
                if any(prior.get(ticker, isin) != isin for ticker, (isin, _, _) in cohort.items()):
                    parser.error('a cohort ticker now maps to a different ISIN in the expansion database')
                with db.cursor() as writer:
                    writer.begin()
                    writer.executemany('INSERT INTO expansion_ticker_identity VALUES (?, ?) ON CONFLICT DO NOTHING',
                                       [(ticker, isin) for ticker, (isin, _, _) in cohort.items()])
                    writer.executemany('INSERT INTO instruments VALUES (?, ?, ?) ON CONFLICT DO NOTHING',
                                       [(ticker, name, market) for ticker, (_, name, market) in cohort.items()])
                    writer.commit()
            run_id, failures = ingest(db, checkpoints, config,
                                      refresh=args.refresh, cached_only=args.cached_only,
                                      day=args.date, cohort=cohort, historical=historical)
            report = summary(db, run_id)
            if cohort is not None:
                if args.backfill:
                    observed = {provider: set() for provider in VERSIONS}
                    for source, ticker, trade_date in db.execute("""
                        SELECT DISTINCT source_id, ticker, trade_date FROM current_price_bars
                        WHERE trade_date BETWEEN ? AND ?
                    """, [plan['from'], plan['to']]).fetchall():
                        observed[source].add((ticker, trade_date))
                    report.update(plan_id=plan_id(plan), scheduled_jobs=plan['job_counts'],
                                  coverage_totals={provider: {'expected': len(days),
                                                              'observed': len(days & observed[provider]),
                                                              'missing': len(days - observed[provider])}
                                                   for provider, days in expected.items()})
                else:
                    report.update(trade_date=str(args.date), universe_snapshot=snapshot,
                                  eligible_instruments=len(cohort), replacements=replaced)
                report['errors'] = db.execute("""
                    SELECT source_id, error_code, count(*) FROM ingest_attempts
                    WHERE run_id = ? AND error_code IS NOT NULL GROUP BY ALL ORDER BY 1, 2
                """, [run_id]).fetchall()
                report['batch_pages'] = db.execute("""
                    SELECT a.source_id, coalesce(b.pagination_stop, 'single_page'), a.cached,
                           count(*), sum(b.pages)
                    FROM ingest_attempts a JOIN ingest_batches b USING (batch_id)
                    WHERE a.run_id = ? GROUP BY ALL ORDER BY 1, 2, 3
                """, [run_id]).fetchall()
                report['elapsed_seconds'], = db.execute("""
                    SELECT date_diff('second', min(started_at), max(finished_at))
                    FROM ingest_attempts WHERE run_id = ?
                """, [run_id]).fetchone()
            print(json.dumps(report, ensure_ascii=False, indent=2))
    except KeyboardInterrupt:
        return 130
    return 2 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

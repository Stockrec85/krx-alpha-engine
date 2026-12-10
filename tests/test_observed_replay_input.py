from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

duckdb = pytest.importorskip('duckdb')

from krx_alpha.backtest.observed_input import create_input, read_input
from krx_alpha.historical_universe import initialize
from krx_alpha.ingestion.quality import SEOUL, stock_bar
from krx_alpha.pilot import INSTRUMENTS
from krx_alpha.pilot_storage import digest, prepare_bars
from krx_alpha.strategy.base import Session

ROOT = Path(__file__).resolve().parents[1]
DAY = date(2026, 12, 11)
SESSION = Session(DAY, datetime(2026, 12, 11, 9, tzinfo=SEOUL), datetime(2026, 12, 11, 15, 30, tzinfo=SEOUL))
CUTOFF = SESSION.closes + timedelta(minutes=30)


@pytest.fixture
def sources(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / 'scripts'))
    import observe_pilot_bars as collector

    ledger = tmp_path / collector.DB_NAME
    roster = tmp_path / 'universe.duckdb'
    calendar = tmp_path / 'calendar.json'
    calendar.write_text(json.dumps({'basis': 'mock KRX calendar', 'sessions': [
        {'date': str(DAY), 'status': 'open', 'open': '09:00', 'close': '15:30'}]}))
    with duckdb.connect(str(roster)) as db:
        initialize(db)
        for seed, received in (('same-day', SESSION.closes), ('after-cutoff', CUTOFF + timedelta(days=1))):
            snapshot = digest(seed)
            db.execute('INSERT INTO universe_snapshots VALUES (?, ?, ?, ?, 2, 2)',
                       [snapshot, DAY, received, 'krx_api'])
            db.execute('INSERT INTO universe_receipts VALUES (?, ?)', [snapshot, received])
            for ticker, (name, market) in INSTRUMENTS.items():
                db.execute('INSERT INTO universe_members VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                           [snapshot, f'KR{ticker}{seed}', ticker, market, name, DAY, 'stock', 'common'])
    with sqlite3.connect(ledger) as db:
        db.executescript(collector.SCHEMA)
        for ticker in INSTRUMENTS:
            daily = stock_bar(ticker, str(DAY), 1440, 'raw', 'daily', 10, 12, 8, 11, 100)
            bars = prepare_bars('kis', ticker, DAY, DAY, [daily])
            when = SESSION.closes + timedelta(seconds=10)
            values = collector.make_observations('kis', bars, SESSION, when, (100, (10, 12, 8, 11)), now=lambda: when)
            collector.record(db, 'kis', ticker, values, SESSION, 'calendar',
                             collector.Receipt('kis', ticker, DAY, when, b'{"fixture":1}'),
                             collector.Receipt('krx', INSTRUMENTS[ticker][1], DAY, when, b'{"fixture":2}'),
                             now=lambda: when)
            minute = stock_bar(ticker, SESSION.opens.isoformat(), 5, 'raw', 'regular', 10, 12, 8, 11, 10,
                               timestamp_basis='start')
            bars = prepare_bars('kiwoom', ticker, DAY, DAY, [minute])
            item, = bars
            for minutes in (3, 6):
                at = SESSION.opens + timedelta(minutes=minutes)
                verified = collector.stamp(at) if minutes == 6 else None
                status = 'observed' if verified else 'awaiting_close_evidence'
                collector.record(db, 'kiwoom', ticker, [(item, collector.stamp(SESSION.opens + timedelta(minutes=5)),
                                 collector.stamp(at), collector.stamp(at), verified, status)],
                                 SESSION, 'calendar', collector.Receipt('kiwoom', ticker, DAY, at,
                                                                        f'{{"fixture":{minutes}}}'.encode()),
                                 now=lambda: at)
    return ledger, calendar, roster


def test_export_excludes_unconfirmed_bars_and_rosters_observed_after_cutoff(sources, tmp_path):
    export = create_input(*sources, DAY, DAY, CUTOFF)
    assert export == create_input(*sources, DAY, DAY, CUTOFF)
    assert export['rosters'][str(DAY)]['snapshot_id'] == digest('same-day')
    assert len(export['bars']) == 8
    assert export['coverage']['unconfirmed_observations'] == {'kiwoom': 4}
    path = tmp_path / 'replay.json'
    path.write_text(json.dumps(export))
    _, sessions, bars, _, _ = read_input(path, 'day')
    assert sessions == (SESSION,)
    assert all(items[0].available_at == SESSION.opens + timedelta(minutes=6) for items in bars.values())
    export['bars'][0]['bar']['close'] = 99
    path.write_text(json.dumps(export))
    with pytest.raises(ValueError, match='hash or format'):
        read_input(path, 'day')


def test_export_preserves_verified_revision_timeline_and_detects_corrupt_payload(sources):
    import observe_pilot_bars as collector
    ledger, _, _ = sources
    source = 'kiwoom'
    ticker = next(iter(INSTRUMENTS))
    with sqlite3.connect(ledger) as db:
        for verified, close in ((SESSION.opens + timedelta(minutes=8), 12), (CUTOFF + timedelta(minutes=1), 13)):
            bar = stock_bar(ticker, SESSION.opens.isoformat(), 5, 'raw', 'regular', 10, 14, 8, close, 10,
                            timestamp_basis='start')
            item, = prepare_bars(source, ticker, DAY, DAY, [bar])
            stamp = collector.stamp(verified)
            receipt = collector.Receipt(source, ticker, DAY, verified, f'{{"close":{close}}}'.encode())
            collector.record(db, source, ticker, [
                (item, collector.stamp(SESSION.opens + timedelta(minutes=5)), stamp, stamp, stamp, 'observed'),
            ], SESSION, 'calendar', receipt, now=lambda: verified)
    exported = create_input(*sources, DAY, DAY, CUTOFF)
    retained = [row for row in exported['bars'] if row['source'] == source and row['ticker'] == ticker]
    assert [(row['revision'], row['bar']['close']) for row in retained] == [(1, 11), (2, 12)]
    assert exported['coverage']['bars_with_verified_revisions'] == 1
    with sqlite3.connect(ledger) as db:
        db.execute('UPDATE response_bodies SET body=? WHERE response_sha256=?',
                   [b'corrupted', retained[0]['response_sha256']])
    with pytest.raises(ValueError, match='corrupted archived response'):
        create_input(*sources, DAY, DAY, CUTOFF)


def test_export_and_backtest_clis_accept_one_new_session_without_live_io(sources, tmp_path):
    ledger, calendar, roster = sources
    env = {**os.environ, 'PYTHONPATH': str(ROOT / 'src')}
    export = subprocess.run([
        sys.executable, str(ROOT / 'scripts/export_pilot_replay.py'),
        '--private-dir', str(tmp_path), '--observations-db', str(ledger), '--session-file', str(calendar),
        '--universe-db', str(roster), '--from', str(DAY), '--to', str(DAY), '--as-of', CUTOFF.isoformat(),
    ], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    info = json.loads(export.stdout)
    inspect = subprocess.run([
        sys.executable, str(ROOT / 'scripts/observe_pilot_bars.py'),
        '--private-dir', str(tmp_path), '--date', str(DAY), '--as-of', CUTOFF.isoformat(),
    ], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    rows = json.loads(inspect.stdout)['observations']
    assert len(rows) == 8
    assert all(row['source_published_at'] is None and row['response_sha256'] for row in rows)
    assert all('body' not in row for row in rows)
    assert info['verified_bars'] == 8
    for strategy in ('day', 'swing'):
        run = subprocess.run([
            sys.executable, str(ROOT / 'scripts/run_backtest.py'), '--private-dir', str(tmp_path),
            '--replay-input', info['input'], '--strategy', strategy,
        ], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
        summary = json.loads(run.stdout)
        assert summary['run_config']['replay_input_sha256'] == info['input_sha256']
        assert {row['metrics']['decision'] for row in summary['symbols'].values()} == {'not_run'}
        curves = tmp_path / 'backtest-runs' / summary['run_id'] / 'equity_curve.json'
        assert all(len(rows) == 1 for rows in json.loads(curves.read_text()).values())


def test_engine_applies_revision_at_its_ingestion_and_excludes_null_observation():
    from types import SimpleNamespace
    from krx_alpha.backtest.engine import run_backtest
    from krx_alpha.strategy.base import Bar

    first = SESSION.opens
    step = timedelta(minutes=5)
    later = first + step
    received = first + timedelta(minutes=6)
    correction = first + timedelta(minutes=12)
    observed = []

    def signal(context):
        observed.append((context.as_of, [bar.close for bar in context.history]))
        return False

    strategy = SimpleNamespace(cadence='day', interval_minutes=5, history_limit=10, should_enter=signal)
    bars = [
        Bar('005930', DAY, first, first + step, received, 10, 20, 8, 11, 100, revision=1),
        Bar('005930', DAY, first, first + step, correction, 10, 20, 8, 12, 100, revision=2),
        Bar('005930', DAY, later, later + step, None, 10, 20, 8, 19, 100, revision=1),
    ]
    result = run_backtest(bars, [SESSION], strategy, tickers=['005930'])
    assert observed == [(received, [11]), (correction, [12])]
    assert result['rejections']['bars_without_availability'] == 1

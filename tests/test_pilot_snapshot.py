from datetime import date, time
from uuid import uuid4

import pytest

duckdb = pytest.importorskip('duckdb')

from krx_alpha import pilot_snapshot
from krx_alpha.backtest.cache import read_snapshot
from krx_alpha.ingestion.quality import stock_bar
from krx_alpha.pilot_calendar import pilot_calendar
from krx_alpha.pilot_storage import initialize, start_attempt, store_batch

TICKER = '005930'
DAY = date(2026, 11, 19)
CLOSED = date(2026, 11, 20)


def narrow_scope(monkeypatch, day, closed):
    monkeypatch.setattr(pilot_snapshot, 'START', day)
    monkeypatch.setattr(pilot_snapshot, 'END', closed)
    monkeypatch.setattr(pilot_snapshot, 'INSTRUMENTS', {TICKER: ('삼성전자', 'KOSPI')})
    monkeypatch.setattr(pilot_snapshot, 'pilot_calendar', lambda: [
        (day, 'open_exception', time(10), time(16, 30), '시간 변경', 'example'),
        (closed, 'closed_announced', None, None, '휴장', 'example'),
    ])


def fixture_batch(db, source, day, *, minute_clocks=('16:30:00',)):
    interval = 1440 if source == 'kis' else 5
    timestamps = [str(day)] if source == 'kis' else [f'{day}T{clock}+09:00' for clock in minute_clocks]
    bars = [stock_bar(TICKER, ts, interval, 'raw', 'daily' if source == 'kis' else 'regular',
                      10, 12, 9, 11, 25, timestamp_basis=None if source == 'kis' else 'start') for ts in timestamps]
    attempt = (str(uuid4()), source, TICKER, day, day)
    start_attempt(db, attempt)
    store_batch(db, attempt, {'bars': bars, 'page_sizes': [len(bars)]}, '2026-11-21T01:00:00+00:00', False)


def test_pilot_calendar_covers_closed_and_special_sessions():
    rows = {day: (status, open_, close) for day, status, open_, close, *_ in pilot_calendar()}
    assert len(rows) == 369
    assert sum(status.startswith('open_') for status, _, _ in rows.values()) == 248
    assert rows[date(2026, 7, 17)] == ('closed_announced', None, None)
    assert rows[DAY] == ('open_exception', time(10), time(16, 30))


def test_snapshot_reproduces_and_detects_a_changed_file(tmp_path, monkeypatch):
    narrow_scope(monkeypatch, DAY, CLOSED)
    database = tmp_path / 'market.duckdb'
    with duckdb.connect(str(database)) as db:
        initialize(db)
        fixture_batch(db, 'kis', DAY)
        fixture_batch(db, 'kiwoom', DAY)

    first = pilot_snapshot.create_snapshot(database, tmp_path / 'first')
    second = pilot_snapshot.create_snapshot(database, tmp_path / 'second')
    assert first == second
    dataset_id = first['dataset_id']
    folder = tmp_path / 'first' / dataset_id
    assert first['files']['price_bars.parquet']['rows'] == 2
    assert first['files']['trading_calendar.parquet']['rows'] == 2
    # Verification uses the saved scope, even after the default pilot range changes.
    monkeypatch.setattr(pilot_snapshot, 'END', date(2026, 12, 4))
    assert pilot_snapshot.verify_snapshot(folder, dataset_id) == first
    with (folder / 'price_bars.parquet').open('ab') as stream:
        stream.write(b'invalid')
    with pytest.raises(ValueError, match='snapshot file hash mismatch'):
        pilot_snapshot.verify_snapshot(folder, dataset_id)


def test_snapshot_refuses_a_missing_source_day(tmp_path, monkeypatch):
    narrow_scope(monkeypatch, DAY, CLOSED)
    database = tmp_path / 'market.duckdb'
    with duckdb.connect(str(database)) as db:
        initialize(db)
        fixture_batch(db, 'kis', DAY)
    output = tmp_path / 'snapshots'
    with pytest.raises(ValueError, match='coverage mismatch.*incomplete=1'):
        pilot_snapshot.create_snapshot(database, output)
    assert list(output.iterdir()) == []


def test_snapshot_and_backtest_reader_preserve_five_minute_opening_labels(tmp_path, monkeypatch):
    narrow_scope(monkeypatch, DAY, CLOSED)
    database = tmp_path / 'market.duckdb'
    with duckdb.connect(str(database)) as db:
        initialize(db)
        fixture_batch(db, 'kis', DAY)
        fixture_batch(db, 'kiwoom', DAY, minute_clocks=('10:00:00', '10:05:00', '16:30:00'))
    output = tmp_path / 'snapshots'
    snapshot = pilot_snapshot.create_snapshot(database, output)
    dataset_id = snapshot['dataset_id']
    _, sessions, bars = read_snapshot(output / dataset_id, dataset_id, [TICKER], 'day', 5)
    first, second = bars[TICKER]
    assert first.opens == sessions[0].opens
    assert first.ends == second.opens
    assert (second.opens - first.opens).total_seconds() == 300
    assert first.available_at is None
    with pytest.raises(ValueError, match='5-minute'):
        read_snapshot(output / dataset_id, dataset_id, [TICKER], 'day', 3)

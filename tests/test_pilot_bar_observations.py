from datetime import date, datetime, time, timedelta
from pathlib import Path
import sqlite3

import pytest

from krx_alpha.ingestion.quality import SEOUL, stock_bar
from krx_alpha.pilot_storage import prepare_bars
from krx_alpha.strategy.base import Session


DAY = date(2026, 12, 11)
TICKER = '005930'
SESSION = Session(DAY, datetime.combine(DAY, time(9), SEOUL), datetime.combine(DAY, time(15, 30), SEOUL))


@pytest.fixture
def ledger(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import observe_pilot_bars as module

    with sqlite3.connect(':memory:') as db:
        db.row_factory = sqlite3.Row
        db.executescript(module.SCHEMA)
        yield module, db


def daily(close):
    bar = stock_bar(TICKER, str(DAY), 1440, 'raw', 'daily', 100, 110, 95, close, 80)
    return prepare_bars('kis', TICKER, DAY, DAY, [bar])


def minutes(*clocks):
    bars = [stock_bar(TICKER, f'{DAY}T{clock}+09:00', 5, 'raw', 'regular', 100, 110, 95, 105, 20,
                      timestamp_basis='start') for clock in clocks]
    return prepare_bars('kiwoom', TICKER, DAY, DAY, bars)


def test_as_of_preserves_first_observation_and_withholds_unconfirmed_revision(ledger):
    module, db = ledger
    received = SESSION.closes + timedelta(seconds=5)
    checked = received + timedelta(seconds=2)
    official = 80, (100, 110, 95, 105)
    observed = module.make_observations('kis', daily(105), SESSION, received, official, now=lambda: checked)
    broker = module.Receipt('kis', TICKER, DAY, received, b'{"output2":[]}')
    reference = module.Receipt('krx', 'KOSPI', DAY, received, b'{"OutBlock_1":[]}')
    module.record(db, 'kis', TICKER, observed, SESSION, 'calendar', broker, reference, now=lambda: checked)
    assert module.as_of(db, DAY, received) == []
    first, = module.as_of(db, DAY, checked)
    assert first['available_at'] == first['ingested_at'] == module.stamp(checked)
    assert first['source_published_at'] is None
    assert first['revision'] == 1
    assert first['response_sha256'] == broker.response_sha256
    assert db.execute('SELECT body FROM response_bodies WHERE response_sha256=?',
                      [broker.response_sha256]).fetchone()[0] == broker.body

    revised_at = checked + timedelta(minutes=1)
    disputed = module.make_observations('kis', daily(106), SESSION, revised_at, official, now=lambda: revised_at)
    revised = module.Receipt('kis', TICKER, DAY, revised_at, b'{"output2":[{"fixture":1}]}')
    module.record(db, 'kis', TICKER, disputed, SESSION, 'calendar', revised, reference, now=lambda: revised_at)
    latest, = module.as_of(db, DAY, revised_at)
    assert latest['status'] == 'krx_mismatch'
    assert latest['available_at'] is None
    assert latest['revision'] == 2
    assert latest['bar_sha256'] != first['bar_sha256']
    assert module.as_of(db, DAY, checked) == [first]
    assert db.execute('SELECT count(*) FROM observations').fetchone()[0] == 2


def test_missing_benchmark_or_next_day_cannot_certify_daily_bar(ledger):
    module, _ = ledger
    at = SESSION.closes + timedelta(minutes=1)
    row, = module.make_observations('kis', daily(105), SESSION, at, None, now=lambda: at)
    assert row[-2:] == (None, 'awaiting_krx')
    tomorrow = at + timedelta(days=1)
    with pytest.raises(ValueError, match='target KRX date'):
        list(module.make_observations('kis', daily(105), SESSION, tomorrow, None, now=lambda: tomorrow))


def test_kiwoom_waits_for_later_regular_bar_or_closing_print(ledger):
    module, _ = ledger
    at = SESSION.opens + timedelta(minutes=7)
    first, pending = module.make_observations('kiwoom', minutes('09:00:00', '09:05:00'), SESSION, at, None,
                                             now=lambda: at)
    assert first[-2:] == (module.stamp(at), 'observed')
    assert pending[-2:] == (None, 'awaiting_close_evidence')
    close = SESSION.closes + timedelta(seconds=1)
    last, = module.make_observations('kiwoom', minutes('15:15:00', '15:30:00'), SESSION, close, None,
                                    now=lambda: close)
    assert last[0]['source_label'] == '15:15:00'
    assert last[-2:] == (module.stamp(close), 'observed')


def test_mocked_full_collection_records_all_four_tickers(ledger, monkeypatch):
    module, db = ledger
    at = SESSION.closes + timedelta(minutes=20)
    monkeypatch.setattr(module, 'utc_now', lambda: at)
    monkeypatch.setattr(module, 'ObservedTransport', lambda *_: object())
    monkeypatch.setattr(module, 'KisCollector', lambda *_: object())
    monkeypatch.setattr(module, 'KiwoomCollector', lambda *_: object())
    monkeypatch.setattr(module, 'official_market', lambda _, market, __: (
        {ticker: (80, (100, 110, 95, 105)) for ticker, (_, venue) in module.INSTRUMENTS.items()
         if venue == market}, module.Receipt('krx', market, DAY, at, b'{"fixture":"official"}')))
    monkeypatch.setattr(module, 'collect_bars', lambda _, __, source, ticker, ____: (
        daily(105) if source == 'kis' else minutes('15:15:00', '15:30:00'), at,
        module.Receipt(source, ticker, DAY, at, b'{"fixture":"broker"}')))
    assert module.collect(db, SESSION, 'calendar') == {}
    observations = module.as_of(db, DAY, at)
    assert {(row['source_id'], row['ticker']) for row in observations} == {
        (source, code) for source in ('kis', 'kiwoom') for code in module.INSTRUMENTS
    }
    assert len(observations) == 8
    assert all(row['available_at'] == module.stamp(at) for row in observations)


def test_next_day_krx_verification_uses_archived_receipt_and_never_backdates(ledger, monkeypatch):
    module, db = ledger
    received = SESSION.closes + timedelta(minutes=20)
    verified = received + timedelta(days=1)
    broker = module.Receipt('kis', TICKER, DAY, received, b'{"fixture":"original"}')
    pending = module.make_observations('kis', daily(105), SESSION, received, None, now=lambda: received)
    module.record(db, 'kis', TICKER, pending, SESSION, 'calendar', broker, now=lambda: received)
    monkeypatch.setattr(module, 'utc_now', lambda: verified)
    monkeypatch.setattr(module, 'ObservedTransport', lambda *_: object())
    monkeypatch.setattr(module, 'official_market', lambda _, market, __: (
        {TICKER: (80, (100, 110, 95, 105))}, module.Receipt('krx', market, DAY, verified, b'{"fixture":"KRX"}')))
    assert module.verify_pending(db, SESSION, 'calendar') == {}
    before, = module.as_of(db, DAY, received)
    after, = module.as_of(db, DAY, verified)
    assert before['available_at'] is None
    assert after['available_at'] == module.stamp(verified)
    assert after['received_at'] == module.stamp(received)
    assert before['revision'] == after['revision'] == 1
    assert before['batch_id'] == after['batch_id'] == broker.batch_id


def test_response_capture_keeps_original_bytes_and_skips_authentication(ledger):
    module, _ = ledger

    class Response:
        content = b'{  "fixture": true }'
        headers = {}
        status_code = 200

        def json(self):
            return {'fixture': True}

    class SessionStub:
        def request(self, *args, **kwargs):
            return Response()

    transport = module.ObservedTransport(module.Pace(0, 1), 1, SessionStub())
    transport.receipts = []
    transport.scope = ('kis', TICKER, DAY)
    transport.request('POST', 'https://example.invalid/token', label='kis:auth')
    assert transport.receipts == []
    transport.request('GET', 'https://example.invalid/chart', label='kis:chart')
    receipt, = transport.receipts
    assert receipt.body == Response.content
    assert receipt.received_at.utcoffset() == timedelta(0)

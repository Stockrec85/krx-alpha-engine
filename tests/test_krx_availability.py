from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3

import pytest


@pytest.fixture
def ledger(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import observe_krx_availability as availability

    with sqlite3.connect(':memory:') as db:
        db.executescript(availability.SCHEMA)
        yield availability, db


def observations(day, start, *, blank=False, revised_volume=1):
    items = []
    for market, ticker, isin in (('KOSPI', '005930', 'KR7005930003'),
                                  ('KOSDAQ', '089030', 'KR7089030005')):
        member = {'ISU_SRT_CD': ticker, 'ISU_CD': isin, 'ISU_ABBRV': 'fixture',
                  'MKT_TP_NM': market, 'LIST_DD': '2010-01-04', 'SECUGRP_NM': '주권',
                  'KIND_STKCERT_TP_NM': '보통주'}
        trade = {'ISU_CD': ticker, 'BAS_DD': str(day), 'ACC_TRDVOL': str(revised_volume)}
        for dataset, row in (('members', member), ('trades', trade)):
            empty = blank and market == 'KOSDAQ' and dataset == 'trades'
            items.append({'dataset': dataset, 'market': market, 'observed_at': start + timedelta(seconds=len(items)),
                          'status': 'empty' if empty else 'returned', 'rows': 0 if empty else 1,
                          'payload': {'OutBlock_1': [] if empty else [row]}})
    return items


def test_observation_as_of_uses_the_last_receipt_and_never_backdates_revisions(ledger):
    module, db = ledger
    day = date(2026, 12, 4)
    close = datetime(2026, 12, 4, 6, 30, tzinfo=timezone.utc)
    first = module.record_observations(db, day, observations(day, close), close, 'verified_calendar')
    assert first['matched_rows'] == 2
    assert module.snapshot_as_of(db, day, close + timedelta(seconds=2)) is None
    original = module.snapshot_as_of(db, day, close + timedelta(seconds=3))
    assert original['matched_rows'] == 2
    assert original['observed_available_at'] == first['first_observed_available_at']

    later = close + timedelta(hours=1)
    module.record_observations(db, day, observations(day, later, revised_volume=2), close, 'verified_calendar')
    assert module.snapshot_as_of(db, day, later) == original
    updated = module.snapshot_as_of(db, day, later + timedelta(seconds=3))
    assert updated['fingerprint'] != original['fingerprint']
    assert module.snapshot_as_of(db, day - timedelta(days=1), later) is None


def test_empty_or_preclose_does_not_make_inputs_available(ledger):
    module, db = ledger
    day = date(2026, 12, 4)
    close = datetime(2026, 12, 4, 6, 30, tzinfo=timezone.utc)
    early = module.record_observations(db, day, observations(day, close - timedelta(minutes=1)),
                                       close, 'verified_calendar')
    incomplete = module.record_observations(db, day, observations(day, close, blank=True), close, 'verified_calendar')
    assert early['first_observed_available_at'] is None
    assert incomplete['first_observed_available_at'] is None
    assert module.snapshot_as_of(db, day, close + timedelta(hours=1)) is None
    assert db.execute('SELECT count(*) FROM observations').fetchone() == (8,)


def test_wrong_trade_date_never_makes_snapshot_available(ledger):
    module, db = ledger
    day = date(2026, 12, 4)
    close = datetime(2026, 12, 4, 6, 30, tzinfo=timezone.utc)
    mismatched = observations(day, close)
    mismatched[-1]['payload']['OutBlock_1'][0]['BAS_DD'] = '2026-12-03'
    report = module.record_observations(db, day, mismatched, close, 'verified_calendar')
    assert report['issues'] == ['invalid_krx_daily_row']
    assert module.snapshot_as_of(db, day, close + timedelta(hours=1)) is None

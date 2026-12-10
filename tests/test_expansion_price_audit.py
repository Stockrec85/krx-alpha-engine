from datetime import date, time
from pathlib import Path
from uuid import uuid4

import duckdb

from krx_alpha.ingestion.quality import stock_bar
from krx_alpha.pilot_storage import fail_attempt, initialize, start_attempt, store_batch


def test_price_audit_separates_empty_and_missing_bars(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    from audit_expansion_prices import summarize

    day = date(2026, 11, 19)
    volume = 20
    ticker, empty, unrequested = '005930', '068270', '089030'
    with duckdb.connect() as db:
        initialize(db)
        for source, bar in (
            ('kis', stock_bar(ticker, str(day), 1440, 'raw', 'daily', 10, 12, 9, 11, volume)),
            ('kiwoom', stock_bar(ticker, f'{day}T10:00:00+09:00', 5, 'raw', 'regular',
                                  10, 12, 9, 11, volume, timestamp_basis='start')),
        ):
            attempt = (str(uuid4()), source, ticker, day, day)
            start_attempt(db, attempt)
            store_batch(db, attempt, {'bars': [bar], 'page_sizes': [1]}, f'{day}T09:00:00Z', False)
        attempt = (str(uuid4()), 'kiwoom', empty, day, day)
        start_attempt(db, attempt)
        fail_attempt(db, attempt, 'empty_price_batch')
        result = summarize(db, {'kis': {(ticker, day)}, 'kiwoom': {(t, day) for t in (ticker, empty, unrequested)}},
                           [(day, time(10), time(16, 30))])

    assert result['shared_instrument_days'] == 1
    assert result['sources']['kiwoom']['missing_instrument_days'] == 2
    assert {row['reason']: row['instrument_days'] for row in result['missing']} == {
        'empty_response': 1, 'not_attempted': 1,
    }
    assert result['kiwoom_grid']['outside_session_rows'] == 0
    assert result['kiwoom_grid']['unobserved_continuous_slots'] == 75
    assert result['volume_comparison']['equal_when_both_present'] == 1

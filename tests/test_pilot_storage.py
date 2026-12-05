from datetime import date
from uuid import uuid4

import pytest

duckdb = pytest.importorskip('duckdb')

from krx_alpha.ingestion.common import CollectorError
from krx_alpha.ingestion.quality import stock_bar
from krx_alpha.pilot import fetch_batch
from krx_alpha.pilot_storage import fail_attempt, initialize, start_attempt, store_batch

DAY = date(2026, 11, 19)
TICKER = '005930'


def bar(clock, close=11):
    return stock_bar(TICKER, f'{DAY}T{clock}+09:00', 5, 'raw', 'regular',
                     10, 13, 9, close, 25, timestamp_basis='start')


def test_pilot_replay_revision_and_exception_schedule(tmp_path):
    path = tmp_path / 'market.duckdb'
    with duckdb.connect(str(path)) as db:
        initialize(db)
        initial = {'bars': [bar('15:30:00'), bar('16:30:00')], 'page_sizes': [2]}

        def load(result, received):
            attempt = (str(uuid4()), 'kiwoom', TICKER, DAY, DAY)
            start_attempt(db, attempt)
            return store_batch(db, attempt, result, received, False)

        assert load(initial, '2026-11-20T01:00:00+00:00') == 2
        assert load({'bars': initial['bars'][::-1], 'page_sizes': [2]},
                    '2026-11-20T01:00:00+00:00') == 0
        assert load(initial, '2026-11-21T01:00:00+00:00') == 0
        changed = {'bars': [bar('15:30:00'), bar('16:30:00', close=12)], 'page_sizes': [2]}
        assert load(changed, '2026-11-22T01:00:00+00:00') == 1
        assert load(initial, '2026-11-20T01:00:00+00:00') == 0

    with duckdb.connect(str(path)) as db:
        initialize(db)
        assert db.execute('SELECT count(*) FROM ingest_batches').fetchone() == (3,)
        assert db.execute('SELECT count(*) FROM price_bars').fetchone() == (3,)
        assert db.execute("""
            SELECT source_label, session_segment, revision, close, available_at
            FROM current_price_bars ORDER BY source_label
        """).fetchall() == [
            ('15:30:00', 'continuous', 1, 11, None),
            ('16:30:00', 'closing_auction', 2, 12, None),
        ]


def test_pilot_rolls_back_batch_and_records_failure():
    with duckdb.connect() as db:
        initialize(db)
        attempt = (str(uuid4()), 'kiwoom', TICKER, DAY, DAY)
        start_attempt(db, attempt)
        bad = {'bars': [bar('15:30:00'), {**bar('16:30:00'), 'volume_shares': -1}], 'page_sizes': [2]}
        with pytest.raises(duckdb.ConstraintException):
            store_batch(db, attempt, bad, '2026-11-20T01:00:00+00:00', False)
        fail_attempt(db, attempt, 'invalid_batch_or_write_failed')
        assert db.execute('SELECT count(*) FROM ingest_batches').fetchone() == (0,)
        assert db.execute('SELECT count(*) FROM price_bars').fetchone() == (0,)
        assert db.execute('SELECT outcome, error_code FROM ingest_attempts').fetchone() == (
            'failed', 'invalid_batch_or_write_failed')


def test_pilot_does_not_cache_truncated_kiwoom_batch():
    class Truncated:
        def minutes(self, ticker, interval, *, max_pages, as_of):
            assert (ticker, interval, max_pages, as_of) == (TICKER, 5, 35, DAY)
            return {'bars': [bar('15:30:00')], 'pagination_stop': 'page_cap'}

    with pytest.raises(CollectorError, match='kiwoom_page_cap'):
        fetch_batch('kiwoom', Truncated(), TICKER, DAY, DAY)

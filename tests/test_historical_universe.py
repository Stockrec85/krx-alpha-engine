from datetime import date

import pytest

duckdb = pytest.importorskip('duckdb')

from krx_alpha.historical_universe import decode_day, fetch_market, initialize, store_day
from krx_alpha.ingestion.common import CollectorError


def security(market, ticker, isin, name='테스트'):
    return {'ISU_SRT_CD': ticker, 'ISU_CD': isin, 'ISU_ABBRV': name, 'MKT_TP_NM': market,
            'LIST_DD': '2010-01-04', 'SECUGRP_NM': '주권', 'KIND_STKCERT_TP_NM': '보통주'}


KOSPI = security('KOSPI', '005930', 'KR7005930003')
KOSDAQ = security('KOSDAQ', '089030', 'KR7089030005')


def day_pair(kospi=(), kosdaq=()):
    return {'KOSPI': {'OutBlock_1': [KOSPI, *kospi]}, 'KOSDAQ': {'OutBlock_1': [KOSDAQ, *kosdaq]}}


def test_historical_transfer_uses_requested_market_membership():
    old_day, new_day = date(2018, 2, 8), date(2018, 2, 9)
    old = security('KOSDAQ', '068270', 'KR7068270008')
    new = {**old, 'MKT_TP_NM': 'KOSPI'}
    assert ('KR7068270008', '068270', 'KOSDAQ') in [r[:3] for r in
                                                  decode_day(old_day, day_pair(kosdaq=[old]))]
    assert ('KR7068270008', '068270', 'KOSPI') in [r[:3] for r in
                                                 decode_day(new_day, day_pair(kospi=[new]))]
    with pytest.raises(CollectorError, match='listing_boundary_mismatch'):
        decode_day(old_day, day_pair(kospi=[new]))


def test_rejects_partial_wrong_date_and_duplicate_krx_masters():
    day = date(2026, 12, 4)
    with pytest.raises(CollectorError, match='both_markets_required'):
        decode_day(day, {'KOSPI': day_pair()['KOSPI']})
    with pytest.raises(CollectorError, match='invalid_krx_master_row'):
        decode_day(day, day_pair(kospi=[{**KOSPI, 'BAS_DD': '20261203'}]))
    with pytest.raises(CollectorError, match='duplicate_krx_security'):
        decode_day(day, day_pair(kospi=[KOSPI]))


def test_krx_transport_binds_date_to_market_with_auth_header():
    class Transport:
        def request(self, method, url, **kwargs):
            assert method == 'GET'
            assert url == 'https://data-dbg.krx.co.kr/svc/apis/sto/ksq_isu_base_info'
            assert kwargs['params'] == {'basDd': '20261204'}
            assert kwargs['headers']['AUTH_KEY'] == 'fixture-key'
            return {'OutBlock_1': [KOSDAQ]}, {}

    assert fetch_market(Transport(), 'fixture-key', date(2026, 12, 4), 'KOSDAQ') == {
        'OutBlock_1': [KOSDAQ]}


def test_universe_replay_and_later_receipt_restore_same_content():
    day = date(2026, 12, 4)
    first = day_pair()
    corrected = {'KOSPI': {'OutBlock_1': [{**KOSPI, 'ISU_ABBRV': '수정 명칭'}]},
                 'KOSDAQ': first['KOSDAQ']}
    with duckdb.connect() as db:
        initialize(db)
        normal = store_day(db, day, first, '2026-12-04T10:00:00+00:00', 'krx_api')
        assert store_day(db, day, first, '2026-12-04T10:00:00+00:00', 'krx_api')['replayed']
        store_day(db, day, corrected, '2026-12-04T11:00:00+00:00', 'krx_api')
        assert db.execute("SELECT name FROM latest_universe_members WHERE ticker='005930'").fetchone() == (
            '수정 명칭',)
        assert store_day(db, day, first, '2026-12-04T12:00:00+00:00', 'krx_api')['snapshot_id'] == normal['snapshot_id']
        assert db.execute("SELECT name, available_at FROM latest_universe_members WHERE ticker='005930'").fetchone() == (
            '테스트', None)
        assert db.execute('SELECT count(*) FROM universe_members').fetchone() == (4,)
        assert db.execute('SELECT count(*) FROM universe_receipts').fetchone() == (3,)

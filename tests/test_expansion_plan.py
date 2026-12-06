from datetime import date, timedelta

import pytest

duckdb = pytest.importorskip('duckdb')

from krx_alpha import expansion_plan
from krx_alpha.historical_universe import initialize, store_day


def test_balanced_plan_preserves_only_dated_membership_and_blocks_reuse():
    start = date(2026, 12, 1)
    days = [start + timedelta(days=i) for i in range(4)]
    snapshots = dict.fromkeys(days, 'verified-master')
    current = [(day, f'ISIN{market}{n:02}', f'{prefix}{n:04}', market)
               for market, prefix in (('KOSPI', '11'), ('KOSDAQ', '22'))
               for n in range(50) for day in days]
    current.extend([
        (days[0], 'TRANSFER', '333333', 'KOSDAQ'),
        (days[1], 'TRANSFER', '333333', 'KOSDAQ'),
        (days[2], 'TRANSFER', '333333', 'KOSPI'),
        (days[3], 'TRANSFER', '333333', 'KOSPI'),
        (days[1], 'IPO', '444444', 'KOSDAQ'),
        (days[2], 'IPO', '444444', 'KOSDAQ'),
        (days[3], 'IPO', '444444', 'KOSDAQ'),
    ])
    reused = {'444444'}

    plan = expansion_plan.build_plan(days, snapshots, current, reused)
    assert plan == expansion_plan.build_plan(days, snapshots, reversed(current), reused)
    assert len(plan['securities']) == 100
    assert len({r['isin'] for r in plan['securities']}) == 100
    assert sum(r['selection_market'] == 'KOSPI' for r in plan['securities']) == 50
    spans = next(r['spans'] for r in plan['securities'] if r['isin'] == 'TRANSFER')
    assert spans == [
        {'ticker': '333333', 'market': 'KOSDAQ', 'from': str(days[0]), 'to': str(days[1])},
        {'ticker': '333333', 'market': 'KOSPI', 'from': str(days[2]), 'to': str(days[3])},
    ]
    assert not any(job['ticker'] == '444444' for job in plan['jobs'])
    assert plan['blocked_spans'] == [
        {'isin': 'IPO', 'ticker': '444444', 'market': 'KOSDAQ', 'from': str(days[1]),
         'to': str(days[3]), 'reason': 'ticker_maps_to_multiple_isins'}]
    assert len([job for job in plan['jobs'] if job['isin'] == 'TRANSFER']) == 4


def test_private_db_requires_each_dated_master_before_planning(monkeypatch):
    days = [date(2026, 12, 3), date(2026, 12, 4)]
    monkeypatch.setattr(expansion_plan, 'PER_MARKET', 1)
    monkeypatch.setattr(expansion_plan, 'pilot_calendar', lambda: [(day, 'open_standard_schedule') for day in days])

    def row(market, ticker, isin):
        return {'ISU_SRT_CD': ticker, 'ISU_CD': isin, 'ISU_ABBRV': '테스트',
                'MKT_TP_NM': market, 'LIST_DD': '20100104', 'SECUGRP_NM': '주권',
                'KIND_STKCERT_TP_NM': '보통주'}

    payload = {'KOSPI': {'OutBlock_1': [row('KOSPI', '005930', 'KR7005930003')]},
               'KOSDAQ': {'OutBlock_1': [row('KOSDAQ', '089030', 'KR7089030005')]}}
    with duckdb.connect() as db:
        initialize(db)
        store_day(db, days[0], payload, '2026-12-05T09:00:00+00:00', 'krx_export')
        with pytest.raises(ValueError, match='covers 1/2'):
            expansion_plan.read_plan(db)
        db.rollback()
        store_day(db, days[1], payload, '2026-12-05T09:00:00+00:00', 'krx_export')
        plan = expansion_plan.read_plan(db)
        assert set(plan['universe_snapshots']) == {str(d) for d in days}
        assert plan['job_counts'] == {'kis': 2, 'kiwoom': 2}
        assert expansion_plan.plan_id(plan) == expansion_plan.plan_id(expansion_plan.read_plan(db))

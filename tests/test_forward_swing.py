from datetime import date, timedelta
from dataclasses import asdict
import sqlite3

import pytest


def extension():
    return [{'date': f'2026-12-{day:02}', 'status': 'open', 'open': '09:00', 'close': '15:30'}
            for day in range(7, 12)]


def observe(module, db, session, observed, close_price=100, open_price=100):
    observations = []
    for market, start in (('KOSPI', 1), ('KOSDAQ', 51)):
        members, trades = [], []
        for idx in range(start, start + 50):
            ticker = f'{idx:06}'
            members.append({'ISU_SRT_CD': ticker, 'ISU_CD': f'KR{ticker}0000', 'ISU_ABBRV': 'fixture',
                            'MKT_TP_NM': market, 'LIST_DD': '2010-01-04', 'SECUGRP_NM': '주권',
                            'KIND_STKCERT_TP_NM': '보통주'})
            trades.append({'ISU_CD': ticker, 'BAS_DD': str(session.day), 'ACC_TRDVOL': '11',
                           'LIST_SHRS': '10000', 'TDD_OPNPRC': str(open_price),
                           'TDD_HGPRC': str(max(open_price, close_price)),
                           'TDD_LWPRC': str(min(open_price, close_price)), 'TDD_CLSPRC': str(close_price)})
        for dataset, rows in (('members', members), ('trades', trades)):
            observations.append({'dataset': dataset, 'market': market, 'observed_at': observed,
                                 'status': 'returned', 'rows': len(rows), 'payload': {'OutBlock_1': rows}})
    module.record_observations(db, session.day, observations, session.closes, 'test_calendar')


def test_forward_ranking_uses_only_snapshots_received_by_cutoff(monkeypatch):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import observe_krx_availability as availability
    from prepare_forward_swing import build_report, sessions_through

    entry = date(2026, 12, 11)
    sessions = sessions_through(entry, extension())
    cutoff = sessions[-1].opens - timedelta(minutes=1)
    with sqlite3.connect(':memory:') as db:
        db.executescript(availability.SCHEMA)
        for session in sessions[:-2]:
            observe(availability, db, session, session.closes + timedelta(minutes=1))
        prior = sessions[-2]
        observe(availability, db, prior, cutoff + timedelta(seconds=1), close_price=200)
        report, detail = build_report(db, sessions, cutoff, set())
        assert report['available_history_days'] == 20
        assert report['missing_history_days'] == ['2026-12-10']
        assert not detail

        observe(availability, db, prior, cutoff - timedelta(seconds=1), close_price=105)
        report, detail = build_report(db, sessions, cutoff, set())
        assert report['status'] == 'ready'
        assert report['candidate_counts'] == {'momentum_20': 5, 'deterministic_control': 5}
        for row in detail['rankings']['momentum_20']:
            assert row['return_20'] == pytest.approx(.05)
            assert row['last_input_day'] == '2026-12-10'


def test_calendar_extension_rejects_a_missing_weekday(monkeypatch):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    from prepare_forward_swing import sessions_through

    with pytest.raises(ValueError, match='no session or closure for 2026-12-07'):
        sessions_through(date(2026, 12, 11), extension()[1:])


def test_frozen_decision_survives_reruns_and_waits_for_complete_exit(monkeypatch):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import observe_krx_availability as availability
    from prepare_forward_swing import build_report, calendar_through, planned_horizon, session_record, sessions_through
    from settle_forward_swing import score_frozen
    from krx_alpha.swing_forward_log import SCHEMA, append_outcome, freeze_decision
    from krx_alpha.swing_research import ScenarioCosts

    calendar = extension() + [
        {'date': f'2026-12-{day:02}', 'status': 'open', 'open': '09:00', 'close': '15:30'}
        for day in range(14, 18)
    ]
    entry_day = date(2026, 12, 11)
    sessions = sessions_through(entry_day, calendar)
    entry = sessions[-1]
    cutoff = entry.opens - timedelta(minutes=1)
    with sqlite3.connect(':memory:') as observations, sqlite3.connect(':memory:') as log:
        observations.executescript(availability.SCHEMA)
        log.executescript(SCHEMA)
        for session in sessions[:-1]:
            observe(availability, observations, session, session.closes + timedelta(minutes=1))
        report, payload = build_report(observations, sessions, cutoff, set())
        planned = planned_horizon(entry_day, calendar)
        full = {'report': report, 'horizon': planned, 'prior_session': session_record(sessions[-2]),
                'costs_bps': asdict(ScenarioCosts()), **payload}
        with pytest.raises(ValueError, match='scheduled minute'):
            freeze_decision(log, entry, entry.opens, full)
        frozen = freeze_decision(log, entry, cutoff, full)
        rerun = {**full, 'report': {**report, 'status': 'changed'}}
        assert freeze_decision(log, entry, cutoff + timedelta(seconds=10), rerun) == frozen
        assert score_frozen(frozen, observations, entry.opens)[0]['status'] == 'holding_window_open'

        horizon = calendar_through(date(2026, 12, 17), calendar)[-5:]
        after_close = horizon[-1].closes + timedelta(hours=1)
        assert score_frozen(frozen, observations, after_close)[0]['status'] == 'awaiting_official_data'
        for session in horizon:
            observe(availability, observations, session, session.closes + timedelta(minutes=1), close_price=110)
        outcome, details = score_frozen(frozen, observations, after_close)
        assert outcome['status'] == 'price_proxy_scored'
        assert outcome['strategies']['momentum_20']['statuses'] == {'price_proxy': 5}
        version = append_outcome(log, entry_day, after_close, {'report': outcome, **details})
        assert append_outcome(log, entry_day, after_close + timedelta(hours=1), {'report': outcome, **details}) == version
        assert log.execute('SELECT count(*) FROM outcomes').fetchone() == (1,)


def test_forward_bollinger_freezes_same_entries_for_both_exit_rules(monkeypatch):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import observe_krx_availability as availability
    from prepare_forward_swing import (BOLLINGER_EXITS, BOLLINGER_RULE, build_report, calendar_through,
                                       planned_horizon, session_record, sessions_through)
    from settle_forward_swing import score_frozen
    from krx_alpha.swing_forward_log import SCHEMA, freeze_decision
    from krx_alpha.swing_research import ScenarioCosts

    calendar = extension() + [
        {'date': f'2026-12-{day:02}', 'status': 'open', 'open': '09:00', 'close': '15:30'}
        for day in range(14, 18)
    ]
    entry_day = date(2026, 12, 11)
    sessions = sessions_through(entry_day, calendar)
    entry, prior = sessions[-1], sessions[-2]
    cutoff = entry.opens - timedelta(minutes=1)
    with sqlite3.connect(':memory:') as observations, sqlite3.connect(':memory:') as log:
        observations.executescript(availability.SCHEMA)
        log.executescript(SCHEMA)
        for session in sessions[:-1]:
            observe(availability, observations, session, session.closes + timedelta(minutes=1))
        report, _ = build_report(observations, sessions, cutoff, set(), entry_rule=BOLLINGER_RULE)
        assert report['status'] == 'no_entry_signal'

        observe(availability, observations, prior, cutoff - timedelta(seconds=1), close_price=70)
        report, detail = build_report(observations, sessions, cutoff, set(), entry_rule=BOLLINGER_RULE)
        assert report['candidate_counts'] == {BOLLINGER_RULE: 5, 'deterministic_control': 5}
        payload = {'report': {**report, 'exit_policies': BOLLINGER_EXITS},
                   'horizon': planned_horizon(entry_day, calendar),
                   'prior_session': session_record(prior), 'costs_bps': asdict(ScenarioCosts(0, 0, 0)), **detail}
        frozen = freeze_decision(log, entry, cutoff, payload)
        horizon = calendar_through(date(2026, 12, 17), calendar)[-5:]
        for i, session in enumerate(horizon):
            prices = [(100, 91), (80, 90), (95, 100), (100, 105), (105, 110)]
            open_, close = prices[i]
            observe(availability, observations, session, session.closes + timedelta(minutes=1),
                    close_price=close, open_price=open_)
        result, labels = score_frozen(frozen, observations, horizon[-1].closes + timedelta(hours=1))
        stats = result['strategies'][BOLLINGER_RULE]
        assert stats['exit_policies']['fixed5']['mean_proxy_net_return'] == pytest.approx(.10)
        assert stats['exit_policies']['close_stop8']['mean_proxy_net_return'] == pytest.approx(-.20)
        assert stats['paired_exit_comparison']['labeled_pairs'] == 5
        choices = labels['results'][BOLLINGER_RULE]
        assert [r['isin'] for r in choices['fixed5']] == [r['isin'] for r in choices['close_stop8']]

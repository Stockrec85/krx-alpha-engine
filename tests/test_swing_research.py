from dataclasses import replace
from datetime import date, datetime, time, timedelta

import pytest

from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.swing_research import DailyBar, Membership, ScenarioCosts, Session, feature_at, holding_label, risk_exit_label, wilder_rsi


@pytest.fixture
def sample():
    sessions, members, bars = [], {}, {}
    first = date(2026, 3, 4)
    for i in range(27):
        day = first + timedelta(days=i)
        opens = datetime.combine(day, time(9), SEOUL)
        closes = datetime.combine(day, time(15, 30), SEOUL)
        sessions.append(Session(day, opens, closes))
        published = closes + timedelta(minutes=10)
        members[day] = Membership(1000, published)
        bars[day] = DailyBar(100 + i, 102 + i, 99 + i, 101 + i, 100, published)
    return sessions, members, bars


def test_future_prices_change_label_but_not_features(sample):
    sessions, members, bars = sample
    index = 21
    state, baseline = feature_at(sessions, index, members, bars)
    assert state == 'ready'
    assert baseline['last_input_day'] == sessions[index - 1].day
    assert baseline['as_of'] == sessions[index].opens - timedelta(minutes=1)
    assert baseline['return_20'] == pytest.approx(121 / 101 - 1)
    assert baseline['donchian_20_breakout'] == pytest.approx(121 / 121 - 1)
    _, target = holding_label(sessions, index, members, bars, ScenarioCosts())
    assert target['entry_at'] == sessions[index].opens
    assert target['exit_at'] == sessions[index + 4].closes

    future = {session.day for session in sessions[index:]}
    replaced = {day: replace(bar, open=1000, close=1001) if day in future else bar
                for day, bar in bars.items()}
    assert feature_at(sessions, index, members, replaced) == (state, baseline)
    assert feature_at(sessions[:index + 1], index, members, bars) == (state, baseline)
    assert holding_label(sessions, index, members, replaced, ScenarioCosts())[1]['net_return'] != target['net_return']


def test_unknown_or_late_availability(sample):
    sessions, members, bars = sample
    day = sessions[20].day
    bars[day] = replace(bars[day], available_at=None)
    assert feature_at(sessions, 21, members, bars)[0] == 'availability_unverified_at_decision'
    assert feature_at(sessions, 21, members, bars, exploratory=True)[0] == 'ready'
    bars[day] = replace(bars[day], available_at=sessions[21].opens)
    assert feature_at(sessions, 21, members, bars, exploratory=True)[0] == 'input_arrived_after_decision'


def test_hold_rejects_nontrading_delisting_and_share_count_change(sample):
    sessions, members, bars = sample
    assert holding_label(sessions, 25, members, bars, ScenarioCosts())[0] == 'horizon_outside_dataset'
    day = sessions[25].day
    without_listing = {d: m for d, m in members.items() if d != day}
    assert holding_label(sessions, 21, without_listing, bars, ScenarioCosts())[0] == 'membership_ends_or_has_gap'
    bars[day] = replace(bars[day], volume=0)
    assert holding_label(sessions, 21, members, bars, ScenarioCosts())[0] == 'exit_no_trade'
    bars[day] = replace(bars[day], volume=100)
    members[day] = replace(members[day], shares=2000)
    assert holding_label(sessions, 21, members, bars, ScenarioCosts())[0] == 'share_count_missing_or_changed'


def test_costs_can_turn_a_positive_gross_return_into_a_loss():
    assert ScenarioCosts(0, 0, 0).net_return(10_000, 10_020) > 0
    assert ScenarioCosts().net_return(10_000, 10_020) < 0


def test_rsi_seed_and_smoothing_handles_flat_and_one_sided_price_history():
    assert wilder_rsi([100] * 21) == 50
    assert wilder_rsi(list(range(100, 121))) == 100
    assert wilder_rsi(list(range(120, 99, -1))) == 0


def test_close_stop_takes_next_open_gap_without_needing_later_bars(sample):
    sessions, members, bars = sample
    entry, next_day = sessions[21].day, sessions[22].day
    bars[entry] = replace(bars[entry], open=100, close=91, low=90)
    bars[next_day] = replace(bars[next_day], open=80, low=79)
    del bars[sessions[23].day]
    state, result = risk_exit_label(sessions, 21, members, bars, ScenarioCosts(0, 0, 0), 5, 800)
    assert state == 'price_proxy'
    assert result['exit_reason'] == 'close_stop_next_open'
    assert result['exit_at'] == sessions[22].opens
    assert result['net_return'] == pytest.approx(-0.20)
    bars[next_day] = replace(bars[next_day], volume=0)
    assert risk_exit_label(sessions, 21, members, bars, ScenarioCosts(), 5, 800)[0] == 'exit_no_trade'


def test_intraday_low_does_not_trigger_a_close_based_stop(sample):
    sessions, members, bars = sample
    day = sessions[21].day
    bars[day] = replace(bars[day], open=100, close=95, low=80)
    state, result = risk_exit_label(sessions, 21, members, bars, ScenarioCosts(), 3, 800)
    assert state == 'price_proxy'
    assert result['exit_reason'] == 'horizon_close'
    assert result['exit_at'] == sessions[23].closes

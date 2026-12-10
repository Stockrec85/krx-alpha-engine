from dataclasses import replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from krx_alpha.backtest.costs import Costs
from krx_alpha.backtest.engine import run_backtest
from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.strategy.base import Bar, Session
from krx_alpha.strategy.day import DayStrategy
from krx_alpha.strategy.swing import SwingStrategy


TICKER = '005930'


def calendar(count, *, close=time(15, 30)):
    day = date(2026, 1, 5)
    sessions = []
    while len(sessions) < count:
        if day.weekday() < 5:
            sessions.append(Session(day, datetime.combine(day, time(9), SEOUL), datetime.combine(day, close, SEOUL)))
        day += timedelta(days=1)
    return sessions


def daily(session, opening, closing, *, available=True):
    return Bar(TICKER, session.day, session.opens, session.closes, session.closes if available else None,
               opening, max(opening, closing), min(opening, closing), closing, 100)


def minute(session, offset, opening=100, closing=100, volume=100, *, available=True):
    opens = session.opens + timedelta(minutes=offset)
    ends = opens + timedelta(minutes=5)
    return Bar(TICKER, session.day, opens, ends, ends if available else None, opening,
               max(opening, closing), min(opening, closing), closing, volume)


def test_adverse_slippage_and_commission_on_each_fill():
    costs = Costs()
    assert costs.fill_price(10_000, buy=True) == Decimal('10005')
    assert costs.fill_price(10_000, buy=False) == Decimal('9995')
    assert costs.commission(Decimal('10005'), 10) == Decimal('15.0075')
    assert costs.commission(Decimal('9995'), 10) == Decimal('14.9925')


def test_daily_signal_only_sees_available_history_and_fills_next_session_open():
    sessions = calendar(4)
    observed = []

    def signal(context):
        observed.append(context)
        return context.session_index == 0

    strategy = SimpleNamespace(cadence='swing', history_limit=4, interval_minutes=1440, hold_sessions=2,
                               should_enter=signal)
    bars = [daily(sessions[0], 99, 100), daily(sessions[1], 110, 7_000, available=False),
            daily(sessions[2], 120, 125), daily(sessions[3], 130, 900)]
    result = run_backtest(bars, sessions, strategy, tickers=[TICKER], initial_cash=Decimal('111'))
    trade, = result['trades']
    assert observed[0].history == (bars[0],)
    assert observed[0].as_of == sessions[0].closes
    assert all(bar.close != 7_000 for context in observed for bar in context.history)
    assert trade.position.entry.at == sessions[1].opens
    assert trade.position.entry.opening_price == 110
    assert trade.exit.at == sessions[3].opens
    assert trade.exit.opening_price == 130
    assert trade.net_pnl == Decimal('19.844001500')
    assert result['metrics']['decision'] == 'not_run'


def test_late_daily_publication_cannot_fill_the_elapsed_next_open():
    sessions = calendar(4)
    bars = [replace(daily(sessions[0], 100, 100), available_at=sessions[1].opens),
            *[daily(session, 100, 100) for session in sessions[1:]]]
    strategy = SimpleNamespace(cadence='swing', history_limit=4, interval_minutes=1440, hold_sessions=2,
                               should_enter=lambda context: context.session_index == 0)
    result = run_backtest(bars, sessions, strategy, tickers=[TICKER])
    assert result['trades'] == []
    assert result['rejections']['signal_without_permitted_open'] == 1


@pytest.mark.parametrize('missing_exit', [False, True])
def test_reference_day_vwap_and_relative_volume(missing_exit):
    sessions = calendar(6, close=time(9, 40))
    current = sessions[-1]
    bars = [minute(session, 5) for session in sessions[:-1]]
    bars.extend([minute(current, 0), minute(current, 5, 100, 112, 200),
                 minute(current, 10, 210, 500), minute(current, 15, 113, 800, available=False)])
    if not missing_exit:
        bars.append(minute(current, 25, 115, 900, available=False))
    result = run_backtest(bars, sessions, DayStrategy(), tickers=[TICKER])
    if missing_exit:
        assert result['trades'] == []
        assert result['rejections']['scheduled_exit_without_tradable_open'] == 1
        assert result['metrics']['unresolved_positions'] == 1
        return
    trade, = result['trades']
    assert trade.position.signal_at == current.opens + timedelta(minutes=10)
    assert trade.position.entry.at == current.opens + timedelta(minutes=15)
    assert trade.position.entry.opening_price == 113
    assert trade.exit.at == current.opens + timedelta(minutes=25)
    assert trade.exit.opening_price == 115


def test_day_rejects_bars_off_the_five_minute_grid():
    session, = calendar(1)
    for bar in (minute(session, 3), replace(minute(session, 0), ends=session.opens + timedelta(minutes=3))):
        with pytest.raises(ValueError, match='interval grid'):
            run_backtest([bar], [session], DayStrategy(), tickers=[TICKER])


def test_reference_swing_trend_and_pullback():
    sessions = calendar(31)
    prices = [*range(100, 123), 114, 116, 120, 120, 120, 120, 120, 125]
    bars = [daily(session, close, close) for session, close in zip(sessions, prices, strict=True)]
    result = run_backtest(bars, sessions, SwingStrategy(), tickers=[TICKER])
    trade, = result['trades']
    assert trade.position.signal_at == sessions[24].closes
    assert trade.position.entry.at == sessions[25].opens
    assert trade.exit.at == sessions[30].opens
    assert trade.net_pnl > 0


def test_membership_rejects_entry_after_ticker_identity_changes():
    sessions = calendar(4)
    bars = [daily(session, 100, 100) for session in sessions]
    strategy = SimpleNamespace(cadence='swing', history_limit=4, interval_minutes=1440, hold_sessions=2,
                               should_enter=lambda context: context.session_index == 0)
    memberships = {session.day: {TICKER: 'original' if i == 0 else 'replacement'}
                   for i, session in enumerate(sessions)}
    result = run_backtest(bars, sessions, strategy, tickers=[TICKER], memberships=memberships)
    assert result['trades'] == []
    assert result['rejections']['entry_without_verified_membership'] == 1

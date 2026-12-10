"""Replay registered open, publication and valuation events in clock order."""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from krx_alpha.strategy.base import SignalContext, Strategy

from .costs import Costs
from .metrics import evaluate
from .portfolio import Portfolio


@dataclass(frozen=True)
class Order:
    ticker: str
    signal_at: datetime
    exit_at: datetime
    isin: str | None


def intraday_exit(session, step):
    continuous_end = session.closes - timedelta(minutes=10)
    return session.opens + ((continuous_end - session.opens) // step - 1) * step


def execution_times(strategy, sessions, i, at):
    session = sessions[i]
    if strategy.cadence == 'swing':
        exit_index = i + 1 + strategy.hold_sessions
        if exit_index < len(sessions) and at < sessions[i + 1].opens:
            return sessions[i + 1].opens, sessions[exit_index].opens
        return None
    step = timedelta(minutes=strategy.interval_minutes)
    next_open = session.opens + ((at - session.opens) // step + 1) * step
    closing_open = intraday_exit(session, step)
    if at >= session.opens and next_open < closing_open:
        return next_open, closing_open
    return None


def validate_sessions(sessions):
    previous = None
    for session in sessions:
        if (session.opens.utcoffset() is None or session.closes.utcoffset() is None
                or session.opens >= session.closes or previous and previous.closes >= session.opens
                or previous and previous.day >= session.day):
            raise ValueError('sessions must have distinct dates and ordered timezone-aware clocks')
        previous = session


def run_backtest(bars, sessions, strategy: Strategy, *, tickers, initial_cash=Decimal('10000000'),
                 costs=Costs(), memberships=None):
    """The strategy never receives an opening event, an unreleased bar or a future bar."""
    sessions = tuple(sessions)
    tickers = frozenset(tickers)
    if not tickers or not sessions:
        raise ValueError('nonempty instruments and session calendar are required')
    if strategy.cadence not in {'day', 'swing'} or strategy.interval_minutes <= 0:
        raise ValueError('unsupported strategy cadence or interval')
    if strategy.cadence == 'swing' and not 2 <= strategy.hold_sessions <= 20:
        raise ValueError('swing holdings must span 2–20 trading sessions')
    validate_sessions(sessions)
    date_index = {session.day: i for i, session in enumerate(sessions)}
    curve_clocks = {session.closes: session.day for session in sessions}
    step = timedelta(minutes=strategy.interval_minutes)
    events = set(curve_clocks)
    events.update(session.opens for session in sessions)
    if strategy.cadence == 'day':
        for session in sessions:
            final_open = intraday_exit(session, step)
            if final_open <= session.opens:
                raise ValueError('intraday session is too short for this bar interval')
            events.update(session.opens + i * step for i in range((final_open - session.opens) // step + 1))
    opens, deliveries, rejected = defaultdict(dict), defaultdict(list), Counter()
    for bar in bars:
        if bar.ticker not in tickers or bar.day not in date_index:
            raise ValueError('bar outside run universe or sessions')
        if (bar.opens.utcoffset() is None or bar.ends.utcoffset() is None or bar.ends <= bar.opens
                or bar.available_at is not None and bar.available_at.utcoffset() is None):
            raise ValueError('bars require timezone-aware opening, completion and availability clocks')
        session = sessions[date_index[bar.day]]
        if not session.opens <= bar.opens < bar.ends <= session.closes:
            raise ValueError('bar is outside its session')
        if not 0 < bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high or bar.volume < 0:
            raise ValueError('invalid OHLCV')
        if strategy.cadence == 'swing' and (bar.opens, bar.ends) != (session.opens, session.closes):
            raise ValueError('daily bar clocks differ from the calendar')
        if strategy.cadence == 'day':
            if (bar.opens - session.opens) % step or bar.ends - bar.opens != step:
                raise ValueError('intraday bar is outside the configured interval grid')
            if bar.ends > session.closes - timedelta(minutes=10):
                continue
        first = opens[bar.opens].get(bar.ticker)
        if first is not None and (first.revision is None or bar.revision is None):
            raise ValueError('duplicate ticker opening event')
        if bar.revision is not None and bar.available_at is None:
            rejected['bars_without_availability'] += 1
            continue
        # Observed replays keep the first verified opening price as the fill proxy.
        if first is None or (bar.available_at, bar.revision) < (first.available_at, first.revision):
            opens[bar.opens][bar.ticker] = bar
        events.add(bar.opens)
        if bar.available_at is None:
            rejected['bars_without_availability'] += 1
            continue
        received = max(bar.ends, bar.available_at)
        if received <= sessions[-1].closes:
            deliveries[received].append(bar)
            events.add(received)
        else:
            rejected['bars_available_after_run'] += 1

    portfolio = Portfolio(initial_cash, costs)
    allocation = initial_cash / len(tickers)
    pending, outstanding = defaultdict(list), set()
    unavailable = set()
    history = defaultdict(lambda: deque(maxlen=strategy.history_limit))
    history_isins = {}
    curve = []

    def identity(bar):
        if memberships is None:
            return True, None
        isin = memberships.get(bar.day, {}).get(bar.ticker)
        return isin is not None, isin

    for at in sorted(events):
        opening = opens.get(at, {})
        for ticker, pos in sorted(portfolio.positions.items()):
            if pos.exit_at != at:
                continue
            bar = opening.get(ticker)
            if bar is None or not bar.volume or identity(bar) != (True, pos.isin):
                rejected['scheduled_exit_without_tradable_open'] += 1
                unavailable.add(ticker)
                continue
            portfolio.sell(ticker, bar.open, at)
        for order in sorted(pending.pop(at, ()), key=lambda order: order.ticker):
            outstanding.remove(order.ticker)
            bar = opening.get(order.ticker)
            if bar is None or not bar.volume:
                rejected['entry_without_tradable_open'] += 1
                continue
            allowed, isin = identity(bar)
            if not allowed or isin != order.isin:
                rejected['entry_without_verified_membership'] += 1
                continue
            if not portfolio.buy(order.ticker, bar.open, at, allocation, signal_at=order.signal_at,
                                 exit_at=order.exit_at, isin=isin):
                rejected['entry_without_cash_or_slot'] += 1
        updates = {}
        for bar in sorted(deliveries.get(at, ()), key=lambda item: (item.ticker, item.opens, item.revision or 0)):
            updates[bar.ticker, bar.opens] = bar
        batch = list(updates.values())
        newest = {bar.ticker: bar.opens for bar in batch}
        for bar in batch:
            series = history[bar.ticker]
            if bar.ticker in unavailable:
                continue
            allowed, isin = identity(bar)
            if not allowed:
                rejected['bar_without_verified_membership'] += 1
                continue
            if bar.revision is None and series and series[-1].opens >= bar.opens:
                rejected['out_of_order_bar_ignored'] += 1
                continue
            if history_isins.get(bar.ticker) != isin:
                if bar.revision is not None and series and bar.opens < series[-1].opens:
                    rejected['late_prior_identity_bar'] += 1
                    continue
                series.clear()
            history_isins[bar.ticker] = isin
            if bar.revision is not None and series and series[-1].opens >= bar.opens:
                old = next((item for item in series if item.opens == bar.opens), None)
                if old is not None and old.revision >= bar.revision:
                    continue
                retained = [item for item in series if item.opens != bar.opens]
                retained.append(bar)
                retained.sort(key=lambda item: item.opens)
                series.clear()
                series.extend(retained)
                if series[-1].opens != bar.opens:
                    continue  # An older revision updates only subsequent feature history.
            else:
                series.append(bar)
            position = portfolio.positions.get(bar.ticker)
            if position is None or (position.isin == isin and bar.ends > position.entry.at):
                portfolio.marks[bar.ticker] = bar.close
            if bar.ticker in portfolio.positions or bar.ticker in outstanding:
                continue
            index = date_index[bar.day]
            # If several observations arrived together, evaluate only the latest one.
            if bar.opens < newest[bar.ticker]:
                continue
            if strategy.should_enter(SignalContext(at, tuple(series), sessions, index)):
                times = execution_times(strategy, sessions, index, at)
                if times is None:
                    rejected['signal_without_permitted_open'] += 1
                    continue
                entry_at, exit_at = times
                pending[entry_at].append(Order(bar.ticker, at, exit_at, isin))
                outstanding.add(bar.ticker)
        if at in curve_clocks:
            curve.append((curve_clocks[at], portfolio.equity()))
    return {
        'metrics': evaluate(initial_cash, [value for _, value in curve], [t.net_pnl for t in portfolio.trades],
                            unresolved_positions=len(portfolio.positions)),
        'trades': portfolio.trades, 'equity_curve': curve, 'rejections': dict(rejected),
    }

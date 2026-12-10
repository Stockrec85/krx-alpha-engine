"""Daily swing features and fixed-horizon research labels."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from statistics import fmean, pstdev


LOOKBACK = 21
HOLD_SESSIONS = 5
RSI_PERIOD = 14


@dataclass(frozen=True)
class Session:
    day: date
    opens: datetime
    closes: datetime


@dataclass(frozen=True)
class DailyBar:
    open: int
    high: int
    low: int
    close: int
    volume: int
    available_at: datetime | None = None


@dataclass(frozen=True)
class Membership:
    shares: int | None
    available_at: datetime | None = None


@dataclass(frozen=True)
class ScenarioCosts:
    commission_bps: int = 5
    slippage_bps: int = 5
    sell_tax_bps: int = 20

    def net_return(self, entry, exit_):
        commission, slippage, tax = (rate / 10_000 for rate in
                                      (self.commission_bps, self.slippage_bps, self.sell_tax_bps))
        cash_paid = entry * (1 + slippage) * (1 + commission)
        cash_received = exit_ * (1 - slippage) * (1 - commission - tax)
        return cash_received / cash_paid - 1


def wilder_rsi(closes):
    changes = [right - left for left, right in zip(closes, closes[1:])]
    gains = [max(change, 0) for change in changes]
    losses = [max(-change, 0) for change in changes]
    gain, loss = fmean(gains[:RSI_PERIOD]), fmean(losses[:RSI_PERIOD])
    for up, down in zip(gains[RSI_PERIOD:], losses[RSI_PERIOD:], strict=True):
        gain = (gain * (RSI_PERIOD - 1) + up) / RSI_PERIOD
        loss = (loss * (RSI_PERIOD - 1) + down) / RSI_PERIOD
    return 100 * gain / (gain + loss) if gain or loss else 50.0


def feature_at(sessions, index, members, bars, *, exploratory=False, as_of=None):
    """Use only completed sessions before the scheduled entry session."""
    cutoff = sessions[index].opens - timedelta(minutes=1)
    if as_of is not None:
        cutoff = min(cutoff, as_of)
    history = sessions[max(0, index - LOOKBACK):index]
    if len(history) != LOOKBACK or any(session.day not in members for session in history):
        return 'insufficient_membership_history', None
    prices = [bars.get(session.day) for session in history]
    if any(bar is None for bar in prices):
        return 'input_bar_missing', None
    for session, bar in zip(history, prices, strict=True):
        stamps = (bar.available_at, members[session.day].available_at)
        if session.closes > cutoff or any(stamp is not None and stamp > cutoff for stamp in stamps):
            return 'input_arrived_after_decision', None
        if not exploratory and None in stamps:
            return 'availability_unverified_at_decision', None
    if any(bar.volume <= 0 for bar in prices):
        return 'nontrading_input_day', None
    shares = {members[session.day].shares for session in history}
    if None in shares or len(shares) != 1:
        return 'share_count_missing_or_changed', None

    closes = [bar.close for bar in prices]
    prior_volume = fmean(bar.volume for bar in prices[:-1])
    daily_returns = [right / left - 1 for left, right in zip(closes, closes[1:])]
    last = prices[-1]
    sma = fmean(closes[-20:])
    price_std = pstdev(closes[-20:])
    return 'ready', {
        'as_of': cutoff,
        'last_input_day': history[-1].day,
        'return_5': closes[-1] / closes[-6] - 1,
        'return_20': closes[-1] / closes[0] - 1,
        'sma_20_distance': closes[-1] / sma - 1,
        'volatility_20': pstdev(daily_returns),
        'last_range': (last.high - last.low) / last.close,
        'volume_ratio_20': last.volume / prior_volume,
        'rsi_14': wilder_rsi(closes),
        'bollinger_z_20': (last.close - sma) / price_std if price_std else None,
        'donchian_20_breakout': last.close / max(bar.high for bar in prices[:-1]) - 1,
        'return_1': closes[-1] / closes[-2] - 1,
        'accumulation_distribution_5': sum(
            (2 * bar.close - bar.high - bar.low) / (bar.high - bar.low) * bar.volume
            for bar in prices[-5:] if bar.high != bar.low
        ),
    }


def holding_label(sessions, index, members, bars, costs, *, hold_sessions=HOLD_SESSIONS):
    """Measure an OHLC execution proxy, with no fill inferred on an absent or zero-volume day."""
    if index == 0 or sessions[index - 1].day not in members:
        return 'missing_signal_membership', None
    horizon = sessions[index:index + hold_sessions]
    if len(horizon) != hold_sessions:
        return 'horizon_outside_dataset', None
    if any(session.day not in members for session in horizon):
        return 'membership_ends_or_has_gap', None
    observed = [bars.get(session.day) for session in horizon]
    if any(bar is None for bar in observed):
        return 'holding_bar_missing', None
    if observed[0].volume <= 0:
        return 'entry_no_trade', None
    if observed[-1].volume <= 0:
        return 'exit_no_trade', None
    if any(bar.volume <= 0 for bar in observed[1:-1]):
        return 'holding_interrupted', None
    shares = {members[session.day].shares for session in horizon}
    shares.add(members[sessions[index - 1].day].shares)
    if None in shares or len(shares) != 1:
        return 'share_count_missing_or_changed', None
    entry, exit_ = observed[0].open, observed[-1].close
    net = costs.net_return(entry, exit_)
    return 'price_proxy', {
        'entry_at': horizon[0].opens,
        'exit_at': horizon[-1].closes,
        'entry_open': entry,
        'exit_close': exit_,
        'gross_return': exit_ / entry - 1,
        'net_return': net,
        'net_positive': net > 0,
    }


def risk_exit_label(sessions, index, members, bars, costs, hold_sessions, stop_bps=None):
    """Use a next-open exit after a close-based stop; otherwise use the horizon close."""
    if hold_sessions < 2 or (stop_bps is not None and not 0 < stop_bps < 10_000):
        raise ValueError('invalid holding duration or stop threshold')
    horizon = sessions[index:index + hold_sessions]
    entry_bar = bars.get(horizon[0].day) if horizon else None
    if stop_bps is not None and entry_bar is not None and len(horizon) == hold_sessions:
        for offset, session in enumerate(horizon[:-1]):
            observed = bars.get(session.day)
            if session.day not in members or observed is None or observed.volume <= 0:
                break
            if observed.close * 10_000 <= entry_bar.open * (10_000 - stop_bps):
                status, label = holding_label(sessions, index, members, bars, costs, hold_sessions=offset + 2)
                if label is None:
                    return status, None
                next_session = horizon[offset + 1]
                exit_price = bars[next_session.day].open
                raw_entry = label['entry_open']
                net = costs.net_return(raw_entry, exit_price)
                label.pop('exit_close')
                return status, {**label, 'exit_at': next_session.opens, 'exit_price': exit_price,
                                'gross_return': exit_price / raw_entry - 1, 'net_return': net,
                                'net_positive': net > 0, 'exit_reason': 'close_stop_next_open'}
    status, label = holding_label(sessions, index, members, bars, costs, hold_sessions=hold_sessions)
    if label is None:
        return status, None
    exit_price = label.pop('exit_close')
    return status, {**label, 'exit_price': exit_price, 'exit_reason': 'horizon_close'}

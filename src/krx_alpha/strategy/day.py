"""Intraday VWAP breakout and same-slot relative volume."""

from dataclasses import dataclass
from datetime import timedelta
from statistics import median

from krx_alpha.pilot import KIWOOM_MINUTE_INTERVAL

from .base import SignalContext


def vwap(bars):
    volume = sum(bar.volume for bar in bars)
    return sum((bar.high + bar.low + bar.close) * bar.volume for bar in bars) / (3 * volume) if volume else None


@dataclass(frozen=True)
class DayStrategy:
    interval_minutes: int = KIWOOM_MINUTE_INTERVAL
    relative_volume: float = 1.5
    volume_sessions: int = 5

    name = 'day_vwap_rvol_v1'
    cadence = 'day'
    hold_sessions = 0
    signal_clock = 'completed intraday bar, after recorded availability'
    inputs = ('raw intraday OHLCV', 'KRX session clock', 'prior same-slot volume')
    history_limit = 2048

    def should_enter(self, context: SignalContext) -> bool:
        if context.session_index < self.volume_sessions:
            return False
        current = context.history[-1]
        session = context.sessions[context.session_index]
        if current.day != session.day or current.volume <= 0:
            return False
        today = [bar for bar in context.history if bar.day == session.day]
        step = timedelta(minutes=self.interval_minutes)
        if len(today) < 2 or any(bar.opens != session.opens + i * step for i, bar in enumerate(today)):
            return False
        prev_vwap, last_vwap = vwap(today[:-1]), vwap(today)
        if prev_vwap is None or last_vwap is None or not today[-2].close <= prev_vwap < current.close:
            return False
        if current.close <= last_vwap:
            return False
        offset = current.opens - session.opens
        prior = context.sessions[context.session_index - self.volume_sessions:context.session_index]
        slots = {s.opens + offset for s in prior}
        sample = [bar.volume for bar in context.history if bar.opens in slots and bar.volume > 0]
        return len(sample) == self.volume_sessions and current.volume >= self.relative_volume * median(sample)

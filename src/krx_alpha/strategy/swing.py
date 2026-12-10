"""Rising moving average and a modest pullback with a rebound."""

from dataclasses import dataclass
from statistics import fmean

from .base import SignalContext


@dataclass(frozen=True)
class SwingStrategy:
    hold_sessions: int = 5

    name = 'swing_trend_pullback_v1'
    cadence = 'swing'
    interval_minutes = 1440
    signal_clock = 'completed daily bar, after recorded availability'
    inputs = ('raw daily OHLCV', 'KRX trading sessions')
    history_limit = 25

    def __post_init__(self):
        if not 2 <= self.hold_sessions <= 20:
            raise ValueError('swing holding duration must be 2–20 sessions')

    def should_enter(self, context: SignalContext) -> bool:
        bars = context.history[-25:]
        if context.session_index < 24 or len(bars) != 25:
            return False
        days = [session.day for session in context.sessions[context.session_index - 24:context.session_index + 1]]
        if [bar.day for bar in bars] != days or any(bar.volume <= 0 for bar in bars):
            return False
        closes = [bar.close for bar in bars]
        trend = fmean(closes[-20:])
        pullback = 1 - closes[-1] / max(bar.high for bar in bars[-6:-1])
        return (fmean(closes[:20]) < trend <= closes[-1] <= trend * 1.03
                and .02 <= pullback <= .08 and closes[-1] > closes[-2])

"""Bounded, daily mean-reversion rules with independent signal confirmation."""

from dataclasses import dataclass
from datetime import date

from .swing_baseline import Candidate


RECENT_SESSIONS = 5
MIN_LABELED_PER_BLOCK = 15
FILTERS = ('none', 'accumulation', 'trend', 'accumulation_and_trend')


@dataclass(frozen=True)
class Reading:
    day: date
    isin: str
    rsi: float
    band: float | None
    daily_return: float
    trend_return: float
    accumulation: float


def candidate_sets(readings, calendar, entry_days):
    """Turn each eligible day's readings into candidate scores without looking at outcomes."""
    indexed = {(row.day, row.isin): row for row in readings}
    positions = {day: i for i, day in enumerate(calendar)}
    allowed = set(entry_days)
    sets = {f'{kind}+{filter_}': [] for kind in ('band_recovery', 'rsi_band_recovery') for filter_ in FILTERS}
    for row in readings:
        if row.day not in allowed:
            continue
        i = positions[row.day]
        previous_dates = calendar[max(0, i - RECENT_SESSIONS):i]
        prior = [indexed[day, row.isin] for day in previous_dates if (day, row.isin) in indexed]
        recovered = row.band is not None and row.band > -2 and row.daily_return > 0
        touches = [item for item in prior if item.band is not None and item.band <= -2]
        eligible = {
            'band_recovery': touches if recovered else [],
            'rsi_band_recovery': [item for item in touches if item.rsi <= 30] if recovered and row.rsi > 30 else [],
        }
        confirmations = {
            'none': True, 'accumulation': row.accumulation > 0, 'trend': row.trend_return > 0,
            'accumulation_and_trend': row.accumulation > 0 and row.trend_return > 0,
        }
        for kind, observed in eligible.items():
            for filter_, condition in confirmations.items():
                score = min(item.band for item in observed) if condition and observed else None
                sets[f'{kind}+{filter_}'].append(Candidate(row.day, row.isin, score))
    return sets


def robust_rank(blocks):
    """Favor rules with higher cost-stressed means in both development blocks."""
    if any(block['labeled'] < MIN_LABELED_PER_BLOCK for block in blocks):
        return None
    return (min(block['mean_net_return'] for block in blocks), min(block['positive_fraction'] for block in blocks))

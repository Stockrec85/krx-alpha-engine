"""Chronological exploratory comparison of swing rankings."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from random import Random
from statistics import fmean

from .swing_research import HOLD_SESSIONS, ScenarioCosts


TOP_K = 5
BOOTSTRAP_DRAWS = 2000


@dataclass(frozen=True)
class Candidate:
    day: date
    isin: str
    score: float | None


def periods(days):
    """Keep the final 20% unread and remove labels that would cross either boundary."""
    if days != sorted(set(days)):
        raise ValueError('sessions must be unique and chronological')
    validation, holdout = len(days) * 3 // 5, len(days) * 4 // 5
    if validation < HOLD_SESSIONS or holdout - validation < HOLD_SESSIONS:
        raise ValueError('not enough sessions for a chronological comparison')
    return {
        'development': days[:validation - HOLD_SESSIONS + 1],
        'validation': days[validation:holdout - HOLD_SESSIONS + 1],
    }, days[holdout:]


def selection(rows):
    """Choose candidates solely from information present before entry."""
    by_day = defaultdict(list)
    for row in rows:
        by_day[row.day].append(row)
    return {
        'momentum_20': [row for day in sorted(by_day) for row in
                        sorted(by_day[day], key=lambda item: (-item.score, item.isin))[:TOP_K]],
        'deterministic_control': [row for day in sorted(by_day) for row in
                                  sorted(by_day[day], key=control_order)[:TOP_K]],
    }


def control_order(candidate):
    return sha256(f'{candidate.day}|{candidate.isin}'.encode()).digest(), candidate.isin


def threshold_selection(rows, threshold):
    """Match the control count on each signal day, including when fewer than five qualify."""
    by_day = defaultdict(list)
    for row in rows:
        by_day[row.day].append(row)
    selected, control = [], []
    for day in sorted(by_day):
        eligible = [row for row in by_day[day] if row.score is not None and row.score <= threshold]
        matched = sorted(eligible, key=lambda row: (row.score, row.isin))[:TOP_K]
        selected.extend(matched)
        control.extend(sorted(by_day[day], key=control_order)[:len(matched)])
    return selected, control


def scores(signals, outcomes, costs):
    realized = [costs.net_return(*outcomes[row.day, row.isin]) for row in signals
                if (row.day, row.isin) in outcomes]
    positive = sum(x > 0 for x in realized)
    gains = sum(x for x in realized if x > 0)
    losses = -sum(x for x in realized if x < 0)
    return {
        'signals': len(signals), 'labeled': len(realized), 'unlabeled': len(signals) - len(realized),
        'mean_net_return': fmean(realized) if realized else None,
        'positive_fraction': positive / len(realized) if realized else None,
        'profit_factor': gains / losses if losses else None,
    }


def paired_difference(first, second, days, outcomes, costs):
    """Compare daily averages with five-session blocks to reflect overlapping holdings."""
    def daily_means(signals):
        daily = defaultdict(list)
        for row in signals:
            if (row.day, row.isin) in outcomes:
                daily[row.day].append(costs.net_return(*outcomes[row.day, row.isin]))
        return {day: fmean(values) for day, values in daily.items()}

    left, right = daily_means(first), daily_means(second)
    differences = [left[day] - right[day] if day in left and day in right else None for day in days]
    observed = [x for x in differences if x is not None]
    interval = None
    if len(observed) >= HOLD_SESSIONS * 2:
        size = len(differences)
        rng = Random(20261210)
        draws = []
        for _ in range(BOOTSTRAP_DRAWS):
            starts = [rng.randrange(size) for _ in range((size + HOLD_SESSIONS - 1) // HOLD_SESSIONS)]
            sample = [differences[(start + offset) % size] for start in starts
                      for offset in range(HOLD_SESSIONS)][:size]
            values = [x for x in sample if x is not None]
            if values:
                draws.append(fmean(values))
        draws.sort()
        interval = [draws[int((len(draws) - 1) * fraction)] for fraction in (0.025, 0.975)]
    return {'paired_days': len(observed), 'mean_net_difference': fmean(observed) if observed else None,
            'block_bootstrap_95_interval': interval}


def compare(rows, outcomes, days, costs: ScenarioCosts):
    selections = selection(rows)
    return {
        'strategies': {name: scores(signals, outcomes, costs) for name, signals in selections.items()},
        'momentum_minus_control': paired_difference(*selections.values(), days, outcomes, costs),
    }


def compare_threshold(rows, threshold, outcomes, days, costs):
    strategy, control = threshold_selection(rows, threshold)
    return {'strategy': scores(strategy, outcomes, costs), 'control': scores(control, outcomes, costs),
            'strategy_minus_control': paired_difference(strategy, control, days, outcomes, costs)}


def compare_nonoverlapping_cycles(rows, outcomes, days, costs):
    """Check every possible phase of a five-session schedule, with matched complete cycles."""
    by_strategy = {}
    for name, signals in selection(rows).items():
        by_day = defaultdict(list)
        for signal in signals:
            by_day[signal.day].append((signal.day, signal.isin))
        by_strategy[name] = by_day
    left = by_strategy['momentum_20']
    right = by_strategy['deterministic_control']
    phases = []
    for phase in range(HOLD_SESSIONS):
        momentum, control = [], []
        skipped = 0
        for day in days[phase::HOLD_SESSIONS]:
            if not left[day]:
                continue
            if any(key not in outcomes for key in left[day] + right[day]):
                skipped += 1
                continue
            momentum.append(fmean(costs.net_return(*outcomes[key]) for key in left[day]))
            control.append(fmean(costs.net_return(*outcomes[key]) for key in right[day]))
        phases.append({
            'session_offset': phase, 'matched_cycles': len(momentum), 'skipped_incomplete_cycles': skipped,
            'momentum_mean_net': fmean(momentum) if momentum else None,
            'control_mean_net': fmean(control) if control else None,
            'mean_net_difference': fmean(a - b for a, b in zip(momentum, control, strict=True)) if momentum else None,
        })
    return phases

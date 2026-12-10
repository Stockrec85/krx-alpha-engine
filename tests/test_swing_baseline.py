from datetime import date, timedelta

import pytest

from krx_alpha.swing_baseline import Candidate, compare, compare_nonoverlapping_cycles, periods, selection, threshold_selection
from krx_alpha.swing_research import HOLD_SESSIONS, ScenarioCosts


def test_split_removes_crossing_labels_and_seals_final_sessions():
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(100)]
    windows, holdout = periods(days)
    assert holdout == days[80:]
    assert windows['development'] == days[:56]
    assert windows['validation'] == days[60:76]
    for window, cutoff in zip(windows.values(), (days[60], days[80]), strict=True):
        assert days[days.index(window[-1]) + HOLD_SESSIONS - 1] < cutoff


def test_selection_precedes_outcomes_and_records_unlabeled_signals():
    day = date(2026, 1, 2)
    candidates = [Candidate(day, str(i), float(i)) for i in range(8)]
    assert [row.isin for row in selection(candidates)['momentum_20']] == ['7', '6', '5', '4', '3']
    assert selection(candidates) == selection(list(reversed(candidates)))
    outcomes = {(day, '7'): (100, 120), (day, '0'): (100, 150)}
    report = compare(candidates, outcomes, [day], ScenarioCosts(0, 0, 0))
    momentum = report['strategies']['momentum_20']
    assert (momentum['signals'], momentum['labeled'], momentum['unlabeled']) == (5, 1, 4)
    assert momentum['mean_net_return'] == pytest.approx(0.2)
    assert report['momentum_minus_control']['block_bootstrap_95_interval'] is None


def test_paired_block_interval_is_reproducible():
    days = [date(2026, 1, 2) + timedelta(days=i) for i in range(12)]
    candidates = [Candidate(day, str(i), float(i)) for day in days for i in range(7)]
    outcomes = {(c.day, c.isin): (100, 110) for c in candidates}
    result = compare(candidates, outcomes, days, ScenarioCosts(0, 0, 0))
    assert result['momentum_minus_control'] == {
        'paired_days': 12, 'mean_net_difference': 0.0, 'block_bootstrap_95_interval': [0.0, 0.0],
    }


def test_nonoverlapping_cycles_skip_the_same_incomplete_cycle_for_both_arms():
    days = [date(2026, 1, 2) + timedelta(days=i) for i in range(11)]
    candidates = [Candidate(day, str(i), float(i)) for day in days for i in range(7)]
    outcomes = {(row.day, row.isin): (100, 110) for row in candidates if row.day != days[5]}
    phases = compare_nonoverlapping_cycles(candidates, outcomes, days, ScenarioCosts(0, 0, 0))
    assert len(phases) == HOLD_SESSIONS
    assert [phase['matched_cycles'] for phase in phases] == [2, 2, 2, 2, 2]
    assert [phase['skipped_incomplete_cycles'] for phase in phases] == [1, 0, 0, 0, 0]
    assert all(phase['momentum_mean_net'] == pytest.approx(0.1) for phase in phases)
    assert all(phase['mean_net_difference'] == 0 for phase in phases)


def test_threshold_control_matches_signal_count_without_using_signal_filter():
    day = date(2026, 1, 2)
    next_day = day + timedelta(days=1)
    rows = [Candidate(day, 'A', 29), Candidate(day, 'B', 25), Candidate(day, 'C', 60),
            Candidate(day, 'D', None), Candidate(next_day, 'A', 31)]
    strategy, control = threshold_selection(rows, 30)
    assert [row.isin for row in strategy] == ['B', 'A']
    assert len(control) == 2
    assert all(row.day == day for row in control)

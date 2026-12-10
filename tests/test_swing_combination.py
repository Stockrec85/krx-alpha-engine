from datetime import date, timedelta

from krx_alpha.swing_combination import Reading, candidate_sets, robust_rank


def test_combination_needs_a_prior_oversold_day_and_independent_confirmations():
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(8)]
    readings = [Reading(days[0], 'A', 23, -2.3, -0.03, 0.1, 10),
                Reading(days[2], 'A', 28, -2.2, -0.03, 0.1, 10),
                Reading(days[3], 'A', 36, -1.7, 0.01, 0.1, -10),
                Reading(days[7], 'A', 40, -1.0, 0.01, 0.1, 10),
                Reading(days[1], 'B', 35, -2.5, 0.02, -0.2, 12),
                Reading(days[3], 'B', 40, -1.0, 0.02, -0.2, 13)]
    variants = candidate_sets(readings, days, [days[3]])
    assert variants['rsi_band_recovery+trend'][0].score == -2.3
    assert variants['rsi_band_recovery+accumulation'][0].score is None
    assert variants['rsi_band_recovery+none'][1].score is None
    assert variants['band_recovery+accumulation'][1].score == -2.5
    assert candidate_sets(readings[:-3] + readings[-2:], days, [days[3]]) == variants


def test_rank_uses_weaker_block_and_excludes_thin_samples():
    a = {'labeled': 19, 'mean_net_return': 0.06, 'positive_fraction': 0.5}
    b = {'labeled': 15, 'mean_net_return': -0.01, 'positive_fraction': 0.6}
    assert robust_rank([a, b]) == (-0.01, 0.5)
    assert robust_rank([a, {**b, 'labeled': 14}]) is None

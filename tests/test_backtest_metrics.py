import pytest

from krx_alpha.backtest.metrics import evaluate


def test_mdd_profit_factor_and_win_rate_use_net_pnl():
    result = evaluate(100, [100, 125, 100, 110], [20, 10, -10, 0])
    assert result['mdd'] == pytest.approx(.20)
    assert result['return'] == pytest.approx(.10)
    assert result['profit_factor'] == 3
    assert result['win_rate'] == .50
    assert result['trades'] == 4


def test_fewer_than_30_is_not_run_even_if_all_trades_win():
    result = evaluate(100, [110], [1] * 29)
    assert result['decision'] == 'not_run'
    assert result['score'] is None
    assert result['profit_factor'] is None
    assert result['profit_factor_status'] == 'no_losses'


def test_score_below_60_terminates_even_if_profit_factor_is_above_threshold():
    result = evaluate(100, [100, 50], [20] * 4 + [-1] * 36)
    assert result['profit_factor'] > 1.3
    assert result['score'] == 48
    assert result['decision'] == 'terminated'
    assert result['reason'] == 'score_below_60'


def test_profit_factor_below_1_3_terminates_even_with_enough_score():
    result = evaluate(100, [100], [1] * 15 + [-1] * 15)
    assert result['score'] >= 60
    assert result['decision'] == 'terminated'
    assert result['reason'] == 'profit_factor_below_1_3'


def test_thirty_and_profit_factor_exactly_1_3_are_eligible():
    pnls = [13] * 15 + [-10] * 15
    assert evaluate(100, [110], pnls)['decision'] == 'passed'
    assert evaluate(100, [110], pnls, unresolved_positions=1)['decision'] == 'blocked'

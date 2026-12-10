"""Deterministic research metrics and the sample/score decision gates."""

MIN_TRADES = 30
MIN_SCORE = 60
MIN_PROFIT_FACTOR = 1.3


def evaluate(initial_equity, curve, pnls, *, unresolved_positions=0):
    peak, max_drawdown = float(initial_equity), 0.0
    for equity in curve:
        equity = float(equity)
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, (peak - equity) / peak)
    gains = sum(x for x in pnls if x > 0)
    losses = -sum(x for x in pnls if x < 0)
    trades = len(pnls)
    win_rate = sum(x > 0 for x in pnls) / trades if trades else None
    pf = float(gains / losses) if losses else None
    pf_status = 'defined' if losses else 'no_losses' if gains else 'no_nonzero_trades'
    result = {'trades': trades, 'return': float((curve[-1] if curve else initial_equity) / initial_equity - 1),
              'mdd': max_drawdown, 'profit_factor': pf, 'profit_factor_status': pf_status,
              'win_rate': win_rate, 'score': None, 'unresolved_positions': unresolved_positions}
    if trades < MIN_TRADES:
        return {**result, 'decision': 'not_run', 'reason': 'fewer_than_30_closed_trades'}
    if unresolved_positions:
        return {**result, 'decision': 'blocked', 'reason': 'unresolved_exits'}
    pf_component = 1.0 if pf_status == 'no_losses' else min((pf or 0) / MIN_PROFIT_FACTOR, 1)
    score = round(40 * pf_component + 30 * max(0, 1 - max_drawdown / .30)
                  + 20 * min(win_rate / .50, 1) + 10 * min(trades / 100, 1), 2)
    result['score'] = score
    if score < MIN_SCORE:
        return {**result, 'decision': 'terminated', 'reason': 'score_below_60'}
    if pf_status != 'no_losses' and (pf is None or pf < MIN_PROFIT_FACTOR):
        return {**result, 'decision': 'terminated', 'reason': 'profit_factor_below_1_3'}
    return {**result, 'decision': 'passed', 'reason': 'research_thresholds_met'}

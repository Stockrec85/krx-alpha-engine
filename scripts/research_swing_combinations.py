"""Choose one reversal combination in development and check it in the later validation window."""

import argparse
from dataclasses import asdict, replace
from datetime import date
import json
import os
from pathlib import Path

import duckdb

from revalidate_swing_reversal import describe_robustness, freeze_protocol
from krx_alpha.pilot_calendar import pilot_calendar
from krx_alpha.swing_baseline import TOP_K, compare_threshold, periods, scores, threshold_selection
from krx_alpha.swing_combination import FILTERS, MIN_LABELED_PER_BLOCK, RECENT_SESSIONS, Reading, candidate_sets, robust_rank
from krx_alpha.swing_research import HOLD_SESSIONS, LOOKBACK, ScenarioCosts


ROOT = Path(__file__).resolve().parents[1]


def read_window(db, calendar, entry_days):
    first = calendar.index(entry_days[0])
    read_days = calendar[max(0, first - RECENT_SESSIONS):calendar.index(entry_days[-1]) + 1]
    rows = [Reading(*row) for row in db.execute("""
        SELECT entry_day, isin, rsi_14, bollinger_z_20, return_1, return_20, accumulation_distribution_5
        FROM features WHERE entry_day IN (SELECT unnest(?::DATE[]))
    """, [read_days]).fetchall()]
    last_exit = calendar[calendar.index(entry_days[-1]) + HOLD_SESSIONS - 1]
    outcomes = {(day, isin): (entry, exit_) for day, isin, entry, exit_ in db.execute("""
        SELECT entry_day, isin, entry_open, exit_close FROM labels
        WHERE entry_day IN (SELECT unnest(?::DATE[])) AND status = 'price_proxy'
            AND CAST(timezone('Asia/Seoul', exit_at) AS DATE) <= ?
    """, [entry_days, last_exit]).fetchall()}
    return candidate_sets(rows, calendar, entry_days), outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    args = parser.parse_args()
    folder = args.private_dir.resolve()
    database = folder / 'swing-exploratory.duckdb'
    if folder.is_relative_to(ROOT) or not database.is_file() or database.is_symlink():
        parser.error('a private exploratory swing database is required')
    os.umask(0o077)
    try:
        calendar = [day for day, status, *_ in pilot_calendar() if status.startswith('open_')]
        windows, previously_read = periods(calendar)
        development = windows['development'][LOOKBACK:]
        midpoint = len(development) // 2
        blocks = [development[:midpoint - HOLD_SESSIONS + 1], development[midpoint:]]
        validation = windows['validation']
        with duckdb.connect(str(database), read_only=True) as db:
            manifest = json.loads(db.execute('SELECT metadata FROM research_manifest').fetchone()[0])
            if (manifest['mode'] != 'exploratory' or manifest['hold_sessions'] != HOLD_SESSIONS
                    or (manifest['data_from'], manifest['data_to']) != (str(calendar[0]), str(calendar[-1]))):
                raise ValueError('research snapshot is incompatible with the combination study')
            base = ScenarioCosts(**manifest['assumed_costs_bps'])
            stress = replace(base, commission_bps=base.commission_bps * 2, slippage_bps=base.slippage_bps * 2)
            protocol = {
                'study': 'swing-recovery-confirmation-v1', 'swept_rules': 8, 'recent_sessions': RECENT_SESSIONS,
                'entry_types': ['band_recovery', 'rsi_band_recovery'], 'confirmation_filters': list(FILTERS),
                'max_per_day': TOP_K, 'hold_sessions': HOLD_SESSIONS, 'minimum_labeled_per_block': MIN_LABELED_PER_BLOCK,
                'criterion': 'maximize weaker development block stress mean, then weaker block win rate',
                'costs_bps': asdict(base), 'stress_costs_bps': asdict(stress),
                'development_blocks': [[str(days[0]), str(days[-1])] for days in blocks],
                'validation': [str(validation[0]), str(validation[-1])],
                'excluded_previous_holdout': [str(previously_read[0]), str(previously_read[-1])],
                'plan_id': manifest['plan_id'], 'price_revision_hash': manifest['price_revision_hash'],
                'official_inputs_hash': manifest['official_inputs_hash'],
            }
            sha = freeze_protocol(folder / 'swing-combination-protocol.json', protocol)
            rankings = {}
            for days in blocks:
                variants, outcomes = read_window(db, calendar, days)
                for name, candidates in variants.items():
                    picks, control = threshold_selection(candidates, 0)
                    rankings.setdefault(name, []).append({
                        'strategy': scores(picks, outcomes, stress), 'control': scores(control, outcomes, stress)})
            rankable = {name: rank for name, folds in rankings.items()
                        if (rank := robust_rank([row['strategy'] for row in folds])) is not None}
            report = {'protocol': protocol, 'protocol_sha256': sha, 'development_stress': rankings}
            if rankable:
                picked = max(rankable, key=lambda name: (*rankable[name], name))
                freeze_protocol(folder / 'swing-combination-selected.json', {'protocol_sha256': sha, 'rule': picked})
                variants, outcomes = read_window(db, calendar, validation)
                chosen = variants[picked]
                report.update(selected=picked, selection_rank=rankable[picked], validation={
                    'base': compare_threshold(chosen, 0, outcomes, validation, base),
                    'stress': compare_threshold(chosen, 0, outcomes, validation, stress),
                    'robustness': describe_robustness(chosen, 0, outcomes, base),
                })
            else:
                report.update(selected=None, reason='insufficient_labeled_trades_in_development_blocks')
        print(json.dumps(report, indent=2))
    except (OSError, ValueError, KeyError, TypeError, duckdb.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()

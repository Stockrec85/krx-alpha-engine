"""Compare a fixed swing momentum rule and a size-matched control without reading holdout returns."""

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path

import duckdb

from krx_alpha.pilot_calendar import pilot_calendar
from krx_alpha.swing_baseline import Candidate, TOP_K, compare, compare_nonoverlapping_cycles, compare_threshold, periods
from krx_alpha.swing_research import HOLD_SESSIONS, ScenarioCosts


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', required=True, type=Path)
    parser.add_argument('--moduquant-reversal', action='store_true',
                        help='Also evaluate the fixed RSI and Bollinger mean-reversion entries')
    parser.add_argument('--donchian-entry', action='store_true',
                        help='Also evaluate a 20-session breakout entry with the fixed holding label')
    args = parser.parse_args()
    folder = args.private_dir.resolve()
    database = folder / 'swing-exploratory.duckdb'
    if folder.is_relative_to(ROOT) or not database.is_file() or database.is_symlink():
        parser.error('a private exploratory swing database is required')
    with duckdb.connect(str(database), read_only=True) as db:
        manifest = json.loads(db.execute('SELECT metadata FROM research_manifest').fetchone()[0])
        days = [day for day, status, *_ in pilot_calendar() if status.startswith('open_')]
        if (manifest['mode'] != 'exploratory' or manifest['hold_sessions'] != HOLD_SESSIONS
                or (manifest['data_from'], manifest['data_to']) != (str(days[0]), str(days[-1]))):
            parser.error('research snapshot is incompatible with this comparison')
        windows, sealed = periods(days)
        base = ScenarioCosts(**manifest['assumed_costs_bps'])
        stress = replace(base, commission_bps=base.commission_bps * 2, slippage_bps=base.slippage_bps * 2)
        report = {
            'experiment': 'swing-momentum20-fixed5-v1', 'evaluation_type': 'exploratory',
            'plan_id': manifest['plan_id'], 'price_revision_hash': manifest['price_revision_hash'],
            'official_inputs_hash': manifest['official_inputs_hash'],
            'top_k': TOP_K, 'hold_sessions': HOLD_SESSIONS,
            'base_costs_bps': asdict(base), 'stress_costs_bps': asdict(stress),
            'sealed_holdout': {'from': str(sealed[0]), 'to': str(sealed[-1]), 'sessions': len(sealed)},
            'partitions': {},
        }
        for name, eligible_days in windows.items():
            rows = [Candidate(*row) for row in db.execute("""
                SELECT entry_day, isin, return_20 FROM features
                WHERE entry_day IN (SELECT unnest(?::DATE[]))
            """, [eligible_days]).fetchall()]
            cutoff = days[days.index(eligible_days[-1]) + HOLD_SESSIONS]
            outcomes = {(day, isin): (entry, exit_) for day, isin, entry, exit_ in db.execute("""
                SELECT entry_day, isin, entry_open, exit_close FROM labels
                WHERE entry_day IN (SELECT unnest(?::DATE[])) AND status = 'price_proxy'
                  AND CAST(timezone('Asia/Seoul', exit_at) AS DATE) < ?
            """, [eligible_days, cutoff]).fetchall()}
            report['partitions'][name] = {
                'first_eligible_day': str(eligible_days[0]), 'last_eligible_day': str(eligible_days[-1]),
                'label_exit_before': str(cutoff), 'eligible_sessions': len(eligible_days),
                'sessions_with_candidates': len({row.day for row in rows}),
                'base': compare(rows, outcomes, eligible_days, base),
                'stress': compare(rows, outcomes, eligible_days, stress),
                'nonoverlapping_cycles': compare_nonoverlapping_cycles(rows, outcomes, eligible_days, base),
            }
            if args.moduquant_reversal:
                readings = db.execute("""
                    SELECT entry_day, isin, rsi_14, bollinger_z_20 FROM features
                    WHERE entry_day IN (SELECT unnest(?::DATE[]))
                """, [eligible_days]).fetchall()
                report['partitions'][name]['moduquant_inspired'] = {
                    label: {
                        'threshold': level,
                        'base': compare_threshold(signals, level, outcomes, eligible_days, base),
                        'stress': compare_threshold(signals, level, outcomes, eligible_days, stress),
                    } for label, signals, level in (
                        ('rsi14_30', [Candidate(day, isin, rsi) for day, isin, rsi, _ in readings], 30),
                        ('bollinger20_lower2', [Candidate(day, isin, z) for day, isin, _, z in readings], -2),
                    )
                }
            if args.donchian_entry:
                breakout = [Candidate(day, isin, -distance) for day, isin, distance in db.execute("""
                    SELECT entry_day, isin, donchian_20_breakout FROM features
                    WHERE entry_day IN (SELECT unnest(?::DATE[]))
                """, [eligible_days]).fetchall()]
                report['partitions'][name]['donchian20_fixed5'] = {
                    'base': compare_threshold(breakout, 0, outcomes, eligible_days, base),
                    'stress': compare_threshold(breakout, 0, outcomes, eligible_days, stress),
                }
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

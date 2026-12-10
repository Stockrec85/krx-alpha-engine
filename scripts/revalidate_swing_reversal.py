"""Evaluate the two frozen reversal entries on the previously unread date window."""

import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from statistics import fmean, median

import duckdb

from krx_alpha.pilot_calendar import pilot_calendar
from krx_alpha.pilot_storage import canonical_json, digest
from krx_alpha.swing_baseline import TOP_K, Candidate, compare_threshold, periods, threshold_selection
from krx_alpha.swing_research import HOLD_SESSIONS, ScenarioCosts


ROOT = Path(__file__).resolve().parents[1]
RULES = {'rsi14_30': {'field': 'rsi_14', 'threshold': 30},
         'bollinger20_lower2': {'field': 'bollinger_z_20', 'threshold': -2}}


def protocol_for(manifest, sealed):
    costs = ScenarioCosts(**manifest['assumed_costs_bps'])
    stress = replace(costs, commission_bps=costs.commission_bps * 2, slippage_bps=costs.slippage_bps * 2)
    return {
        'study': 'swing-reversal-holdout-v1', 'evaluation_type': 'historical_holdout_with_assumptions',
        'rules': RULES, 'signal_order': 'lowest eligible value first, ties by ISIN',
        'top_k': TOP_K, 'hold_sessions': HOLD_SESSIONS,
        'control': 'same-day, same-count selection by date and ISIN hash before labels',
        'positive_return_rule': 'net_return > 0',
        'effect_interval': 'paired day means, five-session block bootstrap, descriptive 95% interval',
        'costs_bps': asdict(costs), 'stress_costs_bps': asdict(stress),
        'first_day': str(sealed[0]), 'last_day': str(sealed[-1]), 'sessions': len(sealed),
        'last_eligible_entry': str(sealed[-HOLD_SESSIONS]),
        'plan_id': manifest['plan_id'], 'price_revision_hash': manifest['price_revision_hash'],
        'official_inputs_hash': manifest['official_inputs_hash'],
    }


def freeze_protocol(path, protocol):
    sha = digest(canonical_json(protocol))
    if path.is_symlink():
        raise ValueError('holdout protocol must be a private local file')
    try:
        with path.open('x', encoding='utf-8') as file:
            json.dump({'protocol': protocol, 'sha256': sha,
                       'frozen_at': datetime.now(timezone.utc).isoformat()}, file, indent=2)
    except FileExistsError:
        stored = json.loads(path.read_bytes())
        if stored['sha256'] != sha or stored['protocol'] != protocol:
            raise ValueError('the original holdout protocol differs from this request') from None
    return sha


def describe_robustness(candidates, threshold, outcomes, costs):
    strategy, _ = threshold_selection(candidates, threshold)
    values = sorted(costs.net_return(*outcomes[row.day, row.isin]) for row in strategy
                    if (row.day, row.isin) in outcomes)
    return {
        'wins': sum(value > 0 for value in values), 'nonwins': sum(value <= 0 for value in values),
        'median_net': median(values) if values else None, 'worst_net': values[0] if values else None,
        'net_mean_without_best_five': fmean(values[:-5]) if len(values) > 5 else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', required=True, type=Path)
    args = parser.parse_args()
    folder = args.private_dir.resolve()
    database = folder / 'swing-exploratory.duckdb'
    if folder.is_relative_to(ROOT) or not database.is_file() or database.is_symlink():
        parser.error('a private exploratory swing database is required')
    os.umask(0o077)
    try:
        with duckdb.connect(str(database), read_only=True) as db:
            manifest = json.loads(db.execute('SELECT metadata FROM research_manifest').fetchone()[0])
            days = [day for day, status, *_ in pilot_calendar() if status.startswith('open_')]
            if (manifest['mode'] != 'exploratory' or manifest['hold_sessions'] != HOLD_SESSIONS
                    or (manifest['data_from'], manifest['data_to']) != (str(days[0]), str(days[-1]))):
                raise ValueError('research snapshot is incompatible with the holdout protocol')
            _, sealed = periods(days)
            protocol = protocol_for(manifest, sealed)
            sha = freeze_protocol(folder / 'swing-reversal-holdout-protocol.json', protocol)

            # Freeze the protocol before reading any feature or outcome rows in this window.
            eligible = sealed[:len(sealed) - HOLD_SESSIONS + 1]
            readings = db.execute("""
                SELECT entry_day, isin, rsi_14, bollinger_z_20 FROM features
                WHERE entry_day IN (SELECT unnest(?::DATE[]))
            """, [eligible]).fetchall()
            outcomes = {(day, isin): (entry, exit_) for day, isin, entry, exit_ in db.execute("""
                SELECT entry_day, isin, entry_open, exit_close FROM labels
                WHERE entry_day IN (SELECT unnest(?::DATE[])) AND status = 'price_proxy'
                  AND CAST(timezone('Asia/Seoul', exit_at) AS DATE) <= ?
            """, [eligible, sealed[-1]]).fetchall()}
        base, stress = (ScenarioCosts(**protocol[name]) for name in ('costs_bps', 'stress_costs_bps'))
        results = {}
        for name, rule in RULES.items():
            signals = [Candidate(day, isin, {'rsi_14': rsi, 'bollinger_z_20': z}[rule['field']])
                       for day, isin, rsi, z in readings]
            level = rule['threshold']
            results[name] = {
                'base': compare_threshold(signals, level, outcomes, eligible, base),
                'stress': compare_threshold(signals, level, outcomes, eligible, stress),
                'robustness': describe_robustness(signals, level, outcomes, base),
            }
        print(json.dumps({'protocol_sha256': sha, 'protocol': protocol,
                          'eligible_entry_sessions': len(eligible), 'results': results}, indent=2))
    except (OSError, ValueError, KeyError, TypeError, duckdb.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()

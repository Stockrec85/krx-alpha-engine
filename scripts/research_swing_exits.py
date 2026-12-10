"""Compare fixed holding durations and a close-based stop using verified daily bars."""

import argparse
from collections import Counter
from dataclasses import asdict, replace
from datetime import date, datetime
import json
import os
from pathlib import Path

import duckdb

from build_swing_research import read_memberships, read_official, read_prices
from ingest_phase2 import ROOT, historical_batches
from revalidate_swing_reversal import describe_robustness, freeze_protocol
from krx_alpha.expansion_plan import plan_id
from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.pilot_calendar import pilot_calendar
from krx_alpha.swing_baseline import TOP_K, Candidate, compare_threshold, periods, scores, threshold_selection
from krx_alpha.swing_combination import MIN_LABELED_PER_BLOCK, RECENT_SESSIONS, Reading, candidate_sets, robust_rank
from krx_alpha.swing_research import HOLD_SESSIONS, LOOKBACK, ScenarioCosts, Session, risk_exit_label


DURATIONS = (2, 3, 5)
STOPS = (None, 800)
ENTRIES = ('lower_band', 'recovery_with_accumulation')


def selections(db, dates, days):
    index = dates.index(days[0])
    reading_days = dates[max(0, index - RECENT_SESSIONS):dates.index(days[-1]) + 1]
    rows = [Reading(*row) for row in db.execute("""
        SELECT entry_day, isin, rsi_14, bollinger_z_20, return_1, return_20, accumulation_distribution_5
        FROM features WHERE entry_day IN (SELECT unnest(?::DATE[]))
    """, [reading_days]).fetchall()]
    entry_days = set(days)
    return {
        'lower_band': [Candidate(r.day, r.isin, r.band) for r in rows if r.day in entry_days],
        'recovery_with_accumulation': candidate_sets(rows, dates, days)['rsi_band_recovery+accumulation'],
    }


def block_data(folder, all_wanted, dates, days):
    required_dates = set(dates[dates.index(days[0]) - 1:dates.index(days[-1]) + HOLD_SESSIONS])
    wanted = {(ticker, day) for ticker, day in all_wanted if day in required_dates}
    official = read_official(folder, wanted)
    members = read_memberships(folder, wanted, official)
    bars, fingerprint = read_prices(folder, wanted, official)
    return members, bars, fingerprint


def outcomes_for(candidates, threshold, sessions, indices, ticker_by_isin, members, bars, duration, stop):
    strategy, control = threshold_selection(candidates, threshold)
    outcomes, statuses, exits = {}, Counter(), {}
    keys = {(row.day, row.isin) for row in strategy + control}
    for day, isin in sorted(keys):
        ticker = ticker_by_isin.get((isin, sessions[indices[day] - 1].day))
        if ticker is None:
            statuses['missing_identity'] += 1
            continue
        status, label = risk_exit_label(sessions, indices[day], members[ticker], bars[ticker],
                                        ScenarioCosts(0, 0, 0), duration, stop)
        statuses[status] += 1
        if label is not None:
            outcomes[day, isin] = (label['entry_open'], label['exit_price'])
            exits[day, isin] = label['exit_reason']
    return outcomes, dict(statuses), exits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', required=True, type=Path)
    parser.add_argument('--plan', required=True, type=Path)
    args = parser.parse_args()
    folder = args.private_dir.resolve()
    feature_db = folder / 'swing-exploratory.duckdb'
    if folder.is_relative_to(ROOT) or args.plan.resolve().is_relative_to(ROOT):
        parser.error('data and the plan must be outside the Git checkout')
    if not feature_db.is_file() or feature_db.is_symlink():
        parser.error('private exploratory features are required')
    os.umask(0o077)
    try:
        sessions = [Session(day, datetime.combine(day, opens, SEOUL), datetime.combine(day, closes, SEOUL))
                    for day, status, opens, closes, *_ in pilot_calendar() if status.startswith('open_')]
        dates = [session.day for session in sessions]
        indices = {day: i for i, day in enumerate(dates)}
        windows, excluded = periods(dates)
        development = windows['development'][LOOKBACK:]
        mid = len(development) // 2
        blocks = [development[:mid - HOLD_SESSIONS + 1], development[mid:]]
        _, _, expected, plan = historical_batches(folder, args.plan)
        ticker_by_isin = {(security['isin'], day): span['ticker'] for security in plan['securities']
                          for span in security['spans']
                          for day in dates[indices[date.fromisoformat(span['from'])]:
                                           indices[date.fromisoformat(span['to'])] + 1]}
        with duckdb.connect(str(feature_db), read_only=True) as db:
            manifest = json.loads(db.execute('SELECT metadata FROM research_manifest').fetchone()[0])
            if (manifest['mode'] != 'exploratory' or manifest['plan_id'] != plan_id(plan)
                    or manifest['hold_sessions'] != HOLD_SESSIONS):
                raise ValueError('research snapshot is incompatible with the exit study')
            base = ScenarioCosts(**manifest['assumed_costs_bps'])
            stress = replace(base, commission_bps=base.commission_bps * 2, slippage_bps=base.slippage_bps * 2)
            protocol = {
                'study': 'swing-exits-v1', 'entries': list(ENTRIES), 'durations': list(DURATIONS), 'stops_bps': list(STOPS),
                'top_k': TOP_K, 'minimum_labeled_per_block': MIN_LABELED_PER_BLOCK,
                'development_blocks': [[str(days[0]), str(days[-1])] for days in blocks],
                'validation': [str(windows['validation'][0]), str(windows['validation'][-1])],
                'excluded_previous_holdout': [str(excluded[0]), str(excluded[-1])],
                'costs_bps': asdict(base), 'stress_costs_bps': asdict(stress),
                'plan_id': manifest['plan_id'], 'price_revision_hash': manifest['price_revision_hash'],
                'selection_rule': 'maximize weaker development block stress mean, then weaker block win rate',
                'exit_rule': 'on a close stop, exit next open; otherwise use the final close',
            }
            sha = freeze_protocol(folder / 'swing-exit-protocol.json', protocol)
            parameters = [(entry, duration, stop) for entry in ENTRIES for duration in DURATIONS for stop in STOPS]
            development_results = {key: [] for key in parameters}
            for days in blocks:
                entries = selections(db, dates, days)
                members, bars, fingerprint = block_data(folder, expected['kis'], dates, days)
                for key in parameters:
                    entry, duration, stop = key
                    candidates = entries[entry]
                    threshold = -2 if entry == 'lower_band' else 0
                    outcomes, _, _ = outcomes_for(candidates, threshold, sessions, indices, ticker_by_isin,
                                                   members, bars, duration, stop)
                    left, right = threshold_selection(candidates, threshold)
                    development_results[key].append({'strategy': scores(left, outcomes, stress),
                                                     'control': scores(right, outcomes, stress),
                                                     'price_hash': fingerprint})
            eligible = {key: rank for key, folds in development_results.items()
                        if (rank := robust_rank([r['strategy'] for r in folds])) is not None}
            report = {'protocol': protocol, 'protocol_sha256': sha, 'development_stress': [
                {'entry': key[0], 'duration': key[1], 'stop_bps': key[2], 'blocks': folds}
                for key, folds in development_results.items()]}
            if eligible:
                picked = max(eligible, key=eligible.get)
                freeze_protocol(folder / 'swing-exit-selected.json',
                                {'protocol_sha256': sha, 'rule': list(picked)})
                days = windows['validation']
                entries = selections(db, dates, days)
                members, bars, fingerprint = block_data(folder, expected['kis'], dates, days)
                entry, duration, stop = picked
                candidates = entries[entry]
                threshold = -2 if entry == 'lower_band' else 0
                outcomes, statuses, exits = outcomes_for(candidates, threshold, sessions, indices, ticker_by_isin,
                                                         members, bars, duration, stop)
                chosen, _ = threshold_selection(candidates, threshold)
                report.update(selected={'entry': entry, 'duration': duration, 'stop_bps': stop}, validation={
                    'base': compare_threshold(candidates, threshold, outcomes, days, base),
                    'stress': compare_threshold(candidates, threshold, outcomes, days, stress),
                    'robustness': describe_robustness(candidates, threshold, outcomes, base),
                    'selected_exits': dict(Counter(exits[key] for row in chosen
                                                   if (key := (row.day, row.isin)) in exits)),
                    'unique_outcome_statuses': statuses, 'price_hash': fingerprint,
                })
                alternative_stop = STOPS[1] if stop is None else None
                alternate, _, alternate_exits = outcomes_for(candidates, threshold, sessions, indices, ticker_by_isin,
                                                              members, bars, duration, alternative_stop)
                report['validation']['same_entry_and_duration_alternative_stop'] = {
                    'stop_bps': alternative_stop, 'base': scores(chosen, alternate, base),
                    'robustness': describe_robustness(chosen, threshold, alternate, base),
                    'selected_exits': dict(Counter(alternate_exits[key] for row in chosen
                                                   if (key := (row.day, row.isin)) in alternate_exits)),
                }
            else:
                report.update(selected=None, reason='insufficient_labeled_trades_in_development_blocks')
        print(json.dumps(report, indent=2))
    except (OSError, ValueError, KeyError, TypeError, duckdb.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()

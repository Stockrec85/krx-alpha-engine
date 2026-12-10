"""Evaluate a frozen swing decision against subsequently observed official daily bars."""

import argparse
from collections import Counter
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from statistics import fmean

from ingest_phase2 import ROOT
from observe_krx_availability import read_snapshot_payloads, snapshot_as_of
from prepare_forward_swing import BOLLINGER_EXITS, observed_inputs
from krx_alpha.ingestion.common import CollectorError
from krx_alpha.swing_forward_log import append_outcome, frozen_decision
from krx_alpha.swing_research import HOLD_SESSIONS, ScenarioCosts, Session, holding_label, risk_exit_label


def score_ranked(ranked, inputs, sessions, costs, *, comparison=False, stop_bps=None):
    statuses, rows = Counter(), []
    for candidate in ranked:
        isin = candidate['isin']
        members, bars = {}, {}
        for day, daily in inputs.items():
            if isin in daily:
                *_, member, bar = daily[isin]
                members[day] = member
                if bar is not None:
                    bars[day] = bar
        if comparison:
            code, label = risk_exit_label(sessions, 1, members, bars, costs, HOLD_SESSIONS, stop_bps)
        else:
            code, label = holding_label(sessions, 1, members, bars, costs)
        statuses[code] += 1
        if label is not None:
            label = {**label, 'entry_at': label['entry_at'].isoformat(), 'exit_at': label['exit_at'].isoformat()}
        rows.append({'isin': isin, 'status': code, 'label': label})
    realized = [row['label']['net_return'] for row in rows if row['label'] is not None]
    summary = {'candidates': len(ranked), 'statuses': dict(statuses),
               'mean_proxy_net_return': fmean(realized) if realized else None}
    if comparison:
        summary.update(labeled=len(realized),
                       positive_fraction=sum(value > 0 for value in realized) / len(realized) if realized else None,
                       worst_proxy_net_return=min(realized) if realized else None,
                       exit_reasons=dict(Counter(row['label']['exit_reason'] for row in rows if row['label'])))
    return summary, rows


def score_exit_policies(ranked, inputs, sessions, costs):
    summary, detail = {}, {}
    for name, stop in BOLLINGER_EXITS.items():
        summary[name], detail[name] = score_ranked(ranked, inputs, sessions, costs, comparison=True, stop_bps=stop)
    paired = [stop['label']['net_return'] - fixed['label']['net_return']
              for fixed, stop in zip(detail['fixed5'], detail['close_stop8'], strict=True)
              if fixed['label'] is not None and stop['label'] is not None]
    return {'exit_policies': summary, 'paired_exit_comparison': {'labeled_pairs': len(paired),
            'stop_minus_fixed_mean': fmean(paired) if paired else None}}, detail


def score_frozen(decision, observations, now):
    report = decision['report']
    entry = report['entry_date']
    if report['status'] != 'ready':
        return {'entry_date': entry, 'status': 'decision_withheld', 'reason': report['status']}, {}
    horizon = [Session(date.fromisoformat(s['date']), datetime.fromisoformat(s['open']),
                       datetime.fromisoformat(s['close'])) for s in decision['horizon']]
    if len(horizon) != HOLD_SESSIONS or str(horizon[0].day) != entry:
        raise ValueError('frozen holding calendar is invalid')
    if now < horizon[-1].closes:
        return {'entry_date': entry, 'status': 'holding_window_open',
                'expected_exit_at': horizon[-1].closes.isoformat()}, {}
    snapshots = {session.day: snapshot_as_of(observations, session.day, now) for session in horizon}
    missing = [str(day) for day, snapshot in snapshots.items() if snapshot is None]
    if missing:
        return {'entry_date': entry, 'status': 'awaiting_official_data', 'missing_dates': missing}, {}

    prior_record = decision['prior_session']
    prior_session = Session(date.fromisoformat(prior_record['date']), datetime.fromisoformat(prior_record['open']),
                            datetime.fromisoformat(prior_record['close']))
    prior_day = prior_session.day
    if str(prior_day) != max(decision['snapshots']) or prior_day >= horizon[0].day:
        raise ValueError('frozen prior session is invalid')
    prior = snapshot_as_of(observations, prior_day, datetime.fromisoformat(report['input_cutoff']))
    if prior is None or prior['fingerprint'] != decision['snapshots'][str(prior_day)]:
        raise ValueError('the prior-session snapshot does not match the frozen decision')
    inputs = {day: observed_inputs(day, info, read_snapshot_payloads(observations, day, info))
              for day, info in {prior_day: prior, **snapshots}.items()}
    sessions = [prior_session, *horizon]
    costs = ScenarioCosts(**decision['costs_bps'])
    policies = report.get('exit_policies')
    if policies is not None and policies != BOLLINGER_EXITS:
        raise ValueError('unexpected recorded exit policies')
    detail, summary = {}, {}
    for name, ranked in decision['rankings'].items():
        summary[name], detail[name] = (score_exit_policies(ranked, inputs, sessions, costs) if policies is not None
                                       else score_ranked(ranked, inputs, sessions, costs))
    return {'entry_date': entry, 'status': 'price_proxy_scored', 'strategies': summary}, {
        'snapshots': {str(day): info['fingerprint'] for day, info in snapshots.items()}, 'results': detail,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    parser.add_argument('--entry-date', type=date.fromisoformat, required=True)
    args = parser.parse_args()
    folder = args.private_dir.resolve()
    decisions, observations = (folder / name for name in ('forward-swing.sqlite3', 'krx-availability.sqlite3'))
    if folder.is_relative_to(ROOT) or decisions.is_symlink() or observations.is_symlink():
        parser.error('decision and availability databases must be private local files')
    if not decisions.is_file():
        print(json.dumps({'entry_date': str(args.entry_date), 'status': 'no_frozen_decision'}))
        return 2
    os.umask(0o077)
    try:
        with sqlite3.connect(f'{decisions.as_uri()}?mode=rw', uri=True) as log:
            decision = frozen_decision(log, args.entry_date)
            if decision is None:
                print(json.dumps({'entry_date': str(args.entry_date), 'status': 'no_frozen_decision'}))
                return 2
            now = datetime.now(timezone.utc)
            with sqlite3.connect(f'{observations.as_uri()}?mode=ro', uri=True) as data:
                report, detail = score_frozen(decision, data, now)
            if detail:
                report['outcome_sha256'] = append_outcome(log, args.entry_date, now, {'report': report, **detail})
            print(json.dumps(report, indent=2))
            return 0 if detail else 2
    except (CollectorError, OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    raise SystemExit(main())

"""Prepare a forward swing ranking using only KRX payloads observed by the cutoff."""

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date, datetime, time, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from audit_krx_daily import daily_trades
from ingest_phase2 import ROOT, load_expansion_plan
from observe_krx_availability import read_snapshot_payloads, snapshot_as_of
from krx_alpha.expansion_plan import plan_id, select_dated_cohort
from krx_alpha.historical_universe import MARKETS, decode_day
from krx_alpha.ingestion.common import CollectorError
from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.pilot_calendar import pilot_calendar
from krx_alpha.pilot_storage import canonical_json, digest
from krx_alpha.swing_baseline import Candidate, selection, threshold_selection
from krx_alpha.swing_forward_log import SCHEMA as DECISION_SCHEMA, freeze_decision, frozen_decision
from krx_alpha.swing_research import DailyBar, HOLD_SESSIONS, LOOKBACK, Membership, ScenarioCosts, Session, feature_at


def calendar_through(entry_day, extension):
    calendar = list(pilot_calendar())
    sessions = [Session(day, datetime.combine(day, opens, SEOUL), datetime.combine(day, closes, SEOUL))
                for day, status, opens, closes, *_ in calendar
                if day <= entry_day and status.startswith('open_')]
    cutoff = calendar[-1][0]
    added = {date.fromisoformat(row['date']): row for row in extension}
    if len(added) != len(extension) or any(day <= cutoff for day in added):
        raise ValueError('calendar extension has overlapping or duplicate dates')
    while cutoff < entry_day:
        cutoff += timedelta(days=1)
        if cutoff.weekday() >= 5 and cutoff not in added:
            continue
        if cutoff not in added:
            raise ValueError(f'calendar has no session or closure for {cutoff}')
        row = added[cutoff]
        if row['status'] == 'closed':
            continue
        if row['status'] != 'open':
            raise ValueError(f'invalid session status for {cutoff}')
        opens, closes = (time.fromisoformat(row[key]) for key in ('open', 'close'))
        if opens.tzinfo is not None or closes.tzinfo is not None or not opens < closes:
            raise ValueError(f'invalid local session hours for {cutoff}')
        sessions.append(Session(cutoff, datetime.combine(cutoff, opens, SEOUL),
                                datetime.combine(cutoff, closes, SEOUL)))
    return sessions


def sessions_through(entry_day, extension):
    sessions = calendar_through(entry_day, extension)
    if not sessions or sessions[-1].day != entry_day:
        raise ValueError('entry date must be an open session in the supplied calendar')
    if len(sessions) <= LOOKBACK:
        raise ValueError('calendar does not provide enough prior sessions')
    return sessions[-LOOKBACK - 1:]


def planned_horizon(entry_day, extension):
    end = max([entry_day, *(date.fromisoformat(row['date']) for row in extension)])
    horizon = [s for s in calendar_through(end, extension) if s.day >= entry_day][:HOLD_SESSIONS]
    if len(horizon) != HOLD_SESSIONS or horizon[0].day != entry_day:
        raise ValueError('calendar must include the planned five open sessions from entry')
    return [session_record(s) for s in horizon]


def session_record(session):
    return {'date': str(session.day), 'open': session.opens.isoformat(), 'close': session.closes.isoformat()}


def observed_inputs(day, snapshot, payloads):
    members = decode_day(day, {market: payloads['members', market] for market in MARKETS})
    trades = {market: daily_trades(payloads['trades', market], day) for market in MARKETS}
    original = {market: {r['ISU_CD']: r for r in payloads['trades', market]['OutBlock_1']} for market in MARKETS}
    available = datetime.fromisoformat(snapshot['observed_available_at'])
    output = {}
    for isin, ticker, market, name, _, _, share_class in members:
        if ticker not in trades[market]:
            continue
        volume, prices = trades[market][ticker]
        try:
            shares = int(original[market][ticker]['LIST_SHRS'].replace(',', ''))
        except (AttributeError, KeyError, TypeError, ValueError):
            shares = 0
        bar = None
        if prices is not None:
            open_, high, low, close = prices
            if (volume == 0 and min(prices) >= 0 or
                    0 < low <= min(open_, close) <= max(open_, close) <= high):
                bar = DailyBar(*prices, volume, available)
        output[isin] = (ticker, market, name, share_class, Membership(shares if shares > 0 else None, available), bar)
    return output


BOLLINGER_RULE = 'bollinger20_lower2'
BOLLINGER_EXITS = {'fixed5': None, 'close_stop8': 800}


def build_report(db, sessions, cutoff, preferred, *, entry_rule='momentum_20'):
    history = sessions[:-1]
    snapshots = {s.day: snapshot_as_of(db, s.day, cutoff) for s in history}
    missing = [str(day) for day, snapshot in snapshots.items() if snapshot is None]
    result = {'entry_date': str(sessions[-1].day), 'input_cutoff': cutoff.isoformat(), 'entry_rule': entry_rule,
              'required_history_days': LOOKBACK, 'available_history_days': LOOKBACK - len(missing),
              'missing_history_days': missing, 'status': 'insufficient_observed_history' if missing else 'ready'}
    if missing:
        return result, {}

    memberships, bars = defaultdict(dict), defaultdict(dict)
    for day, snapshot in snapshots.items():
        daily = observed_inputs(day, snapshot, read_snapshot_payloads(db, day, snapshot))
        for isin, (_, _, _, _, member, bar) in daily.items():
            memberships[isin][day] = member
            if bar is not None:
                bars[isin][day] = bar

    cohort = select_dated_cohort([(isin, ticker, market, share_class, name)
                                  for isin, (ticker, market, name, share_class, _, _) in daily.items()], preferred)
    statuses, candidates, features = Counter(), [], {}
    for ticker, (isin, _, market) in cohort.items():
        code, values = feature_at(sessions, LOOKBACK, memberships[isin], bars[isin], as_of=cutoff)
        statuses[code] += 1
        if values:
            features[isin] = {'ticker': ticker, 'market': market, **values,
                              'as_of': values['as_of'].isoformat(), 'last_input_day': str(values['last_input_day'])}
            score = values['bollinger_z_20'] if entry_rule == BOLLINGER_RULE else values['return_20']
            candidates.append(Candidate(sessions[-1].day, isin, score))
    if entry_rule == BOLLINGER_RULE:
        entries, control = threshold_selection(candidates, -2)
        selected = {BOLLINGER_RULE: entries, 'deterministic_control': control}
    else:
        selected = selection(candidates)
    rankings = {label: [{'isin': row.isin, **features[row.isin]} for row in rows]
                for label, rows in selected.items()}
    status = 'ready' if any(rankings.values()) else 'no_entry_signal' if candidates else 'no_eligible_features'
    result.update(status=status,
                  cohort_size=len(cohort), feature_statuses=dict(statuses),
                  candidate_counts={name: len(items) for name, items in rankings.items()})
    return result, {'snapshots': {str(day): info['fingerprint'] for day, info in snapshots.items()},
                    'rankings': rankings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--entry-date', type=date.fromisoformat, required=True)
    parser.add_argument('--entry-rule', default='momentum_20', choices=('momentum_20', BOLLINGER_RULE))
    parser.add_argument('--session-file', type=Path, required=True, help='Calendar extension with opening and closing times')
    args = parser.parse_args()
    folder = args.private_dir.resolve()
    if folder.is_relative_to(ROOT) or args.plan.resolve().is_relative_to(ROOT):
        parser.error('data and the plan must be outside the Git checkout')
    ledger = folder / 'krx-availability.sqlite3'
    if not ledger.is_file() or ledger.is_symlink():
        parser.error('private KRX availability database is missing')
    os.umask(0o077)
    try:
        calendar = json.loads(args.session_file.read_bytes())
        sessions = sessions_through(args.entry_date, calendar['sessions'])
        entry = sessions[-1]
        now = datetime.now(timezone.utc)
        decision_at = entry.opens - timedelta(minutes=1)
        cutoff = min(now, decision_at)
        decision_log = folder / 'forward-swing.sqlite3'
        if decision_log.is_symlink():
            raise ValueError('decision log must stay in the private folder')
        if decision_log.is_file():
            with sqlite3.connect(f'{decision_log.as_uri()}?mode=ro', uri=True) as db:
                previous = frozen_decision(db, entry.day)
            if previous is not None:
                print(json.dumps(previous['report'], indent=2))
                return 0 if previous['report']['status'] == 'ready' else 2
        if now >= entry.opens:
            print(json.dumps({'entry_date': str(entry.day), 'status': 'decision_window_missed'}))
            return 2
        plan, preferred = load_expansion_plan(args.plan)
        with sqlite3.connect(f'{ledger.as_uri()}?mode=ro', uri=True) as db:
            report, detail = build_report(db, sessions, cutoff, preferred, entry_rule=args.entry_rule)
        policy = BOLLINGER_EXITS if args.entry_rule == BOLLINGER_RULE else None
        report.update(plan_id=plan_id(plan), calendar_basis=calendar['basis'],
                      scheduled_decision_at=decision_at.isoformat(), prospective_preview=cutoff < decision_at)
        if policy is not None:
            report['exit_policies'] = policy
        if not report['prospective_preview']:
            now = datetime.now(timezone.utc)
            if now >= entry.opens:
                print(json.dumps({'entry_date': str(entry.day), 'status': 'decision_window_missed'}))
                return 2
            horizon = planned_horizon(entry.day, calendar['sessions']) if report['status'] == 'ready' else []
            report['frozen_at'] = now.isoformat()
            with sqlite3.connect(decision_log, timeout=5) as db:
                db.executescript(DECISION_SCHEMA)
                frozen = freeze_decision(db, entry, now, {'report': report, 'horizon': horizon,
                                                          'prior_session': session_record(sessions[-2]),
                                                          'costs_bps': asdict(ScenarioCosts()), **detail})
            report, detail = frozen['report'], {}
        if detail:
            output = canonical_json({'report': report, **detail})
            path = folder / f'forward-swing-{args.entry_date}-{digest(output)}.json'
            with NamedTemporaryFile(dir=folder, delete=False) as writer:
                writer.write(output.encode())
            os.replace(writer.name, path)
        print(json.dumps(report, indent=2))
        return 0 if report['status'] == 'ready' else 2
    except (CollectorError, OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    raise SystemExit(main())

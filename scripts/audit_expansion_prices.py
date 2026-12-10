"""Measure price coverage against the verified expansion cohorts and KRX calendar."""

import argparse
from datetime import date, time
import json
from pathlib import Path

import duckdb

from ingest_phase2 import ROOT, expansion_cohort, historical_batches
from krx_alpha.pilot_calendar import pilot_calendar


def summarize(db, expected, sessions):
    pairs = [(source, ticker, str(day)) for source, members in expected.items()
             for ticker, day in sorted(members)]
    db.execute("""
        CREATE TEMP TABLE expected_prices AS
        SELECT item[1] source_id, item[2] ticker, item[3]::DATE trade_date
        FROM (SELECT unnest(from_json(?, '[["VARCHAR"]]')) item)
    """, [json.dumps(pairs)])
    db.execute("""
        CREATE TEMP TABLE expected_sessions (trade_date DATE, opens TIME, closes TIME)
    """)
    db.executemany('INSERT INTO expected_sessions VALUES (?, ?, ?)', sessions)
    db.execute("""
        CREATE TEMP VIEW price_days AS
        SELECT e.source_id, e.ticker, e.trade_date,
               count(b.source_label) AS bar_count,
               sum(b.volume_shares) AS volume_shares,
               count(*) FILTER (WHERE e.source_id = 'kiwoom' AND b.source_label IS NOT NULL
                 AND b.source_label::TIME >= s.opens
                 AND b.source_label::TIME < (s.closes - INTERVAL '10 minutes')::TIME) AS continuous_bars,
               count(*) FILTER (WHERE e.source_id = 'kiwoom' AND b.source_label IS NOT NULL
                 AND (b.source_label::TIME < s.opens OR b.source_label::TIME > s.closes)) AS outside_session,
               count(*) FILTER (WHERE e.source_id = 'kiwoom' AND b.source_label IS NOT NULL
                 AND b.source_label::TIME = s.closes) AS closing_prints,
               date_diff('minute', s.opens, s.closes - INTERVAL '10 minutes') // 5 AS expected_continuous
        FROM expected_prices e
        JOIN expected_sessions s USING (trade_date)
        LEFT JOIN current_price_bars b USING (source_id, ticker, trade_date)
        GROUP BY e.source_id, e.ticker, e.trade_date, s.opens, s.closes
    """)
    sources = db.execute("""
        SELECT source_id, count(*), count(*) FILTER (WHERE bar_count > 0), sum(bar_count)
        FROM price_days GROUP BY source_id ORDER BY source_id
    """).fetchall()
    missing = db.execute("""
        WITH latest_attempts AS (
            SELECT * FROM ingest_attempts
            QUALIFY row_number() OVER (PARTITION BY source_id, ticker, requested_from, requested_to
                                       ORDER BY started_at DESC) = 1
        ), covered AS (
            SELECT p.source_id, p.ticker, p.trade_date,
                bool_or(a.outcome IN ('loaded', 'replayed')) AS success,
                bool_or(a.outcome = 'failed' AND a.error_code = 'empty_price_batch') AS empty_response,
                bool_or(a.outcome = 'failed' AND a.error_code <> 'empty_price_batch') AS request_failure,
                bool_or(a.outcome = 'running') AS running
            FROM price_days p LEFT JOIN latest_attempts a
              ON a.source_id = p.source_id AND a.ticker = p.ticker
              AND p.trade_date BETWEEN a.requested_from AND a.requested_to
            WHERE p.bar_count = 0
            GROUP BY p.source_id, p.ticker, p.trade_date
        )
        SELECT source_id, CASE WHEN success THEN 'missing_in_returned_batch'
                            WHEN empty_response THEN 'empty_response'
                            WHEN request_failure THEN 'failed_request'
                            WHEN running THEN 'unfinished_attempt'
                            ELSE 'not_attempted' END AS reason,
               count(*) FROM covered GROUP BY ALL ORDER BY 1, 2
    """).fetchall()
    grid = db.execute("""
        SELECT count(*) FILTER (WHERE continuous_bars = expected_continuous),
               count(*) FILTER (WHERE continuous_bars < expected_continuous),
               coalesce(sum(greatest(expected_continuous - continuous_bars, 0)), 0),
               coalesce(sum(outside_session), 0),
               count(*) FILTER (WHERE closing_prints = 0)
        FROM price_days WHERE source_id = 'kiwoom' AND bar_count > 0
    """).fetchone()
    shared, = db.execute("""
        SELECT count(*) FROM (SELECT ticker, trade_date FROM price_days WHERE bar_count > 0
                              GROUP BY ticker, trade_date HAVING count(*) = 2)
    """).fetchone()
    volumes = db.execute("""
        SELECT count(*) FILTER (WHERE d.bar_count = 1 AND d.volume_shares = 0 AND m.bar_count = 0),
               count(*) FILTER (WHERE d.bar_count = 1 AND d.volume_shares > 0 AND m.bar_count = 0),
               count(*) FILTER (WHERE d.bar_count = 1 AND m.bar_count > 0 AND d.volume_shares = m.volume_shares),
               count(*) FILTER (WHERE d.bar_count = 1 AND m.bar_count > 0 AND d.volume_shares > m.volume_shares),
               count(*) FILTER (WHERE d.bar_count = 1 AND m.bar_count > 0 AND d.volume_shares < m.volume_shares)
        FROM price_days d JOIN price_days m USING (ticker, trade_date)
        WHERE d.source_id = 'kis' AND m.source_id = 'kiwoom'
    """).fetchone()
    return {
        'sources': {source: {'expected_instrument_days': total, 'observed_instrument_days': present,
                             'missing_instrument_days': total - present, 'rows': rows}
                    for source, total, present, rows in sources},
        'missing': [{'source': source, 'reason': reason, 'instrument_days': count}
                    for source, reason, count in missing],
        'shared_instrument_days': shared,
        'kiwoom_grid': dict(zip(('complete_continuous_days', 'incomplete_continuous_days',
                                 'unobserved_continuous_slots', 'outside_session_rows',
                                 'days_without_closing_print'), grid, strict=True)),
        'volume_comparison': dict(zip(('zero_daily_volume_without_minute_bars',
                                       'positive_daily_volume_without_minute_bars',
                                       'equal_when_both_present', 'daily_higher_when_both_present',
                                       'intraday_higher_when_both_present'),
                                      volumes, strict=True)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--date', type=date.fromisoformat, help='Audit a dated cohort instead of the historical plan')
    args = parser.parse_args()
    folder = args.private_dir.resolve()
    if folder.is_relative_to(ROOT) or args.plan.resolve().is_relative_to(ROOT):
        parser.error('data and the plan must be outside the Git checkout')
    database = folder / 'expansion-market.duckdb'
    if database.is_symlink() or not database.is_file():
        parser.error('private expansion price database is missing')
    try:
        sessions = {day: (opens, closes) for day, status, opens, closes, *_ in pilot_calendar()
                    if status.startswith('open_')}
        assumed_session = None
        if args.date:
            cohort, _, _ = expansion_cohort(folder, args.plan, args.date)
            expected = {source: {(ticker, args.date) for ticker in cohort} for source in ('kis', 'kiwoom')}
            if args.date not in sessions:
                sessions[args.date] = time(9), time(15, 30)
                assumed_session = f'{args.date} 09:00–15:30 Asia/Seoul'
        else:
            _, _, expected, _ = historical_batches(folder, args.plan)
        days = {day for members in expected.values() for _, day in members}
        with duckdb.connect(str(database), read_only=True) as db:
            report = summarize(db, expected, [(day, *sessions[day]) for day in sorted(days)])
        if assumed_session:
            report['assumed_regular_session'] = assumed_session
    except (OSError, ValueError, KeyError, TypeError, duckdb.Error) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

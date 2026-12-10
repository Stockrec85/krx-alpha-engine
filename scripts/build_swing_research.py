"""Build private daily swing features and a five-session price-proxy target."""

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import duckdb

from audit_krx_daily import ROUTES, daily_trades
from ingest_phase2 import ROOT, historical_batches
from krx_alpha.expansion_plan import plan_id
from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.pilot_calendar import pilot_calendar
from krx_alpha.pilot_storage import canonical_json, digest
from krx_alpha.swing_research import DailyBar, HOLD_SESSIONS, LOOKBACK, Membership, ScenarioCosts, Session
from krx_alpha.swing_research import feature_at, holding_label


SCHEMA = """
CREATE TABLE research_manifest (metadata JSON NOT NULL);
CREATE TABLE decisions (
    isin VARCHAR, entry_day DATE, status VARCHAR NOT NULL, PRIMARY KEY (isin, entry_day)
);
CREATE TABLE features (
    isin VARCHAR, entry_day DATE, ticker VARCHAR NOT NULL, as_of TIMESTAMPTZ NOT NULL,
    last_input_day DATE NOT NULL, return_5 DOUBLE, return_20 DOUBLE,
    sma_20_distance DOUBLE, volatility_20 DOUBLE, last_range DOUBLE, volume_ratio_20 DOUBLE,
    rsi_14 DOUBLE, bollinger_z_20 DOUBLE, donchian_20_breakout DOUBLE,
    return_1 DOUBLE, accumulation_distribution_5 DOUBLE,
    PRIMARY KEY (isin, entry_day)
);
CREATE TABLE labels (
    isin VARCHAR, entry_day DATE, status VARCHAR NOT NULL,
    entry_at TIMESTAMPTZ, exit_at TIMESTAMPTZ, entry_open BIGINT, exit_close BIGINT,
    gross_return DOUBLE, net_return DOUBLE, net_positive BOOLEAN,
    PRIMARY KEY (isin, entry_day)
);
"""


def read_official(folder, wanted):
    """Read the validated KRX daily cache, including the listed share counts."""
    cache = folder / 'krx_daily_checkpoints' / 'phase1.sqlite3'
    if cache.is_symlink() or not cache.is_file():
        raise ValueError('official KRX daily checkpoints are missing')
    output = {}
    with sqlite3.connect(f'{cache.as_uri()}?mode=ro', uri=True) as db:
        for day in sorted({day for _, day in wanted}):
            for market in ROUTES:
                task = json.dumps(['krx', 'daily-trades-v1', [market, str(day)]], ensure_ascii=False)
                stored = db.execute('SELECT payload FROM task_results WHERE task = ?', [task]).fetchone()
                if not stored:
                    raise ValueError(f'official KRX daily checkpoint missing for {day} {market}')
                payload = json.loads(stored[0])
                verified = daily_trades(payload, day)
                for row in payload['OutBlock_1']:
                    ticker = row['ISU_CD']
                    key = ticker, day
                    if key not in wanted:
                        continue
                    if key in output:
                        raise ValueError('official KRX daily contains a duplicate market assignment')
                    try:
                        shares = int(row['LIST_SHRS'].replace(',', ''))
                    except (ValueError, AttributeError, KeyError):
                        shares = None
                    volume, prices = verified[ticker]
                    output[key] = (volume, prices, shares if shares and shares > 0 else None)
    return output


def read_memberships(folder, wanted, official):
    members = defaultdict(dict)
    dates = [day for _, day in wanted]
    with duckdb.connect(str(folder / 'universe.duckdb'), read_only=True) as db:
        rows = db.execute('SELECT ticker, trade_date, available_at FROM latest_universe_members '
                          'WHERE trade_date BETWEEN ? AND ?', [min(dates), max(dates)]).fetchall()
    for ticker, day, available_at in rows:
        key = ticker, day
        if key in wanted:
            _, _, shares = official.get(key, (None, None, None))
            members[ticker][day] = Membership(shares, available_at)
    return members


def read_prices(folder, wanted, official):
    database = folder / 'expansion-market.duckdb'
    if database.is_symlink() or not database.is_file():
        raise ValueError('private expansion price database is missing')
    bars = defaultdict(dict)
    provenance = []
    dates = [day for _, day in wanted]
    with duckdb.connect(str(database), read_only=True) as db:
        for ticker, day, o, h, l, c, volume, stamp, bar_hash, batch in db.execute("""
            SELECT ticker, trade_date, open, high, low, close, volume_shares, available_at,
                   bar_sha256, batch_id
            FROM current_price_bars
            WHERE source_id = 'kis' AND price_basis = 'raw' AND interval_minutes = 1440
                AND trade_date BETWEEN ? AND ?
            ORDER BY ticker, trade_date
        """, [min(dates), max(dates)]).fetchall():
            key = ticker, day
            if key not in wanted or key not in official:
                continue
            krx_volume, krx_prices, _ = official[key]
            # Preserve no-trade observations for the rejection rules. Positive-volume OHLC
            # must match the official KRX daily record before entering the research dataset.
            if volume == krx_volume and (volume == 0 or (o, h, l, c) == krx_prices):
                bars[ticker][day] = DailyBar(o, h, l, c, volume, stamp)
                provenance.append((ticker, str(day), bar_hash, batch, stamp.isoformat() if stamp else None))
    return bars, digest(canonical_json(provenance))


def assemble(sessions, identities, members, bars, *, exploratory, costs):
    decisions, features, labels = [], [], []
    feature_statuses, label_statuses = Counter(), Counter()
    for ticker, isin in sorted(identities.items()):
        listing, series = members[ticker], bars[ticker]
        for index, session in enumerate(sessions[1:], start=1):
            if sessions[index - 1].day not in listing:
                continue
            key = isin, session.day
            status, values = feature_at(sessions, index, listing, series, exploratory=exploratory)
            decisions.append((*key, status))
            feature_statuses[status] += 1
            if values is None:
                continue
            features.append((*key, ticker, *values.values()))
            if exploratory:
                label_status, target = holding_label(sessions, index, listing, series, costs)
            else:
                label_status, target = 'execution_evidence_unverified', None
            labels.append((*key, label_status, *(target.values() if target else [None] * 7)))
            label_statuses[label_status] += 1
    return (decisions, features, labels), (dict(feature_statuses), dict(label_statuses))


def write_dataset(path, manifest, rows):
    with TemporaryDirectory(dir=path.parent) as directory:
        temporary = Path(directory) / path.name
        with duckdb.connect(str(temporary)) as db:
            db.begin()
            db.execute(SCHEMA)
            db.execute('INSERT INTO research_manifest VALUES (?)', [json.dumps(manifest)])
            for table, data in zip(('decisions', 'features', 'labels'), rows, strict=True):
                if data:
                    placeholders = ', '.join('?' for _ in data[0])
                    db.executemany(f'INSERT INTO {table} VALUES ({placeholders})', data)
            db.commit()
        os.replace(temporary, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', required=True, type=Path)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--exploratory', action='store_true',
                        help='Assume unknown inputs were available by the next open and emit price proxies')
    args = parser.parse_args()
    folder = args.private_dir.resolve()
    if folder.is_relative_to(ROOT) or args.plan.resolve().is_relative_to(ROOT):
        parser.error('data and the plan must be outside the Git checkout')
    os.umask(0o077)
    try:
        cohort, _, expected, plan = historical_batches(folder, args.plan)
        wanted = expected['kis']
        sessions = [Session(day, datetime.combine(day, opens, SEOUL), datetime.combine(day, closes, SEOUL))
                    for day, status, opens, closes, *_ in pilot_calendar()
                    if status.startswith('open_')]
        official = read_official(folder, wanted)
        members = read_memberships(folder, wanted, official)
        bars, input_hash = read_prices(folder, wanted, official)
        costs = ScenarioCosts()
        identities = {ticker: isin for ticker, (isin, _, _) in cohort.items()}
        rows, (decisions, labels) = assemble(sessions, identities, members, bars,
                                              exploratory=args.exploratory, costs=costs)
        manifest = {
            'mode': 'exploratory' if args.exploratory else 'verified_availability_only',
            'data_from': str(sessions[0].day), 'data_to': str(sessions[-1].day),
            'plan_id': plan_id(plan), 'price_revision_hash': input_hash,
            'official_inputs_hash': digest(canonical_json(sorted(
                (ticker, str(day), *row) for (ticker, day), row in official.items()))),
            'lookback': LOOKBACK, 'hold_sessions': HOLD_SESSIONS,
            'assumed_costs_bps': asdict(costs) if args.exploratory else None,
            'backtest_eligible': False,
            'available_at_assumption': 'Unknown prior-session data available before next open' if args.exploratory else None,
            'official_instrument_days': len(official), 'verified_price_days': sum(map(len, bars.values())),
            'decision_statuses': decisions, 'label_statuses': labels,
        }
        path = folder / ('swing-exploratory.duckdb' if args.exploratory else 'swing-verified-availability.duckdb')
        write_dataset(path, manifest, rows)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, duckdb.Error) as error:
        parser.error(str(error))
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()

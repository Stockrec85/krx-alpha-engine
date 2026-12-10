"""Read a hash-verified Phase 2 snapshot without accessing any brokerage API."""

from datetime import datetime, timedelta

import duckdb

from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.pilot import KIWOOM_MINUTE_INTERVAL
from krx_alpha.pilot_snapshot import verify_snapshot
from krx_alpha.strategy.base import Bar, Session

from .observed_input import read_input as read_observed_snapshot


def read_snapshot(folder, dataset_id, tickers, cadence, interval_minutes):
    manifest = verify_snapshot(folder, dataset_id)
    source = 'kis' if cadence == 'swing' else 'kiwoom'
    with duckdb.connect() as db:
        db.execute("SET TimeZone = 'UTC'")
        intervals = dict(db.execute('SELECT source_id, interval_minutes FROM read_parquet(?)',
                                    [str(folder / 'sources.parquet')]).fetchall())
        if intervals != {'kis': 1440, 'kiwoom': KIWOOM_MINUTE_INTERVAL} or intervals[source] != interval_minutes:
            raise ValueError('snapshot must contain KIS daily and Kiwoom 5-minute inputs')
        calendar = db.execute("""
            SELECT trade_date, planned_open_kst, planned_close_kst
            FROM read_parquet(?) WHERE starts_with(market_status, 'open_') ORDER BY trade_date
        """, [str(folder / 'trading_calendar.parquet')]).fetchall()
        rows = db.execute("""
            SELECT ticker, trade_date, open, high, low, close, volume_shares, bar_label_utc,
                   CASE WHEN revision > 1 AND available_at IS NOT NULL
                        THEN greatest(retrieved_at, available_at) ELSE available_at END
            FROM read_parquet(?) WHERE ticker IN (SELECT unnest(?::VARCHAR[]))
              AND source_id = ? AND interval_minutes = ? AND price_basis = 'raw'
            ORDER BY ticker, trade_date, source_label
        """, [str(folder / 'price_bars.parquet'), list(tickers), source, interval_minutes]).fetchall()
    sessions = tuple(Session(day, datetime.combine(day, opens, SEOUL), datetime.combine(day, closes, SEOUL))
                     for day, opens, closes in calendar)
    clocks = {session.day: session for session in sessions}
    views = {ticker: [] for ticker in tickers}
    for ticker, day, open_, high, low, close, volume, stamp, available_at in rows:
        session = clocks.get(day)
        if session is None:
            raise ValueError('cached price is on a closed or unspecified day')
        if cadence == 'swing':
            opens, ends = session.opens, session.closes
        else:
            if stamp is None:
                raise ValueError('cached intraday price has no opening label')
            opens = stamp.astimezone(SEOUL)
            ends = opens + timedelta(minutes=interval_minutes)
            if ends > session.closes - timedelta(minutes=10):
                continue  # Include only full continuous-session bars.
        views[ticker].append(Bar(ticker, day, opens, ends, available_at, open_, high, low, close, volume))
    return manifest, sessions, views


def read_memberships(database, tickers, sessions):
    if database.is_symlink() or not database.is_file():
        raise ValueError('private historical universe database is missing or is a symlink')
    with duckdb.connect(str(database), read_only=True) as db:
        scope = [session.day for session in sessions]
        snapshots = dict(db.execute("""
            SELECT DISTINCT trade_date, snapshot_id FROM latest_universe_members
            WHERE trade_date IN (SELECT unnest(?::DATE[])) AND origin IN ('krx_api', 'krx_export')
        """, [scope]).fetchall())
        members = db.execute("""
            SELECT trade_date, ticker, isin FROM latest_universe_members
            WHERE trade_date IN (SELECT unnest(?::DATE[])) AND ticker IN (SELECT unnest(?::VARCHAR[]))
              AND origin IN ('krx_api', 'krx_export')
        """, [scope, list(tickers)]).fetchall()
    roster = {day: {} for day in snapshots}
    for day, ticker, isin in members:
        roster[day][ticker] = isin
    return roster, snapshots

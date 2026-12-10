"""Record contemporaneous Phase 2 pilot observations in a private SQLite log."""

import argparse
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3

from dotenv import load_dotenv

from audit_krx_daily import ROUTES, daily_trades
from krx_alpha.historical_universe import KRX_HOST
from krx_alpha.ingestion.common import CollectorError, Pace, Transport, private_root, require_env
from krx_alpha.ingestion.kis_collector import KisCollector
from krx_alpha.ingestion.kiwoom_collector import KiwoomCollector
from krx_alpha.ingestion.quality import SEOUL, check_bars
from krx_alpha.pilot import INSTRUMENTS, KIWOOM_MINUTE_INTERVAL, VERSIONS
from krx_alpha.pilot_storage import canonical_json, digest, prepare_bars
from krx_alpha.strategy.base import Session

ROOT = Path(__file__).resolve().parents[1]
MINUTE_STEP = timedelta(minutes=KIWOOM_MINUTE_INTERVAL)
FIELDS = ('open', 'high', 'low', 'close', 'volume_shares')
DB_NAME = 'pilot-bar-evidence.sqlite3'
SCHEMA = """
CREATE TABLE IF NOT EXISTS response_bodies (
    response_sha256 TEXT PRIMARY KEY, body BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS response_receipts (
    batch_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, subject TEXT NOT NULL,
    trade_date TEXT NOT NULL, received_at TEXT NOT NULL, adapter_version TEXT NOT NULL,
    response_sha256 TEXT NOT NULL REFERENCES response_bodies(response_sha256)
);
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL, ticker TEXT NOT NULL, trade_date TEXT NOT NULL,
    label TEXT NOT NULL, bar_starts_at TEXT NOT NULL, bar_ends_at TEXT NOT NULL,
    source_published_at TEXT, received_at TEXT NOT NULL, checked_at TEXT NOT NULL,
    ingested_at TEXT NOT NULL, available_at TEXT, revision INTEGER NOT NULL,
    status TEXT NOT NULL, adapter_version TEXT NOT NULL, calendar_sha256 TEXT NOT NULL,
    batch_id TEXT NOT NULL REFERENCES response_receipts(batch_id),
    reference_batch_id TEXT REFERENCES response_receipts(batch_id),
    evidence_sha256 TEXT NOT NULL, bar_sha256 TEXT NOT NULL, bar_json TEXT NOT NULL,
    UNIQUE(source, ticker, trade_date, label, batch_id, evidence_sha256)
);
CREATE INDEX IF NOT EXISTS observations_as_of
ON observations(trade_date, source, ticker, label, checked_at, received_at);
"""


@dataclass(frozen=True)
class Receipt:
    source_id: str
    subject: str
    day: date
    received_at: datetime
    body: bytes

    @property
    def response_sha256(self):
        return sha256(self.body).hexdigest()

    @property
    def batch_id(self):
        return digest(canonical_json([self.source_id, self.subject, str(self.day),
                                      stamp(self.received_at), self.response_sha256]))

    @property
    def adapter_version(self):
        return VERSIONS.get(self.source_id, 'krx-openapi-daily-v1')


def utc_now():
    return datetime.now(timezone.utc)


def stamp(instant):
    if instant.utcoffset() is None:
        raise ValueError('timestamps must include a UTC offset')
    return instant.astimezone(timezone.utc).isoformat(timespec='microseconds')


class ObservedTransport(Transport):
    """Archive only chart and dated official bodies. Authentication is never captured."""

    receipts = None
    scope = None

    def request(self, method, url, *, label, **kwargs):
        if self.receipts is not None and not label.endswith(':auth'):
            def receipt(body, received):
                self.receipts.append(Receipt(*self.scope, received, body))

            kwargs['observe_body'] = receipt
        return super().request(method, url, label=label, **kwargs)


def load_session(path, day):
    calendar = json.loads(path.read_text(encoding='utf-8'))
    matches = [row for row in calendar['sessions'] if row['date'] == day.isoformat()]
    if len(matches) != 1 or matches[0]['status'] != 'open':
        raise ValueError('session file must identify one open KRX session for the date')
    opens, closes = (time.fromisoformat(matches[0][key]) for key in ('open', 'close'))
    if opens.tzinfo or closes.tzinfo or datetime.combine(day, closes) - datetime.combine(day, opens) <= timedelta(minutes=10):
        raise ValueError('session times must be ordered KST wall-clock values')
    session = Session(day, datetime.combine(day, opens, SEOUL), datetime.combine(day, closes, SEOUL))
    return session, digest(canonical_json(calendar))


def collect_bars(collector, transport, source, ticker, day):
    transport.receipts = []
    transport.scope = (source, ticker, day)
    try:
        if source == 'kis':
            result = collector.daily(ticker, day, day)
        else:
            result = collector.minutes(ticker, KIWOOM_MINUTE_INTERVAL, max_pages=1, as_of=day)
        receipt, = transport.receipts
        received_at = receipt.received_at
    finally:
        transport.receipts = None

    bars = [row for row in result['bars'] if row['timestamp'][:10] == str(day)]
    quality, clean = check_bars(bars)
    if not clean or quality['issues']:
        raise CollectorError('empty_or_invalid_pilot_bars')
    return prepare_bars(source, ticker, day, day, clean), received_at, receipt


def official_market(transport, market, session):
    key, = require_env('KRX_API_KEY')
    transport.receipts = []
    transport.scope = ('krx', market, session.day)
    try:
        payload, _ = transport.request(
            'GET', f'{KRX_HOST}/svc/apis/sto/{ROUTES[market]}', label=f'krx:pilot:{market}',
            params={'basDd': session.day.strftime('%Y%m%d')}, headers={'AUTH_KEY': key})
        receipt, = transport.receipts
    finally:
        transport.receipts = None
    if receipt.received_at < session.closes:
        raise CollectorError('krx_daily_before_close')
    return daily_trades(payload, session.day), receipt


def make_observations(source, bars, session, received, official, now=utc_now):
    """Return accepted and withheld rows, with no inference from a historical fetch."""
    if received.utcoffset() is None or received.astimezone(SEOUL).date() != session.day:
        raise ValueError('broker observations must be received on the target KRX date')
    minute_starts = {datetime.fromisoformat(bar['bar_label_utc']) for bar in bars if bar['bar_label_utc']}
    continuous_end = session.closes - timedelta(minutes=10)
    latest_regular = max((start for start in minute_starts
                          if session.opens <= start < continuous_end and start <= received
                          and not (start - session.opens) % MINUTE_STEP), default=session.opens)
    closing_print_seen = session.closes in minute_starts and received >= session.closes
    checked = now()
    if checked < received:
        raise ValueError('verification time must follow receipt')
    for bar in bars:
        if source == 'kis':
            ends = session.closes
            prices = tuple(bar[field] for field in FIELDS[:-1])
            match = official == (bar['volume_shares'], prices)
            status = ('observed' if received >= ends and match else
                      'awaiting_krx' if official is None or received < ends else 'krx_mismatch')
        else:
            start = datetime.fromisoformat(bar['bar_label_utc'])
            ends = start + MINUTE_STEP
            if start < session.opens or ends > continuous_end or (start - session.opens) % MINUTE_STEP:
                continue
            status = ('observed' if received >= ends and (ends <= latest_regular or closing_print_seen)
                      else 'awaiting_close_evidence')
        yield (bar, stamp(ends), stamp(received), stamp(checked),
               stamp(checked) if status == 'observed' else None, status)


def archive_receipt(db, receipt):
    db.execute('INSERT OR IGNORE INTO response_bodies VALUES (?, ?)',
               [receipt.response_sha256, receipt.body])
    db.execute('INSERT OR IGNORE INTO response_receipts VALUES (?, ?, ?, ?, ?, ?, ?)',
               [receipt.batch_id, receipt.source_id, receipt.subject, str(receipt.day),
                stamp(receipt.received_at), receipt.adapter_version, receipt.response_sha256])


def record(db, source, ticker, rows, session, calendar_sha, receipt, reference=None, now=utc_now):
    rows = list(rows)
    if receipt.source_id != source or receipt.subject != ticker or receipt.day != session.day:
        raise ValueError('broker receipt does not match the observation')
    if reference is not None and (reference.source_id != 'krx'
                                  or reference.subject != INSTRUMENTS[ticker][1]
                                  or reference.day != session.day):
        raise ValueError('official receipt does not match the observation')
    reference_id = reference.batch_id if reference else None
    evidence = digest(canonical_json([calendar_sha, receipt.batch_id, reference_id]))
    with db:
        archive_receipt(db, receipt)
        if reference:
            archive_receipt(db, reference)
        for bar, ends, received, checked, available, status in rows:
            if received != stamp(receipt.received_at):
                raise ValueError('bar receipt time does not match the archived response')
            ingested = stamp(now())
            if ingested < checked:
                raise ValueError('ingestion must follow verification')
            if available is not None and source == 'kis' and (
                    reference is None or stamp(reference.received_at) > checked):
                raise ValueError('verified daily bar requires an already received official response')
            previous = db.execute("""
                SELECT revision, bar_sha256, received_at FROM observations
                WHERE source=? AND ticker=? AND trade_date=? AND label=?
                ORDER BY received_at DESC, id DESC LIMIT 1
            """, [source, ticker, bar['trade_date'], bar['source_label']]).fetchone()
            if previous and received < previous[2]:
                raise ValueError('out-of-order broker receipt')
            revision = previous[0] + (previous[1] != bar['bar_sha256']) if previous else 1
            starts = bar['bar_label_utc'] or session.opens.isoformat()
            db.execute("""
                INSERT OR IGNORE INTO observations
                (source, ticker, trade_date, label, bar_starts_at, bar_ends_at, source_published_at,
                 received_at, checked_at, ingested_at, available_at, revision,
                 status, adapter_version, calendar_sha256, batch_id, reference_batch_id,
                 evidence_sha256, bar_sha256, bar_json)
                VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [source, ticker, bar['trade_date'], bar['source_label'], stamp(datetime.fromisoformat(starts)), ends,
                  received, checked, ingested, ingested if available is not None else None, revision,
                  status, receipt.adapter_version, calendar_sha, receipt.batch_id, reference_id,
                  evidence, bar['bar_sha256'], canonical_json(bar)])


def as_of(db, day, cutoff):
    return [dict(row) for row in db.execute("""
        SELECT v.source AS source_id, v.ticker, v.label, v.bar_starts_at, v.bar_ends_at,
               v.source_published_at, v.received_at, v.checked_at, v.ingested_at, v.available_at,
               v.revision, v.status, v.evidence_sha256, v.bar_sha256, v.batch_id, r.response_sha256
        FROM (
          SELECT *, row_number() OVER (
            PARTITION BY source, ticker, trade_date, label ORDER BY received_at DESC, ingested_at DESC, id DESC
          ) AS seq FROM observations WHERE trade_date = ? AND ingested_at <= ?
        ) v JOIN response_receipts r USING (batch_id)
        WHERE v.seq = 1 ORDER BY v.source, v.ticker, v.label
    """, (str(day), stamp(cutoff)))]


def collect(db, session, session_sha):
    errors, official = {}, {}
    transport = ObservedTransport(Pace(1.1, 2), 15)
    if utc_now() >= session.closes:
        for market in ROUTES:
            try:
                official[market] = official_market(transport, market, session)
            except CollectorError as error:
                errors[f'krx:{market}'] = error.code
    for source, adapter in (('kis', KisCollector), ('kiwoom', KiwoomCollector)):
        try:
            collector = adapter(transport, 'live')
        except CollectorError as error:
            errors[source] = error.code
            continue
        for ticker, (_, market) in INSTRUMENTS.items():
            try:
                bars, received, receipt = collect_bars(collector, transport, source, ticker, session.day)
                market_rows, market_receipt = official.get(market, ({}, None))
                reference = market_rows.get(ticker) if source == 'kis' else None
                rows = make_observations(source, bars, session, received, reference, now=utc_now)
                record(db, source, ticker, rows, session, session_sha, receipt,
                       market_receipt if source == 'kis' else None, now=utc_now)
            except CollectorError as error:
                errors[f'{source}:{ticker}'] = error.code
            except (ValueError, KeyError, TypeError):
                errors[f'{source}:{ticker}'] = 'invalid_observation'
    return errors


def verify_pending(db, session, session_sha):
    rows = db.execute("""
        SELECT o.*, receipt.response_sha256, body FROM (
            SELECT *, row_number() OVER (
                PARTITION BY ticker ORDER BY received_at DESC, ingested_at DESC, id DESC
            ) AS seq FROM observations WHERE source='kis' AND trade_date=?
        ) o JOIN response_receipts receipt USING (batch_id)
        JOIN response_bodies USING (response_sha256)
        WHERE o.seq=1 AND o.status IN ('awaiting_krx', 'krx_mismatch') AND o.received_at >= o.bar_ends_at
        ORDER BY o.ticker
    """, [str(session.day)]).fetchall()
    transport = ObservedTransport(Pace(1.1, 2), 15)
    markets, errors = {}, {}
    for market in sorted({INSTRUMENTS[row['ticker']][1] for row in rows}):
        try:
            markets[market] = official_market(transport, market, session)
        except CollectorError as error:
            errors[f'krx:{market}'] = error.code
    for row in rows:
        ticker = row['ticker']
        market = INSTRUMENTS[ticker][1]
        if market not in markets:
            continue
        official, reference = markets[market]
        received = datetime.fromisoformat(row['received_at'])
        receipt = Receipt('kis', ticker, session.day, received, row['body'])
        if receipt.batch_id != row['batch_id'] or receipt.response_sha256 != row['response_sha256']:
            raise ValueError('archived KIS receipt does not match its identity')
        bar = json.loads(row['bar_json'])
        observations = make_observations('kis', [bar], session, received, official.get(ticker), now=utc_now)
        record(db, 'kis', ticker, observations, session, session_sha, receipt, reference, now=utc_now)
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date', required=True, type=date.fromisoformat)
    parser.add_argument('--private-dir', required=True, type=Path)
    parser.add_argument('--session-file', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--collect', action='store_true')
    mode.add_argument('--verify-pending', action='store_true', help='Only recheck official KRX data for archived daily bars')
    mode.add_argument('--as-of', type=datetime.fromisoformat)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        path = private_root(args.private_dir, ROOT) / DB_NAME
        if path.is_symlink():
            raise ValueError('private observation database must not be a symlink')
        if args.collect or args.verify_pending:
            if args.session_file is None or (args.collect and args.date != datetime.now(SEOUL).date()):
                raise ValueError('a session file is required and broker collection must target today in Asia/Seoul')
            if args.verify_pending and not path.is_file():
                raise ValueError('no archived pilot observations are available for verification')
            session, session_sha = load_session(args.session_file, args.date)
            if utc_now() < (session.closes if args.verify_pending else session.opens):
                raise ValueError('the required KRX session boundary has not been reached')
            load_dotenv(ROOT / '.env', interpolate=False)
            with sqlite3.connect(path) as db:
                db.row_factory = sqlite3.Row
                db.execute('PRAGMA foreign_keys=ON')
                db.executescript(SCHEMA)
                operation = verify_pending if args.verify_pending else collect
                errors = operation(db, session, session_sha)
                observations = as_of(db, args.date, utc_now())
        else:
            with sqlite3.connect(f'{path.as_uri()}?mode=ro', uri=True) as db:
                db.row_factory = sqlite3.Row
                observations = as_of(db, args.date, args.as_of)
                errors = {}
        print(json.dumps({'date': str(args.date), 'errors': errors, 'observations': observations},
                         ensure_ascii=False, indent=2))
        return bool(errors)
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(2, f'Observation unavailable: {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())

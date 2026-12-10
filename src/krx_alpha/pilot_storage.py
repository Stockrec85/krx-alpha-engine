"""Versioned private DuckDB storage for Phase 2 market-data batches."""

import hashlib
import json
from datetime import datetime, timezone

from .ingestion.common import CollectorError
from .ingestion.quality import SEOUL
from .pilot import INSTRUMENTS, KIWOOM_MINUTE_INTERVAL, VERSIONS

# Verified exceptions only. Unlisted dates retain their provider session label.
EXCEPTIONS = (
    ('2026-01-02', '10:00:00', '15:30:00',
     'https://securities.koreainvestment.com/main/customer/notice/Notice.jsp?cmd=TF04ga000002&num=45922'),
    ('2026-11-19', '10:00:00', '16:30:00',
     'https://kind.krx.co.kr/external/2026/11/05/000141/20261105000216/99303.htm'),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS instruments (
    ticker VARCHAR PRIMARY KEY,
    name VARCHAR NOT NULL,
    market VARCHAR NOT NULL
);
CREATE TABLE IF NOT EXISTS sources (
    source_id VARCHAR PRIMARY KEY,
    adapter_version VARCHAR NOT NULL,
    interval_minutes SMALLINT NOT NULL,
    venue VARCHAR NOT NULL DEFAULT 'KRX',
    price_basis VARCHAR NOT NULL DEFAULT 'raw'
);
CREATE TABLE IF NOT EXISTS session_exceptions (
    trade_date DATE PRIMARY KEY,
    open_local TIME NOT NULL,
    close_local TIME NOT NULL,
    evidence_url VARCHAR NOT NULL
);
CREATE TABLE IF NOT EXISTS ingest_batches (
    batch_id VARCHAR PRIMARY KEY,
    source_id VARCHAR NOT NULL REFERENCES sources(source_id),
    ticker VARCHAR NOT NULL REFERENCES instruments(ticker),
    requested_from DATE NOT NULL,
    requested_to DATE NOT NULL,
    adapter_version VARCHAR NOT NULL,
    retrieved_at TIMESTAMPTZ NOT NULL,
    payload_sha256 VARCHAR NOT NULL,
    observed_rows INTEGER NOT NULL,
    pages INTEGER NOT NULL,
    pagination_stop VARCHAR
);
CREATE TABLE IF NOT EXISTS ingest_attempts (
    run_id UUID NOT NULL,
    source_id VARCHAR NOT NULL REFERENCES sources(source_id),
    ticker VARCHAR NOT NULL REFERENCES instruments(ticker),
    requested_from DATE NOT NULL,
    requested_to DATE NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    outcome VARCHAR NOT NULL,
    error_code VARCHAR,
    cached BOOLEAN,
    batch_id VARCHAR REFERENCES ingest_batches(batch_id),
    inserted_revisions INTEGER,
    PRIMARY KEY (run_id, source_id, ticker, requested_from, requested_to)
);
CREATE TABLE IF NOT EXISTS price_bars (
    source_id VARCHAR NOT NULL REFERENCES sources(source_id),
    ticker VARCHAR NOT NULL REFERENCES instruments(ticker),
    trade_date DATE NOT NULL,
    source_label VARCHAR NOT NULL,
    revision INTEGER NOT NULL,
    bar_label_utc TIMESTAMPTZ,
    retrieved_at TIMESTAMPTZ NOT NULL,
    available_at TIMESTAMPTZ,
    open BIGINT NOT NULL,
    high BIGINT NOT NULL,
    low BIGINT NOT NULL,
    close BIGINT NOT NULL,
    volume_shares BIGINT NOT NULL CHECK (volume_shares >= 0),
    turnover_krw BIGINT CHECK (turnover_krw >= 0),
    bar_sha256 VARCHAR NOT NULL,
    batch_id VARCHAR NOT NULL REFERENCES ingest_batches(batch_id),
    CHECK (low > 0 AND low <= least(open, close) AND greatest(open, close) <= high),
    PRIMARY KEY (source_id, ticker, trade_date, source_label, revision)
);
CREATE OR REPLACE VIEW current_price_bars AS
SELECT b.*, s.venue, s.price_basis, s.interval_minutes,
       CASE WHEN b.bar_label_utc IS NULL THEN 'daily'
            WHEN e.trade_date IS NULL THEN 'provider_regular'
            WHEN b.source_label::TIME = e.close_local THEN 'closing_auction'
            WHEN b.source_label::TIME >= e.open_local
                 AND b.source_label::TIME < e.close_local - INTERVAL '10 minutes'
                THEN 'continuous'
            ELSE 'exception_session_other'
       END AS session_segment,
       e.open_local, e.close_local
FROM price_bars b
JOIN sources s USING (source_id)
LEFT JOIN session_exceptions e USING (trade_date)
QUALIFY row_number() OVER (
    PARTITION BY b.source_id, b.ticker, b.trade_date, b.source_label
    ORDER BY b.retrieved_at DESC, b.revision DESC
) = 1;
CREATE OR REPLACE VIEW daily_source_coverage AS
SELECT ticker, trade_date,
       count(*) FILTER (source_id = 'kis') AS kis_daily_rows,
       count(*) FILTER (source_id = 'kiwoom') AS kiwoom_five_rows
FROM current_price_bars
GROUP BY ticker, trade_date;
"""

BAR_SHAPE = """[{
    "trade_date":"DATE", "source_label":"VARCHAR", "bar_label_utc":"TIMESTAMPTZ",
    "open":"BIGINT", "high":"BIGINT", "low":"BIGINT", "close":"BIGINT",
    "volume_shares":"BIGINT", "turnover_krw":"BIGINT", "bar_sha256":"VARCHAR"
}]"""

INSERT_REVISIONS = """
INSERT INTO price_bars (
    source_id, ticker, trade_date, source_label, revision, bar_label_utc, retrieved_at,
    open, high, low, close, volume_shares, turnover_krw, bar_sha256, batch_id
)
WITH incoming AS (
    SELECT unnest(from_json(?, ?), recursive := true)
),
last_received AS (
    SELECT trade_date, source_label, bar_sha256,
           max(revision) OVER (PARTITION BY trade_date, source_label) AS last_revision
    FROM price_bars
    WHERE source_id = ? AND ticker = ?
    QUALIFY row_number() OVER (PARTITION BY trade_date, source_label
                              ORDER BY retrieved_at DESC, revision DESC) = 1
)
SELECT ?, ?, i.trade_date, i.source_label, coalesce(p.last_revision, 0) + 1,
       i.bar_label_utc, ?, i.open, i.high, i.low, i.close, i.volume_shares,
       i.turnover_krw, i.bar_sha256, ?
FROM incoming i
LEFT JOIN last_received p USING (trade_date, source_label)
WHERE i.bar_sha256 IS DISTINCT FROM p.bar_sha256
"""


def canonical_json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(data):
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def prepare_bars(source, ticker, first, last, bars):
    result = []
    interval = 1440 if source == 'kis' else KIWOOM_MINUTE_INTERVAL
    fields = ('open', 'high', 'low', 'close', 'volume_shares', 'turnover_krw')
    for row in bars:
        if (row['ticker'], row['venue'], row['price_basis'], row['interval_minutes']) != (
                ticker, 'KRX', 'raw', interval):
            raise CollectorError('unexpected_price_basis_or_source')
        stamp = row['timestamp']
        if interval == 1440:
            day, label, bar_label_utc = stamp, 'daily', None
        else:
            dt = datetime.fromisoformat(stamp)
            if dt.utcoffset() is None or row['timestamp_basis'] != 'start':
                raise CollectorError('unverified_intraday_timestamp')
            local = dt.astimezone(SEOUL)
            if local.second or local.microsecond or local.minute % interval:
                raise CollectorError('unaligned_intraday_timestamp')
            day, label = local.date().isoformat(), local.time().isoformat()
            bar_label_utc = local.astimezone(timezone.utc).isoformat()
        if not str(first) <= day <= str(last):
            raise CollectorError('price_outside_batch_dates')
        bar = {'trade_date': day, 'source_label': label, 'bar_label_utc': bar_label_utc,
               **{field: row[field] for field in fields}}
        result.append({**bar, 'bar_sha256': digest(canonical_json(bar))})
    if not result:
        raise CollectorError('empty_price_batch')
    if len({(r['trade_date'], r['source_label']) for r in result}) != len(result):
        raise CollectorError('duplicate_price_key')
    return sorted(result, key=lambda row: (row['trade_date'], row['source_label']))


def initialize(db, instruments=INSTRUMENTS):
    db.execute(SCHEMA)
    if instruments:
        db.executemany('INSERT INTO instruments VALUES (?, ?, ?) ON CONFLICT DO NOTHING',
                       [(ticker, *details) for ticker, details in instruments.items()])
    db.executemany(
        'INSERT INTO sources (source_id, adapter_version, interval_minutes) VALUES (?, ?, ?) '
        'ON CONFLICT (source_id) DO UPDATE SET adapter_version = excluded.adapter_version',
        [(source, version, 1440 if source == 'kis' else KIWOOM_MINUTE_INTERVAL) for source, version in VERSIONS.items()])
    db.executemany('INSERT INTO session_exceptions VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING', EXCEPTIONS)


def start_attempt(db, attempt):
    db.execute("""
        INSERT INTO ingest_attempts
            (run_id, source_id, ticker, requested_from, requested_to, outcome)
        VALUES (?, ?, ?, ?, ?, 'running')
    """, attempt)


def fail_attempt(db, attempt, code):
    db.execute("""
        UPDATE ingest_attempts SET outcome = 'failed', error_code = ?, finished_at = now()
        WHERE (run_id, source_id, ticker, requested_from, requested_to) = (?, ?, ?, ?, ?)
    """, [code, *attempt])


def store_batch(db, attempt, result, retrieved_at, cached):
    _, source, ticker, first, last = attempt
    rows = prepare_bars(source, ticker, first, last, result['bars'])
    payload = canonical_json(rows)
    payload_hash = digest(payload)
    batch_id = digest(canonical_json([source, ticker, str(first), str(last), VERSIONS[source],
                                      retrieved_at, payload_hash]))
    db.begin()
    try:
        new_batch = db.execute("""
            INSERT INTO ingest_batches VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT DO NOTHING RETURNING batch_id
        """, [batch_id, source, ticker, first, last, VERSIONS[source], retrieved_at, payload_hash,
              len(rows), len(result['page_sizes']), result.get('pagination_stop')]).fetchone()
        inserted = 0
        if new_batch:
            inserted, = db.execute(
                INSERT_REVISIONS,
                [payload, BAR_SHAPE, source, ticker, source, ticker, retrieved_at, batch_id],
            ).fetchone()
        db.execute("""
            UPDATE ingest_attempts
            SET outcome = ?, cached = ?, batch_id = ?, inserted_revisions = ?, finished_at = now()
            WHERE (run_id, source_id, ticker, requested_from, requested_to) = (?, ?, ?, ?, ?)
        """, ['loaded' if new_batch else 'replayed', cached, batch_id, inserted, *attempt])
        db.commit()
    except (Exception, KeyboardInterrupt):
        db.rollback()
        raise
    return inserted

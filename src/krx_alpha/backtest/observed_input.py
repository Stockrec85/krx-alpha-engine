"""Freeze contemporaneously verified pilot bars for a private offline replay."""

from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
import re
import sqlite3

import duckdb

from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.pilot import INSTRUMENTS, KIWOOM_MINUTE_INTERVAL, VERSIONS
from krx_alpha.pilot_storage import canonical_json, digest
from krx_alpha.strategy.base import Bar, Session

FORMAT = 'pilot4-observations-v2'
POLICY = 'verified_revision_timeline'
MINUTE_STEP = timedelta(minutes=KIWOOM_MINUTE_INTERVAL)
HASH = re.compile(r'[0-9a-f]{64}')


def utc_stamp(instant):
    if instant.utcoffset() is None:
        raise ValueError('observation times must include a UTC offset')
    return instant.astimezone(timezone.utc).isoformat(timespec='microseconds')


def read_calendar(path, first, last, cutoff):
    calendar = json.loads(path.read_text(encoding='utf-8'))
    if first > last or not isinstance(calendar.get('basis'), str) or not calendar['basis'].strip():
        raise ValueError('provide an ordered date range and a documented calendar basis')
    by_date = {}
    for row in calendar['sessions']:
        day = date.fromisoformat(row['date'])
        if day in by_date:
            raise ValueError('duplicate session calendar date')
        by_date[day] = row
    sessions = []
    day = first
    while day <= last:
        row = by_date.get(day)
        if row is None and day.weekday() < 5:
            raise ValueError(f'missing session or closure for {day}')
        if row is not None:
            if row['status'] == 'open':
                opens, closes = (time.fromisoformat(row[key]) for key in ('open', 'close'))
                if opens.tzinfo is not None or closes.tzinfo is not None:
                    raise ValueError(f'calendar clocks must be local KST for {day}')
                session = Session(day, datetime.combine(day, opens, SEOUL), datetime.combine(day, closes, SEOUL))
                if not session.opens + timedelta(minutes=10) + MINUTE_STEP < session.closes <= cutoff:
                    raise ValueError(f'invalid or not-yet-completed session for {day}')
                sessions.append(session)
            elif row['status'] != 'closed':
                raise ValueError(f'invalid session status for {day}')
        day += timedelta(days=1)
    if not sessions:
        raise ValueError('no complete open sessions in the requested date range')
    return sessions, digest(canonical_json(calendar))


def read_official_rosters(path, sessions, cutoff):
    with duckdb.connect(str(path), read_only=True) as db:
        days = [session.day for session in sessions]
        receipts = db.execute("""
            SELECT s.trade_date, s.snapshot_id, r.received_at
            FROM universe_snapshots s JOIN universe_receipts r USING (snapshot_id)
            WHERE s.trade_date IN (SELECT unnest(?::DATE[]))
              AND r.received_at <= ? AND s.origin IN ('krx_api', 'krx_export')
              AND s.kospi_rows > 0 AND s.kosdaq_rows > 0
            QUALIFY row_number() OVER (
                PARTITION BY s.trade_date ORDER BY r.received_at DESC, s.snapshot_id DESC
            ) = 1
        """, [days, cutoff]).fetchall()
        if len(receipts) != len(sessions):
            raise ValueError('official roster is missing for one or more sessions as of cutoff')
        members = {snapshot_id: {} for _, snapshot_id, _ in receipts}
        for snapshot_id, ticker, isin in db.execute("""
            SELECT snapshot_id, ticker, isin FROM universe_members
            WHERE snapshot_id IN (SELECT unnest(?::VARCHAR[]))
              AND ticker IN (SELECT unnest(?::VARCHAR[]))
        """, [list(members), list(INSTRUMENTS)]).fetchall():
            members[snapshot_id][ticker] = isin
    return {str(day): {'snapshot_id': snapshot_id, 'received_at': utc_stamp(received),
                       'members': members[snapshot_id]}
            for day, snapshot_id, received in receipts}


def decode_bar(row, session, cutoff):
    day, source = session.day, row['source']
    if source not in VERSIONS or row['adapter_version'] != VERSIONS[source]:
        raise ValueError('unexpected observation source or adapter version')
    bar = row['bar']
    fingerprint = row['bar_sha256']
    if (bar['bar_sha256'] != fingerprint or
            digest(canonical_json({key: value for key, value in bar.items() if key != 'bar_sha256'})) != fingerprint or
            not HASH.fullmatch(row['evidence_sha256'])):
        raise ValueError('observation hash does not match the stored bar')
    if bar['trade_date'] != str(day) or row['trade_date'] != str(day) or bar['source_label'] != row['label']:
        raise ValueError('observation payload does not match its date or label')

    ends, received, checked, ingested, available = (datetime.fromisoformat(row[key]) for key in
        ('bar_ends_at', 'received_at', 'checked_at', 'ingested_at', 'available_at'))
    for instant in (ends, received, checked, ingested, available):
        utc_stamp(instant)
    if not ends <= received <= checked <= ingested == available <= cutoff:
        raise ValueError('observation clock order violates cutoff or bar completion')
    if received.astimezone(SEOUL).date() != day:
        raise ValueError('observation does not have a same-day broker receipt')
    if row['source_published_at'] is not None:
        published = datetime.fromisoformat(row['source_published_at'])
        utc_stamp(published)
        if not ends <= published <= received:
            raise ValueError('verified publication time is outside the receipt bounds')
    if type(row['revision']) is not int or row['revision'] < 1:
        raise ValueError('invalid observation revision')
    if source == 'kis':
        if row['label'] != 'daily' or bar['bar_label_utc'] is not None or ends != session.closes:
            raise ValueError('daily observation does not match the verified session')
        opens = session.opens
    else:
        source_open = datetime.fromisoformat(bar['bar_label_utc'])
        utc_stamp(source_open)
        opens = source_open.astimezone(SEOUL)
        if (opens.time().isoformat() != row['label'] or opens < session.opens
                or (opens - session.opens) % MINUTE_STEP or ends != opens + MINUTE_STEP
                or ends > session.closes - timedelta(minutes=10)):
            raise ValueError('minute observation does not match the five-minute KRX grid')
    prices = tuple(bar[name] for name in ('open', 'high', 'low', 'close', 'volume_shares'))
    if any(type(value) is not int for value in prices):
        raise ValueError('observation OHLCV must use integers')
    open_, high, low, close, volume = prices
    if not 0 < low <= min(open_, close) <= max(open_, close) <= high or volume < 0:
        raise ValueError('invalid observation OHLCV')
    if opens != datetime.fromisoformat(row['bar_starts_at']):
        raise ValueError('stored opening clock does not match the session or bar label')
    return Bar(row['ticker'], day, opens, ends, available, *prices, revision=row['revision'])


def verified_receipt(db, batch_id, cache):
    if batch_id not in cache:
        row = db.execute("""
            SELECT source_id, subject, trade_date, received_at, response_sha256, body
            FROM response_receipts JOIN response_bodies USING (response_sha256) WHERE batch_id=?
        """, [batch_id]).fetchone()
        if row is None or sha256(row['body']).hexdigest() != row['response_sha256']:
            raise ValueError('missing or corrupted archived response')
        source, subject, day, received, response_sha, _ = row
        if digest(canonical_json([source, subject, day, received, response_sha])) != batch_id:
            raise ValueError('receipt identity does not match its evidence')
        cache[batch_id] = (source, subject, day, received, response_sha)
    return cache[batch_id]


def freeze_observations(path, sessions, cutoff):
    dates = {str(session.day): session for session in sessions}
    selected, rejected, receipts = {}, Counter(), {}
    with sqlite3.connect(f'{path.as_uri()}?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT source, ticker, trade_date, label, bar_starts_at, bar_ends_at, source_published_at,
                   received_at, checked_at, ingested_at, available_at, revision, status, adapter_version,
                   calendar_sha256, batch_id, reference_batch_id, evidence_sha256, bar_sha256, bar_json
            FROM observations
            WHERE trade_date BETWEEN ? AND ? AND ingested_at <= ?
            ORDER BY available_at, received_at, evidence_sha256, bar_sha256
        """, (str(sessions[0].day), str(sessions[-1].day), utc_stamp(cutoff)))
        for raw in rows:
            row = dict(raw)
            ticker, source, day = row['ticker'], row['source'], row['trade_date']
            if ticker not in INSTRUMENTS or source not in VERSIONS or day not in dates:
                raise ValueError('observation appears outside the pilot or on a closed session')
            if row.pop('status') != 'observed' or row['available_at'] is None:
                rejected[source] += 1
                continue
            broker = verified_receipt(db, row['batch_id'], receipts)
            if broker[:4] != (source, ticker, day, row['received_at']):
                raise ValueError('broker receipt does not match the bar')
            row['response_sha256'] = broker[4]
            reference = row['reference_batch_id']
            if source == 'kis':
                if not reference:
                    raise ValueError('verified daily bar is missing its official response')
                official = verified_receipt(db, reference, receipts)
                if official[:3] != ('krx', INSTRUMENTS[ticker][1], day) or official[3] > row['checked_at']:
                    raise ValueError('official receipt does not match the daily bar')
                row['reference_response_sha256'] = official[4]
            evidence = digest(canonical_json([row['calendar_sha256'], row['batch_id'], reference]))
            if evidence != row['evidence_sha256']:
                raise ValueError('bar evidence fingerprint does not match archived receipts')
            row['bar'] = json.loads(row.pop('bar_json'))
            decode_bar(row, dates[day], cutoff)
            key = (source, day, ticker, row['label'], row['revision'])
            earlier = selected.setdefault(key, row)
            if earlier['bar_sha256'] != row['bar_sha256']:
                raise ValueError('conflicting prices for one verified revision')
    revision_keys = Counter(key[:-1] for key in selected)
    return [selected[key] for key in sorted(selected)], {
        'unconfirmed_observations': dict(rejected),
        'bars_with_verified_revisions': sum(count > 1 for count in revision_keys.values()),
    }


def create_input(observations_db, calendar, universe_db, first, last, cutoff):
    for path in (observations_db, calendar, universe_db):
        if path.is_symlink() or not path.is_file():
            raise ValueError('input must be an existing regular file')
    utc_stamp(cutoff)
    sessions, calendar_sha = read_calendar(calendar, first, last, cutoff)
    rosters = read_official_rosters(universe_db, sessions, cutoff)
    bars, coverage = freeze_observations(observations_db.resolve(), sessions, cutoff)
    payload = {
        'format': FORMAT,
        'scope': {'from': str(first), 'to': str(last), 'tickers': sorted(INSTRUMENTS),
                  'cutoff': utc_stamp(cutoff), 'calendar_sha256': calendar_sha, 'version_policy': POLICY},
        'sessions': [{'day': str(session.day), 'opens': session.opens.isoformat(), 'closes': session.closes.isoformat()}
                     for session in sessions],
        'rosters': rosters, 'bars': bars, 'coverage': coverage,
    }
    return {**payload, 'input_sha256': digest(canonical_json(payload))}


def read_input(path, cadence):
    if path.is_symlink() or not path.is_file():
        raise ValueError('replay input must be an existing regular file')
    payload = json.loads(path.read_text(encoding='utf-8'))
    expected = payload.pop('input_sha256')
    if payload['format'] != FORMAT or digest(canonical_json(payload)) != expected:
        raise ValueError('replay input hash or format does not match')
    scope = payload['scope']
    cutoff = datetime.fromisoformat(scope['cutoff'])
    if scope['tickers'] != sorted(INSTRUMENTS) or scope['version_policy'] != POLICY:
        raise ValueError('unexpected replay universe or observation version policy')
    sessions = tuple(Session(date.fromisoformat(row['day']), datetime.fromisoformat(row['opens']),
                             datetime.fromisoformat(row['closes'])) for row in payload['sessions'])
    if not sessions:
        raise ValueError('no sessions in replay input')
    by_day = {str(session.day): session for session in sessions}
    rosters = payload['rosters']
    if set(rosters) != set(by_day):
        raise ValueError('replay roster does not cover the calendar')
    roster, snapshots = {}, {}
    for day, item in rosters.items():
        if not HASH.fullmatch(item['snapshot_id']) or datetime.fromisoformat(item['received_at']) > cutoff:
            raise ValueError('invalid official roster evidence or cutoff')
        roster[by_day[day].day] = item['members']
        snapshots[by_day[day].day] = item['snapshot_id']
    source = 'kis' if cadence == 'swing' else 'kiwoom'
    bars, seen = {ticker: [] for ticker in INSTRUMENTS}, set()
    for row in payload['bars']:
        key = (row['source'], row['ticker'], row['trade_date'], row['label'], row['revision'])
        if key in seen or row['ticker'] not in bars:
            raise ValueError('duplicate or out-of-scope observation')
        seen.add(key)
        bar = decode_bar(row, by_day[row['trade_date']], cutoff)
        if row['source'] == source:
            bars[bar.ticker].append(bar)
    return {**payload, 'input_sha256': expected}, sessions, bars, roster, snapshots

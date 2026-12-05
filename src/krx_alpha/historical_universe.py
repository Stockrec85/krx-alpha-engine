"""KRX market membership snapshots and independently sourced boundary checks."""

import re
from collections import Counter
from datetime import date

from .ingestion.common import CollectorError, records
from .pilot_storage import canonical_json, digest

MARKETS = {'KOSPI': 'stk_isu_base_info', 'KOSDAQ': 'ksq_isu_base_info'}
MARKET_NAMES = {
    'KOSPI': {'KOSPI', '유가증권', '유가증권시장'},
    'KOSDAQ': {'KOSDAQ', '코스닥', '코스닥시장'},
}
KRX_HOST = 'https://data-dbg.krx.co.kr'

# These are published boundary facts, independent of any imported daily master.
EVIDENCE = {
    'celltrion_transfer': ('068270', '셀트리온', '2018-02-09', 'KOSDAQ', 'KOSPI',
                            'https://kind.krx.co.kr/external/2018/03/08/001664/20180308003114/00591.htm'),
    'futurechem_transfer': ('220100', '퓨쳐켐', '2016-12-01', 'KONEX', 'KOSDAQ',
                             'https://kind.krx.co.kr/external/2023/03/20/000296/20230320001583/11011.htm'),
    'lg_energy_listing': ('373220', 'LG에너지솔루션', '2022-01-27', None, 'KOSPI',
                          'https://kind.krx.co.kr/external/2022/01/25/000697/20220125001917/68152.htm'),
    'osstem_delisting': ('048260', '오스템임플란트', '2023-08-14', 'KOSDAQ', None,
                         'https://kind.krx.co.kr/external/2023/08/01/000583/20230801001353/70769.htm'),
}
BOUNDARIES = {
    '2016-11-30': ('futurechem_transfer', None),
    '2016-12-01': ('futurechem_transfer', 'KOSDAQ'),
    '2018-02-08': ('celltrion_transfer', 'KOSDAQ'),
    '2018-02-09': ('celltrion_transfer', 'KOSPI'),
    '2022-01-26': ('lg_energy_listing', None),
    '2022-01-27': ('lg_energy_listing', 'KOSPI'),
    '2023-08-11': ('osstem_delisting', 'KOSDAQ'),
    '2023-08-14': ('osstem_delisting', None),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS listing_evidence (
    event_id VARCHAR PRIMARY KEY, ticker VARCHAR NOT NULL, name VARCHAR NOT NULL,
    effective_date DATE NOT NULL, previous_market VARCHAR, next_market VARCHAR,
    evidence_url VARCHAR NOT NULL
);
CREATE TABLE IF NOT EXISTS universe_snapshots (
    snapshot_id VARCHAR PRIMARY KEY, trade_date DATE NOT NULL, received_at TIMESTAMPTZ NOT NULL,
    origin VARCHAR NOT NULL, kospi_rows INTEGER NOT NULL, kosdaq_rows INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS universe_members (
    snapshot_id VARCHAR NOT NULL REFERENCES universe_snapshots(snapshot_id),
    isin VARCHAR NOT NULL, ticker VARCHAR NOT NULL, market VARCHAR NOT NULL, name VARCHAR NOT NULL,
    listing_date DATE NOT NULL, security_group VARCHAR NOT NULL, share_class VARCHAR NOT NULL,
    PRIMARY KEY (snapshot_id, isin), UNIQUE (snapshot_id, ticker)
);
CREATE TABLE IF NOT EXISTS universe_receipts (
    snapshot_id VARCHAR NOT NULL REFERENCES universe_snapshots(snapshot_id),
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_id, received_at)
);
CREATE OR REPLACE VIEW latest_universe_members AS
SELECT s.trade_date, s.received_at, s.origin, m.*, NULL::TIMESTAMPTZ AS available_at
FROM universe_members m JOIN (
    SELECT s.trade_date, r.received_at, s.origin, s.snapshot_id
    FROM universe_snapshots s JOIN universe_receipts r USING (snapshot_id)
    QUALIFY row_number() OVER (PARTITION BY s.trade_date
                               ORDER BY r.received_at DESC, s.snapshot_id DESC) = 1
) s USING (snapshot_id);
"""


def initialize(db):
    db.execute(SCHEMA)
    db.executemany('INSERT INTO listing_evidence VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING',
                   [(event_id, *facts) for event_id, facts in EVIDENCE.items()])


def fetch_market(transport, api_key, day, market):
    payload, _ = transport.request(
        'GET', f'{KRX_HOST}/svc/apis/sto/{MARKETS[market]}',
        label=f'krx:master:{market}', params={'basDd': day.strftime('%Y%m%d')},
        headers={'AUTH_KEY': api_key, 'Accept': 'application/json'},
    )
    return payload


def decode_day(day, markets):
    if set(markets) != MARKETS.keys():
        raise CollectorError('both_markets_required')
    members = []
    for market, payload in markets.items():
        if not isinstance(payload, dict):
            raise CollectorError('invalid_krx_master')
        rows = records(payload, 'OutBlock_1')
        if not rows:
            raise CollectorError('empty_krx_market')
        for row in rows:
            try:
                code, isin = row['ISU_SRT_CD'], row['ISU_CD']
                listed = date.fromisoformat(row['LIST_DD'])
                name, group, kind = (row[k].strip() for k in
                                     ('ISU_ABBRV', 'SECUGRP_NM', 'KIND_STKCERT_TP_NM'))
                if (not re.fullmatch(r'[A-Z0-9]{6}', code) or
                        not re.fullmatch(r'[A-Z]{2}[A-Z0-9]{9}[0-9]', isin) or
                        listed > day or row['MKT_TP_NM'] not in MARKET_NAMES[market] or
                        not all((name, group, kind))):
                    raise ValueError
                if 'BAS_DD' in row and date.fromisoformat(row['BAS_DD']) != day:
                    raise ValueError
            except (KeyError, ValueError, TypeError, AttributeError):
                raise CollectorError('invalid_krx_master_row') from None
            members.append((isin, code, market, name, str(listed), group, kind))
    if len({row[0] for row in members}) != len(members) or len({row[1] for row in members}) != len(members):
        raise CollectorError('duplicate_krx_security')
    boundary = BOUNDARIES.get(str(day))
    if boundary:
        event_id, expected = boundary
        ticker = EVIDENCE[event_id][0]
        observed = next((row[2] for row in members if row[1] == ticker), None)
        if observed != expected:
            raise CollectorError('listing_boundary_mismatch')
    return sorted(members)


def store_day(db, day, markets, received_at, origin):
    members = decode_day(day, markets)
    counts = Counter(row[2] for row in members)
    snapshot_id = digest(canonical_json([str(day), origin, members]))
    db.begin()
    try:
        new = db.execute("""
            INSERT INTO universe_snapshots VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT DO NOTHING RETURNING snapshot_id
        """, [snapshot_id, day, received_at, origin, counts['KOSPI'], counts['KOSDAQ']]).fetchone()
        if new:
            # DuckDB's JSON decoder inserts a whole market pair in one operation.
            db.execute("""
                INSERT INTO universe_members
                SELECT ?, item[1], item[2], item[3], item[4], item[5]::DATE, item[6], item[7]
                FROM (SELECT unnest(from_json(?, '[["VARCHAR"]]')) AS item)
            """, [snapshot_id, canonical_json(members)])
        db.execute('INSERT INTO universe_receipts VALUES (?, ?) ON CONFLICT DO NOTHING',
                   [snapshot_id, received_at])
        db.commit()
    except (Exception, KeyboardInterrupt):
        db.rollback()
        raise
    return {'date': str(day), 'snapshot_id': snapshot_id, 'counts': dict(counts),
            'boundary': BOUNDARIES[str(day)][0] if str(day) in BOUNDARIES else None,
            'replayed': new is None}

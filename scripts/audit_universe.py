"""Record listing evidence and add dated KRX membership snapshots to a private DB."""

import argparse
import json
import os
from datetime import date, datetime
from pathlib import Path

import duckdb
from dotenv import load_dotenv

from krx_alpha.historical_universe import (
    BOUNDARIES, EVIDENCE, MARKETS, decode_day, fetch_market, initialize, store_day,
)
from krx_alpha.ingestion.common import (
    Blocked, Checkpoints, CollectorError, Pace, Transport, now_utc, private_root, require_env,
)
from krx_alpha.ingestion.quality import SEOUL
from krx_alpha.pilot_calendar import pilot_calendar

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    parser.add_argument('--date', action='append', type=date.fromisoformat, default=[])
    parser.add_argument('--landmarks', action='store_true', help='Request eight historical boundary dates')
    parser.add_argument('--pilot-days', action='store_true', help='Request the 248 pilot trading days')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--krx-export-dir', type=Path,
                      help='Official response files named YYYY-MM-DD-KOSPI.json and YYYY-MM-DD-KOSDAQ.json')
    mode.add_argument('--refresh', action='store_true', help='Fetch the requested dates again')
    args = parser.parse_args()
    days = set(args.date)
    if args.landmarks:
        days.update(map(date.fromisoformat, BOUNDARIES))
    if args.pilot_days:
        days.update(day for day, status, *_ in pilot_calendar() if status.startswith('open_'))
    if args.krx_export_dir and not days:
        parser.error('--krx-export-dir requires dates')
    today = datetime.now(SEOUL).date()
    if any(not date(2010, 1, 4) <= day <= today for day in days):
        parser.error('dates must be between 2010-01-04 and today in Asia/Seoul')
    if os.name != 'nt':
        os.umask(0o077)
    load_dotenv(ROOT / '.env', interpolate=False)
    folder = private_root(args.private_dir, ROOT)
    path = folder / 'universe.duckdb'
    checkpoints = folder / 'krx_master_checkpoints'
    if path.is_symlink() or path.with_suffix('.duckdb.wal').is_symlink() or checkpoints.is_symlink():
        parser.error('universe database and checkpoints must stay in the private folder')
    output = {'listing_evidence_count': len(EVIDENCE), 'requested_dates': len(days),
              'snapshots': [], 'errors': []}
    with duckdb.connect(str(path)) as db:
        if os.name != 'nt':
            path.chmod(0o600)
        initialize(db)
        if days and not args.krx_export_dir:
            checkpoints.mkdir(mode=0o700, exist_ok=True)
            with Checkpoints(checkpoints) as cache:
                transport = Transport(Pace(1.1, 2), 15)

                def collect(day):
                    key, = require_env('KRX_API_KEY')
                    payload = {market: fetch_market(transport, key, day, market) for market in MARKETS}
                    decode_day(day, payload)
                    return payload

                for day in sorted(days):
                    try:
                        payload, timestamp, _ = cache.run('krx', 'master-pair-v1', [str(day)],
                                                          lambda: collect(day), refresh=args.refresh)
                        output['snapshots'].append(store_day(db, day, payload, timestamp, 'krx_api'))
                    except CollectorError as error:
                        output['errors'].append({'date': str(day), 'code': error.code})
                        if isinstance(error, Blocked) or error.code in {'http_401', 'http_403', 'http_429'}:
                            break
        elif days:
            for day in sorted(days):
                try:
                    payload = {market: json.loads(
                        (args.krx_export_dir / f'{day}-{market}.json').read_text(encoding='utf-8'))
                        for market in MARKETS}
                    output['snapshots'].append(store_day(db, day, payload, now_utc(), 'krx_export'))
                except (OSError, ValueError):
                    output['errors'].append({'date': str(day), 'code': 'invalid_krx_export_file'})
                except CollectorError as error:
                    output['errors'].append({'date': str(day), 'code': error.code})
        output['verified_master_dates'], = db.execute(
            'SELECT count(DISTINCT trade_date) FROM universe_snapshots').fetchone()
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 2 if output['errors'] else 0


if __name__ == '__main__':
    raise SystemExit(main())

"""Cache official KRX daily trades and compare expansion OHLC and trade volume."""

import argparse
from collections import Counter
from datetime import date
import json
import os
from pathlib import Path

import duckdb
from dotenv import load_dotenv

from ingest_phase2 import ROOT, expansion_cohort, historical_batches
from krx_alpha.historical_universe import KRX_HOST
from krx_alpha.ingestion.common import Checkpoints, CollectorError, Pace, Transport, records, require_env


ROUTES = {'KOSPI': 'stk_bydd_trd', 'KOSDAQ': 'ksq_bydd_trd'}
PRICE_FIELDS = ('TDD_OPNPRC', 'TDD_HGPRC', 'TDD_LWPRC', 'TDD_CLSPRC')


def daily_trades(payload, day):
    rows = records(payload, 'OutBlock_1')
    trades = {}
    for row in rows:
        try:
            ticker = row['ISU_CD']
            volume = int(row['ACC_TRDVOL'].replace(',', ''))
            if date.fromisoformat(row['BAS_DD']) != day or ticker in trades or volume < 0:
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError):
            raise CollectorError('invalid_krx_daily_row') from None
        try:
            prices = tuple(int(row[field].replace(',', '')) for field in PRICE_FIELDS)
        except (ValueError, KeyError, TypeError, AttributeError):
            prices = None
        trades[ticker] = volume, prices
    if not trades:
        raise CollectorError('empty_krx_daily_market')
    return trades


def official_trades(folder, days, wanted, *, collect):
    checkpoint_path = folder / 'krx_daily_checkpoints'
    if checkpoint_path.is_symlink():
        raise ValueError('KRX daily checkpoints must stay in the private folder')
    checkpoint_path.mkdir(mode=0o700, exist_ok=True)
    errors = Counter()
    trades = {}
    completed = 0
    blocked = False
    transport = Transport(Pace(1.1, 2), 15)
    with Checkpoints(checkpoint_path) as cache:
        for day in days:
            markets = {}
            for market, route in ROUTES.items():
                def fetch():
                    if not collect:
                        path = folder / f'{day}-{market}-official-trades.json'
                        if path.is_file():
                            return json.loads(path.read_bytes())
                        raise CollectorError('missing_krx_daily_checkpoint')
                    key, = require_env('KRX_API_KEY')
                    payload, _ = transport.request(
                        'GET', f'{KRX_HOST}/svc/apis/sto/{route}', label=f'krx:daily:{market}',
                        params={'basDd': day.strftime('%Y%m%d')}, headers={'AUTH_KEY': key},
                    )
                    daily_trades(payload, day)
                    return payload

                try:
                    payload, _, _ = cache.run('krx', 'daily-trades-v1', [market, str(day)], fetch)
                    values = daily_trades(payload, day)
                    if markets.keys() & values.keys():
                        raise CollectorError('duplicate_krx_daily_ticker')
                    markets.update(values)
                except CollectorError as error:
                    errors[error.code] += 1
                    blocked = error.code in {'http_401', 'http_403', 'http_429', 'missing_credentials'}
                    break
            else:
                trades.update({(ticker, day): trade for ticker, trade in markets.items() if (ticker, day) in wanted})
                completed += 1
            if blocked:
                break
    return trades, completed, dict(errors)


def compare_trades(database, expected, official):
    volume_results, price_results = {}, {}
    with duckdb.connect(str(database), read_only=True) as db:
        for provider, members in expected.items():
            totals = {(ticker, day): (volume, (open_, high, low, close))
                      for ticker, day, volume, open_, high, low, close in db.execute("""
                SELECT ticker, trade_date, sum(volume_shares), arg_min(open, source_label),
                       max(high), min(low), arg_max(close, source_label) FROM current_price_bars
                WHERE source_id = ? GROUP BY ticker, trade_date
            """, [provider]).fetchall()}
            counts, prices = Counter(), Counter()
            for member in members:
                benchmark = official.get(member)
                observed = totals.get(member)
                if benchmark is None:
                    counts['official_missing'] += 1
                elif observed is None:
                    counts['missing_official_zero' if benchmark[0] == 0 else 'missing_official_positive'] += 1
                else:
                    benchmark_volume, benchmark_prices = benchmark
                    observed_volume, observed_prices = observed
                    counts['equal' if observed_volume == benchmark_volume else
                           'lower' if observed_volume < benchmark_volume else 'higher'] += 1
                    if benchmark_prices is None:
                        prices['official_price_unavailable'] += 1
                    elif observed_prices == benchmark_prices:
                        prices['equal'] += 1
                    else:
                        prices['different_official_zero' if benchmark_volume == 0 else 'different_official_positive'] += 1
            volume_results[provider], price_results[provider] = dict(counts), dict(prices)
    return volume_results, price_results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--date', type=date.fromisoformat)
    parser.add_argument('--collect-only', action='store_true', help='Cache official data without reading the price DB')
    args = parser.parse_args()
    folder = args.private_dir.resolve()
    if folder.is_relative_to(ROOT) or args.plan.resolve().is_relative_to(ROOT):
        parser.error('data and the plan must be outside the Git checkout')
    os.umask(0o077)
    load_dotenv(ROOT / '.env', interpolate=False)
    try:
        if args.date:
            cohort, _, _ = expansion_cohort(folder, args.plan, args.date)
            expected = {provider: {(ticker, args.date) for ticker in cohort} for provider in ('kis', 'kiwoom')}
        else:
            _, _, expected, _ = historical_batches(folder, args.plan)
        wanted = set().union(*expected.values())
        days = sorted({day for _, day in wanted})
        trades, completed, errors = official_trades(folder, days, wanted, collect=args.collect_only)
        report = {'requested_dates': len(days), 'verified_official_dates': completed, 'errors': errors}
        if not args.collect_only:
            database = folder / 'expansion-market.duckdb'
            if database.is_symlink() or not database.is_file():
                raise ValueError('private expansion price database is missing')
            report['volume_comparison'], report['price_comparison'] = compare_trades(database, expected, trades)
    except (OSError, ValueError, KeyError, TypeError, duckdb.Error) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    return 2 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())

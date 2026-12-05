"""Run bounded, authenticated sample probes. Results stay outside the checkout."""

import argparse
import importlib.metadata
import json
import logging
import os
import tempfile
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
import yaml
from dotenv import load_dotenv

from krx_alpha.ingestion.common import (
    AuthenticationFailed, Blocked, Checkpoints, CollectorError, Pace, Transport, now_utc, private_root,
)
from krx_alpha.ingestion.dart_collector import DartCollector
from krx_alpha.ingestion.kis_collector import MINUTE_PRICE_BASIS, KisCollector
from krx_alpha.ingestion.kiwoom_collector import KiwoomCollector
from krx_alpha.ingestion.pykrx_collector import PykrxCollector
from krx_alpha.ingestion.quality import (
    SEOUL, aggregate_five, check_bars, compare_bars, key, normalize_kis_minute_labels,
    split_regular_session,
)

ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = ('pykrx', 'kis', 'kiwoom', 'dart')
VERSION = importlib.metadata.version('krx-alpha')
OHLCV = ('open', 'high', 'low', 'close', 'volume_shares')


class Probe:
    def __init__(self, store, provider, version, refresh):
        self.store, self.provider, self.version = store, provider, version
        self.refresh = refresh
        self.tasks = []
        self.aborted = False

    def run(self, task, operation, *args, **kwargs):
        if self.aborted:
            return {}
        started = time.monotonic()
        try:
            data, timestamp, cached = self.store.run(
                self.provider, self.version, task, lambda: operation(*args, **kwargs),
                refresh=self.refresh,
            )
        except CollectorError as error:
            self.tasks.append({'task': task, 'status': 'blocked' if isinstance(error, Blocked)
                               else 'failed', 'error': error.code})
            self.aborted = error.code in {
                'pykrx_login_failed', 'http_401', 'http_403', 'dart_010', 'dart_011',
                'dart_012', 'dart_020', 'dart_901', 'http_429', 'kis_EGW00201',
                'pykrx_http_429',
            } or isinstance(error, AuthenticationFailed) or task[0] == 'companies'
            return {}
        except (KeyError, ValueError, TypeError, OverflowError):
            self.tasks.append({'task': task, 'status': 'failed', 'error': 'unexpected_data_shape'})
            return {}
        bars = data.get('bars', [])
        times = [row['timestamp'] for row in bars]
        count = len(next((data[field] for field in ('bars', 'tickers', 'companies', 'filings',
                                                   'facts', 'rows') if field in data), []))
        record = {
            'task': task, 'status': 'cached' if cached else 'measured',
            'retrieved_at': timestamp, 'elapsed_seconds': round(time.monotonic() - started, 3),
            'rows': count, 'earliest_observed': min(times, default=None),
            'latest_observed': max(times, default=None),
        }
        for field in ('page_sizes', 'pagination_stop', 'duplicate_receipts', 'upstream', 'flow_quality'):
            if field in data:
                record[field] = data[field]
        self.tasks.append(record)
        return data


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider', choices=(*PROVIDERS, 'all'), default='all')
    env_dir = Path(os.getenv('LOCALAPPDATA') or Path.home() / '.local' / 'share')
    parser.add_argument('--private-dir', type=Path, default=env_dir / 'KRX_Alpha_Engine')
    parser.add_argument('--as-of', type=date.fromisoformat, default=datetime.now(SEOUL).date())
    parser.add_argument('--broker-env', choices=('paper', 'live'), default='paper')
    parser.add_argument('--symbol', action='append', help='Limit to a configured sample ticker; repeatable')
    parser.add_argument('--kis-date', type=date.fromisoformat, action='append',
                        help='Add an exact past KRX date to the sparse KIS probe; repeatable')
    parser.add_argument('--kis-minute-label', choices=('unknown', 'start', 'end'), default='unknown',
                        help='Use start/end only after verifying KIS timestamps against session evidence')
    parser.add_argument('--regular-session-date', type=date.fromisoformat, action='append', default=[],
                        help='Check the minute grid for an independently verified ordinary session')
    parser.add_argument('--refresh', action='store_true', help='Re-query prior task units')
    return parser.parse_args()


def nearby_weekday(day):
    # Point probes can land on holidays. An empty result is not proof of retention cutoff.
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def collect_pykrx(probe, collector, config, symbols, anchor):
    start = date.fromisoformat(config['daily_start'])
    dates = sorted(set(config['universe_dates']) | {nearby_weekday(anchor).isoformat()})
    memberships = defaultdict(dict)
    for market in ('KOSPI', 'KOSDAQ'):
        for stamp in dates:
            result = probe.run(['universe', market, stamp], collector.universe, date.fromisoformat(stamp), market)
            if result.get('tickers'):
                memberships[market][stamp] = set(result['tickers'])
    universe_comparison = {}
    for market, snapshots in memberships.items():
        if len(snapshots) >= 2:
            first, last = min(snapshots), max(snapshots)
            universe_comparison[market] = {
                'from': first, 'to': last, 'added': len(snapshots[last] - snapshots[first]),
                'removed': len(snapshots[first] - snapshots[last]),
            }
    bars = []
    for ticker in symbols:
        for adjusted in (False, True):
            result = probe.run(['daily', ticker, str(start), str(anchor), adjusted],
                               collector.daily, ticker, start, anchor, adjusted)
            bars.extend(result.get('bars', []))
        flow_start = max(start, anchor - timedelta(days=14))
        probe.run(['daily_flows', ticker, str(flow_start), str(anchor)],
                  collector.flows, ticker, flow_start, anchor)
    for ticker in config['index_codes']:
        probe.run(['index', ticker, str(start), str(anchor)], collector.index, ticker, start, anchor)
    for event in config['event_samples']:
        ticker, kind = event['ticker'], event['kind']
        event_start, event_end = (date.fromisoformat(event[k]) for k in ('start', 'end'))
        result = probe.run(['event', kind, ticker, str(event_start), str(event_end)],
                           collector.daily, ticker, event_start, event_end, False)
        # Retain event batches separately; they can overlap the ordinary daily pull.
        if result.get('bars'):
            probe.tasks[-1]['quality'], _ = check_bars(result['bars'])
    return bars, {'universe_comparison': universe_comparison}


def kis_probe_minutes(result, convention):
    # Earlier checkpoints labelled KIS minute responses raw without provider evidence.
    bars = [{**row, 'price_basis': MINUTE_PRICE_BASIS} for row in result.get('bars', [])]
    return normalize_kis_minute_labels(bars, convention)


def collect_kis(probe, collector, config, symbols, args):
    bars = []
    past = {
        nearby_weekday(args.as_of - timedelta(days=n))
        for n in config['sample']['kis_probe_lookback_days']
    } | set(args.kis_date or [])
    today = datetime.now(SEOUL).date()
    for ticker in symbols:
        if args.as_of == today:
            result = probe.run(['today', ticker, str(today)], collector.minutes, ticker, today,
                               today=True, max_pages=config['max_pages']['kis_minutes_per_date'])
            bars.extend(kis_probe_minutes(result, args.kis_minute_label))
        for day in sorted(past):
            result = probe.run(['history', ticker, str(day)], collector.minutes, ticker, day,
                               max_pages=config['max_pages']['kis_minutes_per_date'])
            bars.extend(kis_probe_minutes(result, args.kis_minute_label))
        for stamp in config['sample']['close_comparison_dates']:
            day = date.fromisoformat(stamp)
            result = probe.run(['daily_raw', ticker, stamp], collector.daily, ticker, day, day)
            bars.extend(result.get('bars', []))
    return bars, {'minute_date_probe': 'earliest observed among requested dates only',
                  'historical_dates': sorted(day.isoformat() for day in past),
                  'minute_label': args.kis_minute_label,
                  'minute_price_basis': MINUTE_PRICE_BASIS,
                  'minute_price_basis_unverified_rows': sum(
                      row['price_basis'] == MINUTE_PRICE_BASIS for row in bars)}


def collect_kiwoom(probe, collector, config, symbols, args):
    bars = []
    for ticker in symbols:
        for interval in (1, 5):
            limit = config['max_pages']['kiwoom_per_symbol_and_interval']
            result = probe.run(['chart', ticker, interval, str(args.as_of), limit],
                               collector.minutes, ticker, interval, max_pages=limit)
            bars.extend(result.get('bars', []))
        if args.as_of == datetime.now(SEOUL).date():
            probe.run(['intraday_flows', ticker, str(args.as_of)], collector.intraday_flows, ticker)
    return bars, {'minute_date_probe': 'earliest observed in returned pages only'}


def collect_dart(probe, collector, config, symbols, anchor):
    mapped = probe.run(['companies', str(anchor)], collector.companies).get('companies', [])
    codes = defaultdict(list)
    for row in mapped:
        codes[row['ticker']].append(row['corp_code'])
    year = config['sample']['dart_business_year']
    start = date(year + 1, 1, 1)
    corrections = 0
    for ticker in symbols:
        corporations = set(codes[ticker])
        if len(corporations) != 1:
            probe.tasks.append({'task': ['company_map', ticker], 'status': 'unverified',
                                'error': 'missing_or_ambiguous_corp_code'})
            continue
        corp = corporations.pop()
        if start <= anchor:
            result = probe.run(['filings', ticker, corp, str(start), str(anchor)],
                               collector.filings, corp, start, anchor,
                               max_pages=config['max_pages']['dart_filings_per_company'])
            corrections += sum(row['correction_candidate'] for row in result.get('filings', []))
        probe.run(['financials', ticker, corp, year, 'CFS'], collector.financials, corp, year)
    return [], {'correction_candidates': corrections,
                'intraday_publication_times': 'unverified'}


def regular_session_diagnostics(bars, dates, *, compare_native):
    continuous, closing = split_regular_session(bars, dates)
    aggregated = aggregate_five(continuous, allow_partial=True)
    partial = [row for row in aggregated if row['source_rows'] < 5]
    result = {
        'dates': sorted(map(str, dates)),
        'complete_five_minute_windows': len(aggregated) - len(partial),
        'partial_five_minute_windows': dict(Counter(str(row['source_rows']) for row in partial)),
        'closing_auction_rows': dict(Counter(str(row['interval_minutes']) for row in closing)),
    }
    if compare_native:
        native = [row for row in continuous if row['interval_minutes'] == 5]
        partial_keys = {key(row) for row in partial}
        result['continuous_comparison'] = compare_bars(aggregated, native, OHLCV)
        result['partial_comparison'] = compare_bars(
            partial, [row for row in native if key(row) in partial_keys], OHLCV)
        result['closing_auction_comparison'] = compare_bars(
            [{**row, 'interval_minutes': 5} for row in closing if row['interval_minutes'] == 1],
            [row for row in closing if row['interval_minutes'] == 5], OHLCV)
    return result


def verify(store, config, args):
    selected = PROVIDERS if args.provider == 'all' else (args.provider,)
    samples = config['sample']['tickers']
    symbols = sorted(set(args.symbol or samples))
    if not set(symbols) <= samples.keys():
        raise ValueError('only configured sample tickers are allowed')
    run_info, all_clean = {}, {}
    for provider in selected:
        started = time.monotonic()
        env_name = args.broker_env if provider in ('kis', 'kiwoom') else None
        rate_key = provider + '_' + env_name if env_name else provider
        pace = Pace(config['min_interval_seconds'][rate_key], config['max_attempts'])
        source_version = {'pykrx': importlib.metadata.version('pykrx'),
                          'kis': 'FHKST03010200+FHKST03010230+FHKST03010100',
                          'kiwoom': 'ka11080+ka10064', 'dart': 'corpCode+list+fnlttSinglAcntAll'}[provider]
        limits = ':'.join(str(value) for value in config['max_pages'].values())
        probe = Probe(store, rate_key, ':'.join((VERSION, source_version, limits)), args.refresh)
        with requests.Session() as session:
            transport = Transport(pace, config['request_timeout_seconds'], session)
            try:
                if provider == 'pykrx':
                    collector = PykrxCollector(transport)
                    try:
                        bars, extra = collect_pykrx(probe, collector, config['sample'], symbols, args.as_of)
                    finally:
                        collector.session.close()
                elif provider == 'kis':
                    collector = KisCollector(transport, env_name)
                    bars, extra = collect_kis(probe, collector, config, symbols, args)
                elif provider == 'kiwoom':
                    collector = KiwoomCollector(transport, env_name)
                    bars, extra = collect_kiwoom(probe, collector, config, symbols, args)
                else:
                    collector = DartCollector(transport)
                    bars, extra = collect_dart(probe, collector, config, symbols, args.as_of)
            except Blocked as error:
                run_info[provider] = {'status': 'blocked', 'authentication': 'unavailable',
                                      'reason': error.code, 'requests_this_run': pace.call_count}
                continue

        spans = []
        if provider in ('kis', 'kiwoom'):
            intervals = (1,) if provider == 'kis' else (1, 5)
            today = datetime.now(SEOUL).date()
            ordinary_dates = {day for day in args.regular_session_date if day < today}
            if provider != 'kis' or args.kis_minute_label != 'unknown':
                spans = [(ticker, day, interval, 'regular') for ticker in symbols
                         for day in sorted(ordinary_dates) for interval in intervals]
            if provider == 'kiwoom':
                # This checks the confirmed 2018 Samsung halt if the feed reaches that date.
                suspension_day = date(2018, 4, 30)
                for interval in intervals:
                    observed_days = {b['timestamp'][:10] for b in bars if
                                     b['ticker'] == '005930' and b['interval_minutes'] == interval}
                    if observed_days and min(observed_days) < str(suspension_day) < max(observed_days):
                        spans.append(('005930', suspension_day, interval, 'suspended'))
        quality, clean = check_bars(bars, spans, datetime.now(SEOUL))
        all_clean[provider] = clean
        successful = [task for task in probe.tasks if task['status'] in ('measured', 'cached')]
        authentication = ('confirmed_this_run' if collector.authenticated else
                          'previously_measured' if successful else 'unverified')
        errors = [task for task in probe.tasks if task['status'] in ('blocked', 'failed', 'unverified')]
        run_info[provider] = {
            'status': ('partial' if errors and successful else 'measured' if successful else 'blocked'),
            'authentication': authentication, 'version': source_version, 'tasks': probe.tasks,
            'requests_this_run': pace.call_count, 'elapsed_seconds': round(time.monotonic() - started, 3),
            'price_quality': quality if provider != 'dart' else None, **extra,
        }
        if provider in ('kis', 'kiwoom') and ordinary_dates and spans:
            run_info[provider]['regular_session_diagnostics'] = regular_session_diagnostics(
                clean, ordinary_dates, compare_native=provider == 'kiwoom')

    comparisons = {}
    if {'pykrx', 'kis'} <= all_clean.keys():
        tested_dates = set(config['sample']['close_comparison_dates'])
        comparable = lambda rows: [row for row in rows if row['segment'] == 'daily'
                                   and row['price_basis'] == 'raw' and row['timestamp'] in tested_dates]
        comparisons['daily_pykrx_kis_close'] = compare_bars(
            comparable(all_clean['pykrx']), comparable(all_clean['kis']), ('close',))
    if 'kiwoom' in all_clean:
        minutes = all_clean['kiwoom']
        native = [row for row in minutes if row['interval_minutes'] == 5]
        comparisons['kiwoom_derived_vs_native_five'] = compare_bars(aggregate_five(minutes), native, OHLCV)
        if 'kis' in all_clean:
            comparisons['kis_derived_vs_kiwoom_native_five'] = {
                'status': 'not_comparable', 'reason': 'kis_minute_price_basis_unverified',
                'kis_unverified_minute_rows': run_info['kis']['minute_price_basis_unverified_rows'],
            }
    return {'evidence_kind': 'live_probe', 'as_of': str(args.as_of), 'retrieved_at': now_utc(),
            'broker_environment': args.broker_env, 'providers': run_info, 'comparisons': comparisons}


def main():
    args = parse_args()
    if any(day >= datetime.now(SEOUL).date() for day in args.kis_date or []):
        raise SystemExit('--kis-date requires a past date')
    if args.as_of > datetime.now(SEOUL).date():
        raise SystemExit('--as-of cannot be in the future')
    load_dotenv(ROOT / '.env', interpolate=False)
    logging.basicConfig(level=logging.WARNING, format='%(levelname)s %(message)s')
    config = yaml.safe_load((ROOT / 'config/data_sources.yaml').read_text(encoding='utf-8'))
    folder = private_root(args.private_dir, ROOT)
    try:
        with Checkpoints(folder) as store:
            report = verify(store, config, args)
    except KeyboardInterrupt:
        print('Interrupted. Completed task units were saved for the next run.')
        return 130
    # Keep per-run data private and never overwrite public status automatically.
    with tempfile.NamedTemporaryFile(
        mode='w', encoding='utf-8', dir=folder, prefix='probe-', suffix='.json', delete=False,
    ) as output:
        json.dump(report, output, ensure_ascii=False, indent=2)
    for provider, result in report['providers'].items():
        print(f'{provider}: {result["status"]} ({result["requests_this_run"]} requests)')
    print('Private report:', output.name)
    return 0 if report['providers'] and all(
        result['status'] == 'measured' for result in report['providers'].values()) else 2


if __name__ == '__main__':
    raise SystemExit(main())

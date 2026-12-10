"""Run one offline reference strategy on a verified private Phase 2 snapshot."""

import argparse
from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
import json
import os
from pathlib import Path
import platform
import sqlite3
from tempfile import NamedTemporaryFile

import duckdb

from krx_alpha.backtest.cache import read_memberships, read_observed_snapshot, read_snapshot
from krx_alpha.backtest.costs import Costs
from krx_alpha.backtest.engine import run_backtest
from krx_alpha.backtest.metrics import MIN_PROFIT_FACTOR, MIN_SCORE, MIN_TRADES
from krx_alpha.ingestion.common import private_root
from krx_alpha.pilot import END, INSTRUMENTS, START
from krx_alpha.pilot_snapshot import file_hash
from krx_alpha.pilot_storage import canonical_json, digest
from krx_alpha.strategy.day import DayStrategy
from krx_alpha.strategy.swing import SwingStrategy


ROOT = Path(__file__).resolve().parents[1]
INITIAL_CASH = Decimal('10000000')
LIMITS = [
    'Execution is an opening-price OHLC proxy; quotes, fill probability, participation and partial fills are unavailable.',
    'Unknown availability excludes a bar from decision inputs. Historical retrieval time is never backdated.',
    'No tax or corporate-action cash flow is modeled. Rule comparisons are for research only.',
    'KIS intraday coverage is treated as same-day for this study and is not an input. Kiwoom minute history is limited to about 12 months.',
    'Missing scheduled exits remain unresolved; no later price is substituted.',
    'Historical rosters verify membership/ISIN by effective date. Their original publication timestamps are unknown.',
]


def json_default(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f'unsupported JSON value: {type(value).__name__}')


def write_json(path, value):
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as file:
        json.dump(value, file, default=json_default, ensure_ascii=False, indent=2, allow_nan=False)
        file.write('\n')
    os.replace(file.name, path)


def code_sha256():
    package = ROOT / 'src' / 'krx_alpha'
    paths = [Path(__file__).resolve(), package / 'pilot.py', package / 'pilot_snapshot.py',
             package / 'historical_universe.py', *(package / 'backtest').glob('*.py'),
             *(package / 'strategy').glob('*.py')]
    return digest(canonical_json({str(path.relative_to(ROOT)): file_hash(path) for path in sorted(paths)}))


def run_cached(folder, dataset_id, strategy_name, universe_db):
    tickers = tuple(INSTRUMENTS)
    strategy = DayStrategy() if strategy_name == 'day' else SwingStrategy()
    manifest, sessions, bars = read_snapshot(folder / 'snapshots' / dataset_id, dataset_id, tickers,
                                             strategy_name, strategy.interval_minutes)
    scope = manifest['scope']
    if not sessions:
        raise ValueError('snapshot did not contain an open session calendar')
    exact_scope = (set(scope['tickers']) == set(tickers) and scope['from'] == str(START) and scope['to'] == str(END)
                   and sessions[0].day == START and sessions[-1].day == END and len(sessions) == 248)
    if universe_db is None:
        roster, snapshots = None, {}
    else:
        roster, snapshots = read_memberships(universe_db, tickers, sessions)
    input_config = {'snapshot_id': dataset_id,
                    'snapshot_file_sha256': {name: item['file_sha256'] for name, item in manifest['files'].items()}}
    return evaluate_inputs(strategy, sessions, bars, scope, roster, snapshots, input_config, exact_scope=exact_scope)


def run_observed(path, strategy_name):
    strategy = DayStrategy() if strategy_name == 'day' else SwingStrategy()
    manifest, sessions, bars, roster, snapshots = read_observed_snapshot(path, strategy_name)
    input_config = {'replay_input_sha256': manifest['input_sha256'], 'input_kind': manifest['format'],
                    'input_cutoff': manifest['scope']['cutoff'], 'input_coverage': manifest['coverage']}
    return evaluate_inputs(strategy, sessions, bars, manifest['scope'], roster, snapshots, input_config)


def evaluate_inputs(strategy, sessions, bars, scope, roster, snapshots, input_config, *, exact_scope=True):
    costs = Costs()
    run_config = {
        **input_config, 'universe': 'pilot4', 'tickers': list(INSTRUMENTS), 'strategy': strategy.name,
        'code_sha256': code_sha256(), 'python': platform.python_version(), 'duckdb': duckdb.__version__,
        'parameters': asdict(strategy), 'signal_clock': strategy.signal_clock, 'inputs': strategy.inputs,
        'cached_only': True, 'interval_minutes': strategy.interval_minutes, 'initial_cash_krw': str(INITIAL_CASH),
        'costs': {key: str(value) for key, value in asdict(costs).items()},
        'score_threshold': MIN_SCORE, 'min_closed_trades': MIN_TRADES, 'min_profit_factor': MIN_PROFIT_FACTOR,
        'universe_snapshot_ids': {str(day): sha for day, sha in sorted(snapshots.items())},
    }
    run_id = digest(canonical_json(run_config))
    rows, trades, curves = {}, {}, {}
    for ticker in INSTRUMENTS:
        observed_days = len({bar.day for bar in bars[ticker]})
        input_info = {'bars': len(bars[ticker]), 'observed_days': observed_days,
                      'bars_with_availability': sum(bar.available_at is not None for bar in bars[ticker])}
        issues = []
        if not exact_scope:
            issues.append('snapshot_scope_differs_from_requested_pilot')
        if observed_days != len(sessions):
            issues.append('incomplete_provider_coverage')
        if len(snapshots) != len(sessions):
            issues.append('incomplete_official_roster_coverage')
        if issues:
            rows[ticker] = {**input_info, 'input_issues': issues,
                            'metrics': {'decision': 'blocked', 'reason': issues[0], 'trades': None,
                                        'return': None, 'mdd': None, 'profit_factor': None,
                                        'win_rate': None, 'score': None}}
            curves[ticker], trades[ticker] = [], []
            continue
        result = run_backtest(bars[ticker], sessions, strategy, tickers=[ticker], costs=costs,
                              initial_cash=INITIAL_CASH, memberships=roster)
        metrics = result['metrics']
        rows[ticker] = {**input_info, 'metrics': metrics, 'rejections': result['rejections']}
        trades[ticker] = [{**asdict(trade), 'net_pnl': trade.net_pnl} for trade in result['trades']]
        curves[ticker] = [{'date': day, 'equity': value} for day, value in result['equity_curve']]
    summary = {'run_id': run_id, 'run_config': run_config, 'snapshot_scope': scope,
               'symbols': rows, 'limits': LIMITS, 'result_kind': 'offline_research'}
    return summary, trades, curves


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--strategy', required=True, choices=('day', 'swing'))
    parser.add_argument('--universe', default='pilot4', choices=('pilot4', 'repo-pilot4'),
                        help='Phase 2 pilot universe (repo-pilot4 is an alias)')
    parser.add_argument('--private-dir', type=Path, default=os.environ.get('KRX_PRIVATE_DIR'))
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--snapshot-id', help='64-character SHA-256 dataset ID; inferred if exactly one exists')
    source.add_argument('--replay-input', type=Path, help='Private frozen observation input JSON')
    parser.add_argument('--universe-db', type=Path, help='Private verified historical universe database')
    parser.add_argument('--cached-only', action='store_true', default=True, help='Use only cached inputs (the default)')
    args = parser.parse_args()
    if args.private_dir is None:
        parser.error('--private-dir or KRX_PRIVATE_DIR is required')
    os.umask(0o077)
    try:
        folder = private_root(args.private_dir, ROOT)
        if args.replay_input:
            if args.universe_db or args.replay_input.resolve().is_relative_to(ROOT):
                raise ValueError('use a private replay input with its included official roster')
            summary, trades, curves = run_observed(args.replay_input, args.strategy)
        else:
            snapshots = folder / 'snapshots'
            if snapshots.is_symlink():
                raise ValueError('snapshot root must not be a symlink')
            dataset_id = args.snapshot_id
            if dataset_id is None:
                found = sorted(p.parent.name for p in snapshots.glob('*/manifest.json') if p.is_file())
                if len(found) != 1:
                    raise ValueError('provide --snapshot-id when no unique cached snapshot exists')
                dataset_id = found[0]
            roster = args.universe_db
            if roster is None and (folder / 'universe.duckdb').exists():
                roster = folder / 'universe.duckdb'
            if roster is not None and roster.resolve().is_relative_to(ROOT):
                raise ValueError('historical universe data must be outside the checkout')
            summary, trades, curves = run_cached(folder, dataset_id, args.strategy, roster)
        runs = folder / 'backtest-runs'
        if runs.is_symlink():
            raise ValueError('backtest output root must not be a symlink')
        target = runs / summary['run_id']
        if target.is_symlink():
            raise ValueError('backtest run folder must not be a symlink')
        target.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_json(target / 'trades.json', trades)
        write_json(target / 'equity_curve.json', curves)
        write_json(target / 'summary.json', summary)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 2 if any(item['metrics']['decision'] == 'blocked' for item in summary['symbols'].values()) else 0
    except (ValueError, OSError, KeyError, TypeError, duckdb.Error, sqlite3.Error) as error:
        parser.exit(2, f'Backtest error: {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())

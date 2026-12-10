"""Export a private, hash-verified pilot4 replay input without network calls."""

import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
import sqlite3

import duckdb

from krx_alpha.backtest.observed_input import create_input
from krx_alpha.ingestion.common import private_root
from run_backtest import ROOT, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, default=os.environ.get('KRX_PRIVATE_DIR'))
    parser.add_argument('--observations-db', type=Path)
    parser.add_argument('--session-file', required=True, type=Path)
    parser.add_argument('--universe-db', required=True, type=Path)
    parser.add_argument('--from', dest='first', required=True, type=date.fromisoformat)
    parser.add_argument('--to', dest='last', required=True, type=date.fromisoformat)
    parser.add_argument('--as-of', required=True, type=datetime.fromisoformat)
    args = parser.parse_args()
    if args.private_dir is None:
        parser.error('--private-dir or KRX_PRIVATE_DIR is required')
    os.umask(0o077)
    try:
        folder = private_root(args.private_dir, ROOT)
        observations = args.observations_db or folder / 'pilot-bar-evidence.sqlite3'
        if any(path.resolve().is_relative_to(ROOT) for path in (observations, args.universe_db)):
            raise ValueError('observation and roster databases must be outside the checkout')
        result = create_input(observations, args.session_file, args.universe_db,
                              args.first, args.last, args.as_of)
        output = folder / 'replay-inputs'
        if output.is_symlink():
            raise ValueError('private replay output directory must not be a symlink')
        output.mkdir(mode=0o700, exist_ok=True)
        target = output / f"{result['input_sha256']}.json"
        if target.is_symlink():
            raise ValueError('private replay input must not be a symlink')
        if target.exists():
            if json.loads(target.read_text(encoding='utf-8')) != result:
                raise ValueError('existing replay input does not match the content hash')
        else:
            write_json(target, result)
        print(json.dumps({
            'input': str(target), 'input_sha256': result['input_sha256'],
            'sessions': len(result['sessions']), 'verified_bars': len(result['bars']),
            'coverage': result['coverage'],
        }, indent=2))
    except (ValueError, OSError, KeyError, TypeError, duckdb.Error, sqlite3.Error) as error:
        parser.exit(2, f'Export error: {error}\n')


if __name__ == '__main__':
    main()

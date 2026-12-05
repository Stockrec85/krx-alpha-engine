"""Create or verify the fixed private Phase 2 Parquet dataset."""

import argparse
import json
import os
from pathlib import Path

import duckdb

from krx_alpha.ingestion.common import private_root
from krx_alpha.pilot_snapshot import create_snapshot, verify_snapshot

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    parser.add_argument('--verify', metavar='DATASET_ID')
    args = parser.parse_args()
    if os.name != 'nt':
        os.umask(0o077)
    try:
        folder = private_root(args.private_dir, ROOT)
        snapshots = folder / 'snapshots'
        if snapshots.is_symlink():
            raise ValueError('snapshot root must be a private local directory')
        if args.verify:
            manifest = verify_snapshot(snapshots / args.verify, args.verify)
        else:
            manifest = create_snapshot(folder / 'market.duckdb', snapshots)
    except (ValueError, OSError, duckdb.Error) as error:
        parser.exit(2, f'Snapshot error: {error}\n')

    print(json.dumps({'dataset_id': manifest['dataset_id'],
                      'rows': {file: entry['rows'] for file, entry in manifest['files'].items()}},
                     indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

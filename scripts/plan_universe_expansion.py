"""Freeze the 100-stock backfill plan in the private research directory."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from krx_alpha.expansion_plan import plan_id, read_plan
from krx_alpha.ingestion.common import private_root
from krx_alpha.pilot_storage import canonical_json

ROOT = Path(__file__).resolve().parents[1]


def write_plan(folder, plan):
    if folder.is_symlink():
        raise ValueError('plan directory must be a private local directory')
    folder.mkdir(mode=0o700, exist_ok=True)
    identifier = plan_id(plan)
    path = folder / f'{identifier}.json'
    content = canonical_json({'plan_id': identifier, **plan}) + '\n'
    with TemporaryDirectory(prefix='.plan-', dir=folder) as temp:
        staging = Path(temp) / 'plan.json'
        staging.write_text(content, encoding='utf-8')
        try:
            os.link(staging, path)
        except FileExistsError:
            if path.is_symlink() or not path.is_file() or path.read_text(encoding='utf-8') != content:
                raise ValueError('existing plan file does not match the deterministic plan') from None
    return identifier


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-dir', type=Path, required=True)
    args = parser.parse_args()
    if os.name != 'nt':
        os.umask(0o077)
    try:
        folder = private_root(args.private_dir, ROOT)
        database = folder / 'universe.duckdb'
        if database.is_symlink() or not database.is_file():
            raise ValueError('private KRX universe database is missing')
        with duckdb.connect(str(database), read_only=True) as db:
            plan = read_plan(db)
        identifier = write_plan(folder / 'expansion_plans', plan)
    except (ValueError, OSError, duckdb.Error) as error:
        parser.exit(2, f'Expansion plan error: {error}\n')
    print(json.dumps({'plan_id': identifier, 'securities': len(plan['securities']),
                      'job_counts': plan['job_counts'], 'blocked_spans': len(plan['blocked_spans'])},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

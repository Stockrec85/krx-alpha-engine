"""Reject sensitive artifact paths in a public checkout and incoming commit range."""

import argparse
from pathlib import PurePosixPath
import subprocess


PRIVATE_DIRS = {'private', 'artifacts', 'checkpoints', 'snapshots', 'backtest-runs'}
PRIVATE_SUFFIXES = ('.sqlite', '.sqlite3', '.db', '.duckdb', '.parquet', '.csv', '.xlsx',
                    '.pem', '.key', '.pfx', '.p12', '.log', '.patch')
PUBLIC_DATA = {
    'data/project_status.json', 'data/data_source_status.json',
    'data/backtest_summary.json', 'data/availability_summary.json',
}


def git_paths(*arguments):
    output = subprocess.check_output(['git', *arguments])
    return {name.decode(errors='surrogateescape') for name in output.split(b'\0') if name.strip()}


def private_path(name):
    path = PurePosixPath(name.casefold())
    filename = path.name
    return (
        bool(PRIVATE_DIRS.intersection(path.parts))
        or (filename != '.env.example' and (filename == '.env' or filename.startswith('.env.')))
        or filename.endswith(PRIVATE_SUFFIXES)
        or any(marker in filename for marker in ('.duckdb.', '.sqlite-', '.sqlite3-'))
        or (path.parts[0] == 'data' and str(path) not in PUBLIC_DATA)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', nargs='?', help='Base commit for incoming changes')
    args = parser.parse_args()
    paths = git_paths('ls-files', '-z')
    if args.base:
        base = subprocess.check_output(
            ['git', 'rev-parse', '--verify', '--end-of-options', f'{args.base}^{{commit}}'], text=True,
        ).strip()
        paths.update(git_paths('log', '--format=', '--name-only', '-z', '--diff-filter=ACMR', f'{base}..HEAD', '--'))
    blocked = sum(private_path(path) for path in paths)
    if blocked:
        print(f'{blocked} non-public artifact path(s) detected. Review changed filenames locally.')
        return 1
    print('Public artifact path check passed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

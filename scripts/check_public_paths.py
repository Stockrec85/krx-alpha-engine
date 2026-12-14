"""Guard public Git paths and validate the tracked environment example."""

import argparse
from pathlib import Path, PurePosixPath
import re
import subprocess


ENV_EXAMPLE = '.env.example'
EXAMPLE_VARIABLES = {
    'KRX_ID', 'KRX_PW', 'KRX_API_KEY', 'KRX_PRIVATE_DIR',
    'KIS_APP_KEY', 'KIS_APP_SECRET', 'KIWOOM_APP_KEY', 'KIWOOM_APP_SECRET',
    'DART_API_KEY',
}
PRIVATE_DIRS = {
    'private', 'artifacts', 'checkpoints', 'snapshots', 'backtest-runs',
    'raw', 'raw-data', 'raw_data', 'payloads', 'receipts', 'responses',
    'snapshot', 'backtest_runs', 'private-data', 'private_data', 'secrets',
}
RAW_NAME = re.compile(r'(?:^|[._-])(?:raw|payloads?|receipts?|responses?)(?:$|[._-])')
PUBLIC_SOURCE_SUFFIXES = {'.py', '.md', '.html', '.css', '.js', '.svg'}
PUBLIC_FILES = {
    '.gitignore', '.nojekyll', 'uv.lock', 'pyproject.toml', 'config/data_sources.yaml',
    'data/project_status.json', 'data/data_source_status.json',
    'data/backtest_summary.json', 'data/availability_summary.json',
    '.github/CODEOWNERS',
    'policy/required-tests.txt', 'policy/skip-policy.json',
}
# Add exact relative paths under tests/fixtures/synthetic only after PR review.
APPROVED_SYNTHETIC_FIXTURES: frozenset[str] = frozenset()


FULL_HISTORY = ('--all', 'HEAD')
REGULAR_MODES = {b'100644', b'100755'}


def git_output(*arguments, input=None):
    return subprocess.check_output(['git', *arguments], input=input)


def indexed_entries():
    for entry in git_output('ls-files', '--stage', '-z').split(b'\0')[:-1]:
        metadata, path = entry.split(b'\t', 1)
        mode, blob, stage = metadata.split()
        yield path, mode if stage == b'0' else b'unmerged', blob


def tree_entries(tree, git):
    for entry in git('ls-tree', '-r', '-z', tree).split(b'\0')[:-1]:
        metadata, path = entry.split(b'\t', 1)
        mode, _, blob = metadata.split()
        yield path, mode, blob


def historical_entries(revisions, git=git_output):
    commits = git('rev-list', *revisions)
    changes = git(
        'diff-tree', '--stdin', '--root', '-r', '-m', '--no-commit-id',
        '--raw', '--no-abbrev', '-z', '--no-renames', '--diff-filter=ACMRT',
        input=commits,
    ).split(b'\0')[:-1]
    for metadata, path in zip(changes[::2], changes[1::2], strict=True):
        _, mode, _, blob, _ = metadata.split()
        yield path, mode, blob


def approved_synthetic_fixture(path):
    return path.as_posix() in APPROVED_SYNTHETIC_FIXTURES and path.is_relative_to('tests/fixtures/synthetic')


def private_path(name):
    path = PurePosixPath(name)
    filename = path.name.casefold()
    if name == ENV_EXAMPLE or name in PUBLIC_FILES:
        return False
    if filename == '.env' or filename.startswith('.env.') or PRIVATE_DIRS.intersection(
            part.casefold() for part in path.parts):
        return True
    if approved_synthetic_fixture(path):
        return False
    if RAW_NAME.search(filename) or path.parts[0].casefold() == 'data':
        return True
    if path.parent == PurePosixPath('.github/workflows') and path.suffix in {'.yml', '.yaml'}:
        return False
    return path.suffix.casefold() not in PUBLIC_SOURCE_SUFFIXES


def valid_env_example(contents):
    try:
        lines = contents.decode('utf-8').splitlines()
    except UnicodeDecodeError:
        return False
    seen = set()
    for line in filter(None, lines):
        name, separator, value = line.partition('=')
        if not separator or name not in EXAMPLE_VARIABLES or name in seen or value not in ('', f'YOUR_{name}'):
            return False
        seen.add(name)
    return True


def is_text(contents):
    try:
        contents.decode('utf-8')
    except UnicodeDecodeError:
        return False
    return b'\0' not in contents


def verify_entries(entries, git):
    blocked = set()
    invalid_example = False
    checked = {}
    for raw_path, mode, blob in entries:
        name = raw_path.decode('utf-8', errors='surrogateescape')
        if private_path(name) or mode not in REGULAR_MODES:
            blocked.add(raw_path)
            continue
        if approved_synthetic_fixture(PurePosixPath(name)):
            continue
        is_example = name == ENV_EXAMPLE
        key = blob, is_example
        if key not in checked:
            contents = git('cat-file', 'blob', blob.decode('ascii'))
            checked[key] = valid_env_example(contents) if is_example else is_text(contents)
        if not checked[key]:
            if is_example:
                invalid_example = True
            else:
                blocked.add(raw_path)

    return blocked, invalid_example


def verify_paths(revisions=()):
    indexed = set(indexed_entries())
    entries = indexed.union(historical_entries(revisions) if revisions else ())
    blocked, invalid_example = verify_entries(entries, git_output)

    if any(path == ENV_EXAMPLE.encode() for path, _, _ in indexed):
        example = Path(ENV_EXAMPLE)
        invalid_example |= (example.is_symlink() or not example.is_file()
                            or not valid_env_example(example.read_bytes()))

    if blocked:
        print(f'{len(blocked)} non-public artifact path(s) detected. Review paths and object types locally.')
    if invalid_example:
        print('Invalid .env.example. Use only approved names and placeholders.')
    if blocked or invalid_example:
        return 1
    print('Public artifact path check passed.')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('base', nargs='?', help='Base commit for incoming changes')
    scope.add_argument('--all-history', action='store_true', help='Inspect HEAD and all local refs')
    args = parser.parse_args()
    if args.all_history:
        return verify_paths(FULL_HISTORY)
    if args.base:
        base = git_output('rev-parse', '--verify', '--end-of-options',
                          f'{args.base}^{{commit}}').decode().strip()
        return verify_paths((f'{base}..HEAD',))
    return verify_paths()


if __name__ == '__main__':
    raise SystemExit(main())

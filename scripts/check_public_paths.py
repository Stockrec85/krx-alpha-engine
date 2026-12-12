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
    'raw', 'raw-data', 'payloads', 'receipts', 'responses',
}
RAW_NAME = re.compile(r'(?:^|[._-])(?:raw|payloads?|receipts?|responses?)(?:$|[._-])')
PUBLIC_SOURCE_SUFFIXES = {'.py', '.md', '.html', '.css', '.js', '.svg'}
PUBLIC_FILES = {
    '.gitignore', '.nojekyll', 'uv.lock', 'pyproject.toml', 'config/data_sources.yaml',
    'data/project_status.json', 'data/data_source_status.json',
    'data/backtest_summary.json', 'data/availability_summary.json',
}
# Add exact relative paths under tests/fixtures/synthetic only after PR review.
APPROVED_SYNTHETIC_FIXTURES: frozenset[str] = frozenset()


def git_paths(*arguments):
    output = subprocess.check_output(['git', *arguments])
    return {name.decode(errors='surrogateescape') for name in output.split(b'\0') if name.strip()}


def private_path(name):
    path = PurePosixPath(name)
    filename = path.name.casefold()
    if name == ENV_EXAMPLE or name in PUBLIC_FILES:
        return False
    if filename == '.env' or filename.startswith('.env.') or PRIVATE_DIRS.intersection(
            part.casefold() for part in path.parts):
        return True
    if name in APPROVED_SYNTHETIC_FIXTURES and path.is_relative_to('tests/fixtures/synthetic'):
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


def valid_env_examples(tracked, revision_range):
    if ENV_EXAMPLE in tracked:
        path = Path(ENV_EXAMPLE)
        if path.is_symlink() or not path.is_file() or not valid_env_example(path.read_bytes()):
            return False
        staged = subprocess.check_output(['git', 'show', f':{ENV_EXAMPLE}'])
        if not valid_env_example(staged):
            return False
    if revision_range:
        commits = subprocess.check_output(
            ['git', 'rev-list', '--full-history', revision_range, '--', ENV_EXAMPLE], text=True,
        ).splitlines()
        for commit in commits:
            blob = subprocess.run(['git', 'cat-file', 'blob', f'{commit}:{ENV_EXAMPLE}'],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
            if blob.returncode == 0 and not valid_env_example(blob.stdout):
                return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', nargs='?', help='Base commit for incoming changes')
    args = parser.parse_args()
    tracked = git_paths('ls-files', '-z')
    paths = tracked.copy()
    revision_range = None
    if args.base:
        base = subprocess.check_output(
            ['git', 'rev-parse', '--verify', '--end-of-options', f'{args.base}^{{commit}}'], text=True,
        ).strip()
        revision_range = f'{base}..HEAD'
        paths.update(git_paths('log', '--full-history', '-m', '--no-renames', '--format=', '--name-only', '-z',
                               '--diff-filter=ACMR', revision_range, '--'))
    blocked = sum(private_path(path) for path in paths)
    if blocked:
        print(f'{blocked} non-public artifact path(s) detected. Review changed filenames locally.')
    example_ok = valid_env_examples(tracked, revision_range)
    if not example_ok:
        print('Invalid .env.example. Use only approved names and placeholders.')
    if blocked or not example_ok:
        return 1
    print('Public artifact path check passed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import check_public_paths as guard


@pytest.mark.parametrize('path', [
    'misc/price.raw', 'scratch/quotes.TAR.GZ', 'exports/archive.7z', 'stash/cache.pkl',
    'research/rows.msgpack', 'records/day.jsonl', 'misc/unnamed.json',
    'misc/payload.txt', 'nested/raw/responses.dat', 'nested/.env.example',
    'DATA/project_status.json', 'misc/provider.sqlite3-wal', 'misc/trades.unknown',
])
def test_rejects_non_public_formats_and_paths(path):
    assert guard.private_path(path)


@pytest.mark.parametrize('path', [
    '.env.example', '.nojekyll', 'data/project_status.json', 'data/backtest_summary.json',
    'config/data_sources.yaml', '.github/workflows/ci.yml', 'tests/test_ingestion.py',
])
def test_existing_public_content_is_allowed(path):
    assert not guard.private_path(path)


def test_approved_synthetic_file_requires_exact_path(monkeypatch):
    fixture = 'tests/fixtures/synthetic/quoted_bars.jsonl'
    assert guard.private_path(fixture)
    monkeypatch.setattr(guard, 'APPROVED_SYNTHETIC_FIXTURES', frozenset({fixture}))
    assert not guard.private_path(fixture)
    assert guard.private_path('tests/fixtures/synthetic/unapproved.jsonl')
    assert guard.private_path('other/quoted_bars.jsonl')


@pytest.mark.parametrize(('body', 'accepted'), [
    (b'KRX_ID=\nKRX_API_KEY=YOUR_KRX_API_KEY\nKRX_PRIVATE_DIR=\n', True),
    (b'KIWOOM_APP_KEY=unapproved-value\n', False),
    (b'NOT_A_SUPPORTED_VARIABLE=\n', False),
    (b'KRX_ID=\nKRX_ID=\n', False),
    (b'# unchecked content\nKRX_API_KEY=\n', False),
    (b'KRX_PRIVATE_DIR=/mnt/private\n', False),
    (b'KRX_PW=YOUR_KRX_ID\n', False),
    (b'\xff', False),
])
def test_env_example_contains_only_allowed_assignments(body, accepted):
    assert guard.valid_env_example(body) is accepted


def git(folder, *args):
    return subprocess.check_output(['git', '-C', str(folder), *args], text=True).strip()


def invoke(folder, *args):
    return subprocess.run([sys.executable, guard.__file__, *args], cwd=folder,
                          text=True, capture_output=True, check=False)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, 'init', '-q')
    git(tmp_path, 'config', 'user.name', 'Fixture')
    git(tmp_path, 'config', 'user.email', 'fixture@example.invalid')
    sample = tmp_path / '.env.example'
    sample.write_text('KRX_API_KEY=\n')
    git(tmp_path, 'add', str(sample))
    git(tmp_path, 'commit', '-qm', 'base')
    return tmp_path, git(tmp_path, 'rev-parse', 'HEAD')


def test_detects_private_paths_and_example_values_in_intermediate_commits(repo):
    folder, base = repo
    marker = 'non-public-fixture-value'
    example = folder / '.env.example'
    raw = folder / 'capture.JSONL'
    example.write_text(f'KRX_API_KEY={marker}\n')
    raw.write_text('{}\n')
    git(folder, 'add', '.')
    git(folder, 'commit', '-qm', 'intermediate')
    example.write_text('KRX_API_KEY=\n')
    raw.unlink()
    git(folder, 'add', '-A')
    git(folder, 'commit', '-qm', 'remove artifacts')
    assert invoke(folder).returncode == 0
    result = invoke(folder, base)
    assert result.returncode == 1
    assert 'non-public artifact path' in result.stdout
    assert 'Invalid .env.example' in result.stdout
    assert marker not in result.stdout + result.stderr


def test_detects_unapproved_value_in_staged_example_even_with_clean_worktree(repo):
    folder, _ = repo
    example = folder / '.env.example'
    example.write_text('KRX_API_KEY=staged-fixture-value\n')
    git(folder, 'add', '.env.example')
    example.write_text('KRX_API_KEY=\n')
    result = invoke(folder)
    assert result.returncode == 1
    assert 'Invalid .env.example' in result.stdout
    assert 'staged-fixture-value' not in result.stdout + result.stderr

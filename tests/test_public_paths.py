from pathlib import Path
import shutil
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
    'private-data/notes.md', 'backtest_runs/report.html', 'nested/secrets/settings.py',
    'snapshot/index.md',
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


def test_codeowners_exception_is_limited_to_one_exact_path():
    assert not guard.private_path('.github/CODEOWNERS')
    for path in (
        'CODEOWNERS', 'docs/CODEOWNERS', '.github/codeowners', '.GITHUB/CODEOWNERS',
        '.github/nested/CODEOWNERS', '.github/CODEOWNERS.txt', '.github/UNREVIEWED',
        'private/.github/CODEOWNERS', '.github/raw/CODEOWNERS', '.github\\CODEOWNERS',
        './.github/CODEOWNERS', '.github//CODEOWNERS',
    ):
        assert guard.private_path(path), path


@pytest.mark.parametrize(('mode', 'contents', 'allowed'), [
    (b'100644', b'# Synthetic ownership rules\n', True),
    (b'100644', b'\xff', False),
    (b'100644', b'synthetic\0binary', False),
    (b'120000', b'../other', False),
    (b'160000', b'', False),
])
def test_codeowners_exception_preserves_git_object_validation(mode, contents, allowed):
    raw_path = b'.github/CODEOWNERS'

    def read_blob(*args):
        assert mode == b'100644'
        assert args == ('cat-file', 'blob', 'synthetic-object')
        return contents

    blocked, invalid_example = guard.verify_entries(
        [(raw_path, mode, b'synthetic-object')], read_blob,
    )
    assert blocked == (set() if allowed else {raw_path})
    assert not invalid_example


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


@pytest.mark.parametrize(('chmod', 'expected_mode'), [('-x', '100644'), ('+x', '100755')])
def test_real_codeowners_blob_respects_current_public_path_policy(repo, chmod, expected_mode):
    folder, base = repo
    name = '.github/CODEOWNERS'
    candidate = Path(guard.__file__).resolve().parents[1] / name
    target = folder / name
    target.parent.mkdir()
    target.write_bytes(candidate.read_bytes())
    git(folder, 'add', name)
    git(folder, 'update-index', f'--chmod={chmod}', name)
    git(folder, 'commit', '-qm', 'track CODEOWNERS example')

    mode, kind, *_ = git(folder, 'ls-tree', 'HEAD', '--', name).split()
    assert (mode, kind) == (expected_mode, 'blob')
    result = invoke(folder, base)
    assert result.returncode == 0, result.stdout + result.stderr


def test_codeowners_covers_execution_paths_and_preserves_rule_order(repo):
    folder, _ = repo
    source = Path(guard.__file__).resolve().parents[1] / '.github/CODEOWNERS'
    rules = [line.split() for line in source.read_text(encoding='utf-8').splitlines()
             if line.strip() and not line.lstrip().startswith('#')]
    assert all(owners == ['@Stockrec85'] for _, *owners in rules)
    patterns = [rule[0] for rule in rules]
    assert len(patterns) == len(set(patterns))

    # Match each simple pattern separately so Git's directory pruning cannot hide later rules.
    expected = {
        'scripts/check_public_paths.py': '/scripts/check_public_paths.py',
        'scripts/future/helper.py': '/scripts/',
        'Scripts/future/helper.py': '',
        'conftest.py': '**/conftest.py',
        'tests/conftest.py': '**/conftest.py',
        'tests/Conftest.py': '',
        'src/future/conftest.py': '**/conftest.py',
        'pytest/__init__.py': '/pytest/',
        'Pytest/__init__.py': '',
        'pytest.py': '/pytest.py',
        'future_entry.py': '/*.py',
        'future_entry.PY': '',
        'pytest.ini': '/pytest.ini',
        '.gitleaks.toml': '/.gitleaks.toml',
        'src/example.py': '',
        'tests/test_ingestion.py': '',
        'docs/extra.md': '',
        'other/Scripts/future.py': '',
    }
    for repository_setting in ('false', 'true'):
        git(folder, 'config', 'core.ignorecase', repository_setting)
        actual = dict.fromkeys(expected, '')
        for pattern in patterns:
            (folder / '.gitignore').write_text(pattern + '\n', encoding='utf-8')
            result = subprocess.run(
                ['git', '-C', str(folder), '-c', 'core.ignorecase=false',
                 'check-ignore', '--no-index', '--stdin'],
                input='\n'.join(expected) + '\n', text=True, capture_output=True, check=False,
            )
            assert result.returncode in (0, 1), result.stderr
            for path in result.stdout.splitlines():
                actual[path] = pattern
        assert actual == expected


@pytest.mark.parametrize(('path', 'contents'), [
    ('policy/required-tests.txt', 'tests/synthetic.py::test_example\n'),
    ('policy/skip-policy.json', '{}\n'),
])
def test_evidence_policy_exact_files_pass_the_git_path_guard(repo, path, contents):
    folder, base = repo
    candidate = folder / path
    candidate.parent.mkdir()
    candidate.write_text(contents, encoding='utf-8')
    git(folder, 'add', path)
    result = invoke(folder, base)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize('path', [
    'policy/unapproved.txt', 'policy/unapproved.json', 'policy/sub/required-tests.txt',
    'policy/sub/skip-policy.json', 'other/policy/required-tests.txt',
    'policy/REQUIRED-tests.txt', 'Policy/skip-policy.json',
    'policy/private/required-tests.txt', 'policy/snapshot/skip-policy.json',
])
def test_evidence_policy_neighbor_paths_remain_blocked(path):
    assert guard.private_path(path)


@pytest.mark.parametrize(('mode', 'contents'), [
    (b'100644', b'\xff'),
    (b'100644', b'synthetic\x00text'),
    (b'120000', b'file-link'),
    (b'160000', b''),
])
def test_evidence_policy_exceptions_preserve_blob_guards(mode, contents):
    paths = {b'policy/required-tests.txt', b'policy/skip-policy.json'}

    def read_blob(*args):
        assert mode == b'100644'
        return contents

    blocked, invalid_example = guard.verify_entries(
        [(path, mode, b'synthetic-blob') for path in paths], read_blob,
    )
    assert blocked == paths
    assert not invalid_example


def test_evidence_policy_and_test_codeowners_are_exact(repo):
    folder, _ = repo
    source = Path(guard.__file__).resolve().parents[1] / '.github/CODEOWNERS'
    paths = ('tests/test_regression_evidence.py', 'policy/required-tests.txt', 'policy/skip-policy.json')
    rules = [line.split() for line in source.read_text(encoding='utf-8').splitlines()
             if line.strip() and not line.lstrip().startswith('#')]
    expected = dict.fromkeys(paths, '@Stockrec85') | {
        'scripts/verify_regression_evidence.py': '@Stockrec85',
        'tests/sub/test_regression_evidence.py': None,
        'tests/TEST_regression_evidence.py': None,
        'policy/sub/skip-policy.json': None,
        'policy/Required-tests.txt': None,
        'policy/unapproved.json': None,
    }
    actual = dict.fromkeys(expected)
    for pattern, owner in rules:
        (folder / '.gitignore').write_text(pattern + '\n', encoding='utf-8')
        result = subprocess.run(
            ['git', '-C', str(folder), '-c', 'core.ignorecase=false',
             'check-ignore', '--no-index', '--stdin'],
            input='\n'.join(expected) + '\n', text=True, capture_output=True, check=False,
        )
        assert result.returncode in (0, 1), result.stderr
        for path in result.stdout.splitlines():
            actual[path] = owner
    assert actual == expected
    assert all(['/' + path, '@Stockrec85'] in rules for path in paths)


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


def test_full_history_rejects_files_deleted_from_a_separate_ref(repo):
    folder, base = repo
    git(folder, 'checkout', '-qb', 'other-ref')
    (folder / 'capture.raw').write_text('synthetic\n')
    git(folder, 'add', '.')
    git(folder, 'commit', '-qm', 'add fixture')
    git(folder, 'rm', 'capture.raw')
    git(folder, 'commit', '-qm', 'remove fixture')
    git(folder, 'checkout', '-q', '--detach', base)
    assert invoke(folder).returncode == 0
    assert invoke(folder, '--all-history').returncode == 1


@pytest.mark.parametrize('kind', ['binary', 'symlink'])
def test_rejects_non_source_objects_under_allowed_extensions(repo, kind):
    folder, base = repo
    path = folder / 'allowed.py'
    if kind == 'binary':
        path.write_bytes(b'synthetic\0binary')
    else:
        try:
            path.symlink_to('missing-relative-target')
        except OSError:
            pytest.skip('symlink creation unavailable')
    git(folder, 'add', '-f', 'allowed.py')
    git(folder, 'commit', '-qm', 'add disguised artifact')
    git(folder, 'rm', 'allowed.py')
    git(folder, 'commit', '-qm', 'remove disguised artifact')
    assert invoke(folder).returncode == 0
    assert invoke(folder, base).returncode == 1


def security_scan(folder, base, env=None):
    script = Path(guard.__file__).with_name('check_repository_security.py')
    return subprocess.run([sys.executable, str(script), '--base', base], cwd=folder,
                          env=env, text=True, capture_output=True, check=False)


@pytest.mark.parametrize('event_base', ['', '0' * 40, '1' * 40, 'HEAD^'])
def test_security_fallback_checks_all_commits_when_event_base_is_unusable(repo, event_base):
    folder, _ = repo
    (folder / 'capture.raw').write_text('synthetic\n')
    git(folder, 'add', '.')
    git(folder, 'commit', '-qm', 'add private artifact')
    git(folder, 'rm', 'capture.raw')
    git(folder, 'commit', '-qm', 'remove private artifact')
    result = security_scan(folder, event_base)
    assert result.returncode == 1
    assert 'full accessible history (3 commits)' in result.stdout
    assert 'non-public artifact path' in result.stdout


def test_security_scan_rejects_shallow_checkouts(repo, tmp_path):
    folder, base = repo
    (folder / 'tracked.md').write_text('second commit\n')
    git(folder, 'add', '.')
    git(folder, 'commit', '-qm', 'second commit')
    clone = tmp_path / 'shallow'
    git(folder, 'clone', '-q', '--depth=1', folder.as_uri(), str(clone))
    result = security_scan(clone, base)
    assert result.returncode == 1
    assert 'Full Git checkout required' in result.stdout


def test_gitleaks_detects_intermediate_secret_without_exposing_value(repo):
    if not shutil.which('gitleaks'):
        pytest.skip('Gitleaks is installed and required by CI')
    folder, base = repo
    # Build a deterministic synthetic marker without storing a token literal in this source file.
    marker = 'ghp' + '_' + '6FY1n7bE0HYqB3QKS8jp1XzT4R9d7Y7fd53N'
    note = folder / 'note.md'
    note.write_text(f'synthetic token = {marker}\n')
    git(folder, 'add', '.')
    git(folder, 'commit', '-qm', 'add synthetic token')
    note.write_text('safe note\n')
    git(folder, 'add', '.')
    git(folder, 'commit', '-qm', 'remove synthetic token')
    cleared = git(folder, 'rev-parse', 'HEAD')
    note.write_text('unrelated follow-up\n')
    git(folder, 'add', '.')
    git(folder, 'commit', '-qm', 'safe follow-up')

    for event_base in (base, '0' * 40):
        result = security_scan(folder, event_base)
        assert result.returncode == 1
        assert 'Gitleaks detected' in result.stdout
        assert marker not in result.stdout + result.stderr

    result = security_scan(folder, cleared)
    assert result.returncode == 0, result.stdout
    assert 'incoming history (1 commits)' in result.stdout
    assert 'Gitleaks passed' in result.stdout

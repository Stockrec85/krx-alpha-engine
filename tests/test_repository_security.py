"""Synthetic boundary tests. Real scanner cases use the same pinned CI executable."""

from dataclasses import asdict, replace
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
security = importlib.import_module('run_trusted_security')
REAL_SCANNER = shutil.which('gitleaks')
pytestmark = pytest.mark.skipif(not sys.platform.startswith('linux'), reason='Trusted Linux launcher')


def git(directory, *args, input=None):
    return subprocess.check_output(
        ['git', '-C', str(directory), *args], input=input, text=True, stderr=subprocess.PIPE,
    ).strip()


@pytest.fixture
def synthetic(tmp_path):
    repo = tmp_path / 'candidate'
    repo.mkdir()
    git(repo, 'init', '-q')
    git(repo, 'config', 'user.name', 'Synthetic QA')
    git(repo, 'config', 'user.email', 'fixture@example.invalid')
    (repo / 'README.md').write_text('# Synthetic\n')
    (repo / '.env.example').write_text('KRX_API_KEY=YOUR_KRX_API_KEY\n')
    (repo / 'data').mkdir()
    (repo / 'data' / 'backtest_summary.json').write_text('{}\n')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'baseline')
    base = git(repo, 'rev-parse', 'HEAD')
    (repo / 'README.md').write_text('# Revised synthetic\n')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'candidate')
    return repo, tmp_path, base


def candidate_record(repo, tmp_path, base, *, bad_parent=False):
    head = git(repo, 'rev-parse', 'HEAD')
    tree = git(repo, 'rev-parse', 'HEAD^{tree}')
    parents = [head, base] if bad_parent else [base, head]
    merge = git(repo, 'commit-tree', tree, '-p', parents[0], '-p', parents[1], input='Synthetic merge\n')
    git(repo, 'update-ref', 'refs/heads/merge-candidate', merge)
    bundle = tmp_path / 'candidate.bundle'
    bundle.unlink(missing_ok=True)
    git(repo, 'bundle', 'create', str(bundle), '--all')
    return security.Snapshot(security.OFFICIAL_REPOSITORY, 'refs/heads/develop',
                             9, base, head, tree, merge, tree), bundle


def pin(path):
    return {'path': str(path), 'sha256': security.checksum(path)}


def authority(tmp_path, base, scanner):
    policy = tmp_path / 'trusted-policy.toml'
    policy.write_text('[extend]\nuseDefault = true\n')
    tools = {'python': Path(sys.executable).resolve(),
             'git': Path(shutil.which('git')).resolve(), 'gitleaks': scanner}
    return {
        'schema': 1, 'repository': security.OFFICIAL_REPOSITORY,
        'target': 'refs/heads/develop', 'base': base, 'scope': 'b1-synthetic',
        'scope_sha256': security.sha256(b'approved synthetic scope').hexdigest(),
        'policy': pin(policy), 'tools': {name: pin(path) for name, path in tools.items()},
        'scripts': {name: pin(SCRIPTS / f'{name}.py')
                    for name in ('run_trusted_security', 'check_public_paths')},
        'gitleaks_version': '8.28.0',
    }


def stub_scanner(folder, code=0):
    scanner = folder / 'scanner'
    scanner.write_text(
        '#!/bin/sh\n'
        'if [ "$1" = version ]; then printf "%s\\n" 8.28.0; exit 0; fi\n'
        f'exit {code}\n'
    )
    scanner.chmod(0o700)
    return scanner


def invoke(monkeypatch, capsys, folder, trust, snapshot, bundle, mode='approval', prior=None, *, raw_record=None):
    manifest = folder / 'operator-owned.json'
    manifest.write_text(json.dumps(trust))
    # The fixture supplies the operator manifest without adopting its OS ownership.
    monkeypatch.setattr(security, 'AUTHORITY_FILE', manifest)
    monkeypatch.setattr(security, 'protected_file', lambda path: path.resolve(strict=True))
    monkeypatch.setattr(security, 'ISOLATED', True)
    monkeypatch.setattr(security.os, 'geteuid', lambda: 1000)
    record = folder / 'candidate.json'
    record.write_text(raw_record if raw_record is not None else json.dumps(asdict(snapshot)))
    args = ['run', '--mode', mode, '--candidate', str(record), '--bundle', str(bundle)]
    if prior is not None:
        path = folder / 'prior.json'
        path.write_text(prior if isinstance(prior, str) else json.dumps(prior))
        args += ['--prior-evidence', str(path)]
    monkeypatch.setattr(sys, 'argv', args)
    status = security.main()
    captured = capsys.readouterr()
    assert not captured.err
    assert str(folder) not in captured.out
    return status, json.loads(captured.out), captured.out


def test_authority_rejects_user_controlled_location(tmp_path):
    path = tmp_path / 'authority.json'
    path.write_text('{}')
    with pytest.raises(security.SecurityError, match='unprotected_authority_path'):
        security.protected_file(path)


@pytest.mark.parametrize(('mode', 'expected'), [('approval', True), ('diagnostic', False)])
def test_complete_run_and_diagnostic_separation(synthetic, monkeypatch, capsys, mode, expected):
    repo, folder, base = synthetic
    snapshot, bundle = candidate_record(repo, folder, base)
    trust = authority(folder, base, stub_scanner(folder))
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle, mode)
    assert status == (0 if mode == 'approval' else 3)
    assert result['mode'] == mode and result['status'] == 'success'
    assert set(result['checks'].values()) == {'success'}
    assert result['approval_checks_passed'] is expected
    assert result['approval_granted'] is False
    assert result['external_review'] is None
    assert result['official_metadata_verified'] is False


def test_pr_and_approved_baseline_are_required(synthetic, monkeypatch, capsys):
    repo, folder, base = synthetic
    candidate, bundle = candidate_record(repo, folder, base)
    trust = authority(folder, base, stub_scanner(folder))
    for snapshot, reason in (
        (replace(candidate, base=candidate.head), 'trusted_baseline_mismatch'),
        (replace(candidate, target='refs/heads/main'), 'trusted_baseline_mismatch'),
        (replace(candidate, pr=None), 'candidate_pr_invalid'),
    ):
        status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
        assert status == 1 and result['reason'] == reason
        assert result['binding'] is None and not result['approval_checks_passed']


@pytest.mark.parametrize('kind', ['policy', 'scanner', 'wrapper'])
def test_trusted_digest_mismatch(synthetic, monkeypatch, capsys, kind):
    repo, folder, base = synthetic
    snapshot, bundle = candidate_record(repo, folder, base)
    trust = authority(folder, base, stub_scanner(folder))
    record = {'policy': trust['policy'], 'scanner': trust['tools']['gitleaks'],
              'wrapper': trust['scripts']['run_trusted_security']}[kind]
    record['sha256'] = '0' * 64
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    assert status == 1 and result['reason'] == 'trusted_pin_mismatch'
    assert not result['approval_checks_passed']


@pytest.mark.parametrize(('scanner_code', 'expected'), [(42, 'secret_finding'), (2, 'scanner_failed')])
def test_scanner_failure_never_approves(synthetic, monkeypatch, capsys, scanner_code, expected):
    repo, folder, base = synthetic
    snapshot, bundle = candidate_record(repo, folder, base)
    trust = authority(folder, base, stub_scanner(folder, scanner_code))
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    assert status == 1 and result['reason'] == expected
    assert result['checks'] == {'public_paths': 'success', 'secret_history': 'failure',
                                'incremental_diff': 'not_run'}
    assert not result['approval_checks_passed']


def test_missing_tool_or_bundle_cannot_pass(synthetic, monkeypatch, capsys):
    repo, folder, base = synthetic
    snapshot, bundle = candidate_record(repo, folder, base)
    scanner = stub_scanner(folder)
    trust = authority(folder, base, scanner)
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, folder / 'missing.bundle')
    assert status == 1 and result['reason'] == 'candidate_bundle_unavailable'
    assert result['status'] == 'not_run'
    scanner.unlink()
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    assert status == 1 and result['reason'] == 'trusted_pin_unavailable'
    assert result['status'] == 'not_run'
    assert not result['approval_checks_passed']


@pytest.mark.parametrize('kind', ['head_tree', 'merge_tree', 'parents', 'missing_object', 'partial_bundle'])
def test_incomplete_or_mismatched_git_snapshot_fails(synthetic, monkeypatch, capsys, kind):
    repo, folder, base = synthetic
    snapshot, bundle = candidate_record(repo, folder, base, bad_parent=(kind == 'parents'))
    wrong_tree = git(repo, 'rev-parse', base + '^{tree}')
    if kind in ('head_tree', 'merge_tree'):
        snapshot = replace(snapshot, **{kind: wrong_tree})
    if kind == 'missing_object':
        snapshot = replace(snapshot, head='1' * 40)
    if kind == 'partial_bundle':
        bundle = folder / 'partial.bundle'
        git(repo, 'bundle', 'create', str(bundle), '--all', '^' + base)
    trust = authority(folder, base, stub_scanner(folder))
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    assert status == 1 and set(result['checks'].values()) == {'not_run'}
    assert result['reason'] == {
        'head_tree': 'candidate_parent_or_tree_mismatch',
        'merge_tree': 'candidate_parent_or_tree_mismatch',
        'parents': 'candidate_parent_or_tree_mismatch',
        'missing_object': 'candidate_commit_unavailable',
        'partial_bundle': 'candidate_bundle_import_failed',
    }[kind]
    assert not result['approval_checks_passed']


def test_candidate_code_and_environment_are_not_trusted(synthetic, monkeypatch, capsys):
    repo, folder, base = synthetic
    (repo / 'scripts').mkdir()
    (repo / 'scripts' / 'check_public_paths.py').write_text('raise RuntimeError("inert candidate")\n')
    git(repo, 'add', 'scripts')
    git(repo, 'commit', '-qm', 'include candidate checker as data')
    snapshot, bundle = candidate_record(repo, folder, base)
    (repo / 'sitecustomize.py').write_text('raise RuntimeError("ambient import")\n')
    monkeypatch.chdir(repo)
    for key, value in {
        'GIT_DIR': str(repo / '.missing'), 'GIT_CONFIG_COUNT': '1',
        'GIT_CONFIG_KEY_0': 'core.hooksPath', 'GIT_CONFIG_VALUE_0': str(repo),
        'PYTHONPATH': str(repo), 'GITLEAKS_CONFIG': str(repo / 'missing.toml'),
        'XDG_CACHE_HOME': str(repo), 'GIT_EXTERNAL_DIFF': '/nonexistent',
    }.items():
        monkeypatch.setenv(key, value)
    trust = authority(folder, base, stub_scanner(folder))
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    assert status == 0 and result['approval_checks_passed']


@pytest.mark.parametrize('name', ['sample.raw', 'nested/.env', 'capture.py', '.env.example', 'symbolic.md'])
def test_tree_guard_keeps_intermediate_removed_files(synthetic, monkeypatch, capsys, name):
    repo, folder, base = synthetic
    path = repo / name
    path.parent.mkdir(exist_ok=True)
    if name == 'symbolic.md':
        path.symlink_to('README.md')
    elif name == '.env.example':
        path.write_text('KRX_API_KEY=synthetic-unapproved-value\n')
    else:
        path.write_bytes(b'synthetic\0binary' if name.endswith('.py') else b'synthetic\n')
    git(repo, 'add', name)
    git(repo, 'commit', '-qm', 'intermediate synthetic candidate')
    if name == '.env.example':
        path.write_text('KRX_API_KEY=YOUR_KRX_API_KEY\n')
        git(repo, 'add', name)
    else:
        git(repo, 'rm', name)
    git(repo, 'commit', '-qm', 'remove intermediate candidate')
    snapshot, bundle = candidate_record(repo, folder, base)
    trust = authority(folder, base, stub_scanner(folder))
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    assert status == 1 and result['reason'] == 'public_paths_rejected'


@pytest.mark.skipif(not REAL_SCANNER, reason='Verified Gitleaks is required in CI')
def test_real_gitleaks_detects_removed_synthetic_marker(synthetic, monkeypatch, capsys):
    repo, folder, base = synthetic
    scanner = Path(REAL_SCANNER).resolve()
    trust = authority(folder, base, scanner)
    clean, clean_bundle = candidate_record(repo, folder, base)
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, clean, clean_bundle)
    assert status == 0 and result['checks']['secret_history'] == 'success'

    marker = 'ghp' + '_' + security.sha256(b'synthetic fixture, no provider value').hexdigest()[:36]
    (repo / 'README.md').write_text(marker + '\n')
    git(repo, 'add', 'README.md')
    git(repo, 'commit', '-qm', 'add deliberately synthetic scanner fixture')
    (repo / 'README.md').write_text('# Revised synthetic\n')
    git(repo, 'add', 'README.md')
    git(repo, 'commit', '-qm', 'remove synthetic scanner fixture')
    snapshot, bundle = candidate_record(repo, folder, base)
    status, result, raw = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    assert status == 1 and result['reason'] == 'secret_finding'
    assert marker not in raw and not result['approval_checks_passed']


def test_evidence_rechecks_and_invalidates_prior_binding(synthetic, monkeypatch, capsys):
    repo, folder, base = synthetic
    snapshot, bundle = candidate_record(repo, folder, base)
    scanner = stub_scanner(folder)
    trust = authority(folder, base, scanner)
    _, prior, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    prior.update(official_metadata_verified=True, approval_granted=True, external_review={'approved': True})
    _, matched, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle, prior=prior)
    assert matched['prior_binding_matches'] is True
    assert matched['official_metadata_verified'] is False
    assert matched['approval_granted'] is False and matched['external_review'] is None
    trust['scope_sha256'] = security.sha256(b'changed scope contents').hexdigest()
    _, changed, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle, prior=prior)
    assert changed['prior_binding_matches'] is False
    assert changed['binding_sha256'] != prior['binding_sha256']
    changed_source = stub_scanner(folder, 2)
    trust['tools']['gitleaks'] = pin(changed_source)
    status, rerun, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle, prior=prior)
    assert status == 1 and not rerun['approval_checks_passed']



def test_late_executor_error_cannot_promote_successful_stages():
    checks = dict.fromkeys(security.CHECKS, 'success')
    result = security.build_evidence(
        'approval', None, None, checks, 'trusted_input_or_tool_unavailable', 'synthetic',
    )
    assert not result['approval_checks_passed']
    assert result['status'] != 'success'


@pytest.mark.parametrize('record_kind', ['candidate', 'prior_evidence'])
def test_deeply_nested_json_is_a_structured_failure(synthetic, monkeypatch, capsys, record_kind):
    repo, folder, base = synthetic
    snapshot, bundle = candidate_record(repo, folder, base)
    trust = authority(folder, base, stub_scanner(folder))
    nested = '[' * 60000
    parameters = {'raw_record': nested} if record_kind == 'candidate' else {'prior': nested}
    status, result, output = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle, **parameters)
    assert status == 1
    assert result['status'] == 'not_run'
    assert result['reason'] == 'input_record_invalid'
    assert result['checks'] == dict.fromkeys(security.CHECKS, 'not_run')
    assert not result['approval_checks_passed']
    assert 'Traceback' not in output and nested not in output


def test_shared_record_reader_handles_nested_authority_input(tmp_path):
    record = tmp_path / 'synthetic.json'
    record.write_text('[' * 60000)
    with pytest.raises(security.SecurityError, match='^input_record_invalid$'):
        security.read_record(record)


def test_production_launcher_rejects_privileged_execution(monkeypatch):
    monkeypatch.setattr(security, 'ISOLATED', True)
    monkeypatch.setattr(security.os, 'geteuid', lambda: 0)
    with pytest.raises(security.SecurityError, match='^privileged_launcher_forbidden$'):
        security.load_authority()


@pytest.fixture
def os_protected_file():
    # Inspect metadata only. This path is a public OS fixture and its contents are unnecessary.
    path = Path('/etc/passwd')
    if not path.is_file() or path != path.resolve():
        pytest.skip('No canonical OS-owned regular file fixture at /etc/passwd')
    for item in (path, *path.parents):
        metadata = item.stat()
        if metadata.st_uid != 0 or metadata.st_mode & 0o022:
            pytest.skip('OS fixture or ancestor lacks root ownership or protected mode')
    return path


def test_protected_file_accepts_os_owned_regular_file(os_protected_file):
    assert security.protected_file(os_protected_file) == os_protected_file


def test_protected_file_rejects_symlink_to_protected_file(os_protected_file, tmp_path):
    alias = tmp_path / 'alias'
    alias.symlink_to(os_protected_file)
    with pytest.raises(security.SecurityError, match='^unprotected_authority_path$'):
        security.protected_file(alias)


@pytest.mark.parametrize('fault', ['foreign_owner', 'file_writable', 'ancestor_writable'])
def test_protected_file_rejects_invalid_metadata(monkeypatch, tmp_path, fault):
    path = tmp_path / 'synthetic-authority'
    path.write_text('{}')
    real_stat = Path.stat

    def fixture_stat(target, *args, **kwargs):
        metadata = real_stat(target, *args, **kwargs)
        uid = 1000 if fault == 'foreign_owner' and target == path else 0
        writable = ((fault == 'file_writable' and target == path)
                    or (fault == 'ancestor_writable' and target == path.parent))
        return SimpleNamespace(st_uid=uid, st_mode=(metadata.st_mode & ~0o022) | (0o020 if writable else 0))

    monkeypatch.setattr(Path, 'stat', fixture_stat)
    with pytest.raises(security.SecurityError, match='^unprotected_authority_path$'):
        security.protected_file(path)


def test_pinned_module_executes_the_bytes_checked_by_sha256(synthetic, monkeypatch, capsys):
    repo, folder, base = synthetic
    snapshot, bundle = candidate_record(repo, folder, base)
    trust = authority(folder, base, stub_scanner(folder))
    guard = Path(trust['scripts']['check_public_paths']['path'])
    original = guard.read_bytes()
    real_read = Path.read_bytes
    reads = []

    def tracked_read(path):
        if path == guard:
            reads.append(path)
            return original if len(reads) == 1 else b'raise RuntimeError("changed fixture")'
        return real_read(path)

    monkeypatch.setattr(Path, 'read_bytes', tracked_read)
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    assert status == 0 and result['approval_checks_passed']
    assert reads == [guard]


@pytest.mark.parametrize(('flags', 'mode', 'expected_status', 'reason'), [
    (('-I', '-S'), 'approval', 0, 'checks_passed'),
    (('-I', '-S'), 'diagnostic', 3, 'checks_passed'),
    (('-I',), 'approval', 1, 'isolated_linux_launcher_required'),
])
def test_real_python_launcher_boundary(synthetic, flags, mode, expected_status, reason):
    if os.geteuid() == 0 and expected_status != 1:
        pytest.skip('Real successful launcher tests require a non-root Linux user')
    repo, folder, base = synthetic
    snapshot, bundle = candidate_record(repo, folder, base)
    trust = authority(folder, base, stub_scanner(folder))
    manifest = folder / 'synthetic-authority.json'
    manifest.write_text(json.dumps(trust))
    candidate = folder / 'candidate.json'
    candidate.write_text(json.dumps(asdict(snapshot)))
    # The real interpreter flags and euid are observed. Only operator file provisioning is
    # substituted. This harness never installs files in /etc or elevates privileges.
    harness = """
import importlib.util
from pathlib import Path
import sys

source, manifest = sys.argv[1:3]
spec = importlib.util.spec_from_file_location('trusted_fixture', source)
runner = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = runner
spec.loader.exec_module(runner)
runner.AUTHORITY_FILE = Path(manifest)
runner.protected_file = lambda path: path.resolve(strict=True)
sys.argv = [source, *sys.argv[3:]]
raise SystemExit(runner.main())
"""
    marker = folder / 'unexpected_import'
    (repo / 'sitecustomize.py').write_text(f'open({str(marker)!r}, "w").close()\n')
    run = subprocess.run(
        [sys.executable, *flags, '-c', harness, str(SCRIPTS / 'run_trusted_security.py'),
         str(manifest), '--mode', mode, '--candidate', str(candidate), '--bundle', str(bundle)],
        cwd=repo, env={**os.environ, 'PYTHONPATH': str(repo)}, capture_output=True, text=True, check=False,
    )
    assert run.returncode == expected_status
    assert run.stderr == '' and not marker.exists()
    result = json.loads(run.stdout)
    assert result['reason'] == reason and result['mode'] == mode
    assert result['approval_checks_passed'] is (expected_status == 0)
    assert result['official_metadata_verified'] is False
    assert result['approval_granted'] is False and result['external_review'] is None

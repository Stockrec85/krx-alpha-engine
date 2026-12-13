"""Synthetic boundary tests. Real scanner cases use the same pinned CI executable."""

from dataclasses import asdict, replace
import importlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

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


def invoke(monkeypatch, capsys, folder, trust, snapshot, bundle, mode='approval', prior=None):
    manifest = folder / 'operator-owned.json'
    manifest.write_text(json.dumps(trust))
    # The fixture supplies the operator manifest without adopting its OS ownership.
    monkeypatch.setattr(security, 'AUTHORITY_FILE', manifest)
    monkeypatch.setattr(security, 'protected_file', lambda path: path.resolve(strict=True))
    monkeypatch.setattr(security, 'ISOLATED', True)
    record = folder / 'candidate.json'
    record.write_text(json.dumps(asdict(snapshot)))
    args = ['run', '--mode', mode, '--candidate', str(record), '--bundle', str(bundle)]
    if prior is not None:
        path = folder / 'prior.json'
        path.write_text(json.dumps(prior))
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
    assert status == 0
    assert set(result['checks'].values()) == {'success'}
    assert result['approval_checks_passed'] is expected
    assert result['approval_granted'] is False
    assert result['external_review'] is None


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
    assert status == 1 and result['status'] == 'not_run'
    scanner.unlink()
    status, result, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle)
    assert status == 1 and result['status'] == 'not_run'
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
    _, matched, _ = invoke(monkeypatch, capsys, folder, trust, snapshot, bundle, prior=prior)
    assert matched['prior_binding_matches'] is True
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

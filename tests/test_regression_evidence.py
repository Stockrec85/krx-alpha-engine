"""PM18-B contract and Linux supervisor regressions using synthetic data."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import verify_regression_evidence as verifier


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()


def write(path, value):
    path.write_bytes((json.dumps(value, sort_keys=True) + '\n').encode())
    return digest(path)


def digest(path):
    return verifier.hash_bytes(path.read_bytes())


def stamp(value):
    return value.isoformat().replace('+00:00', 'Z')


@pytest.fixture
def execution(tmp_path):
    repo = tmp_path / 'trusted'
    repo.mkdir()
    git(repo, 'init', '-q')
    git(repo, 'config', 'user.name', 'Synthetic QA')
    git(repo, 'config', 'user.email', 'fixture@example.invalid')
    git(repo, 'config', 'core.filemode', 'true')
    paths = SimpleNamespace(**{
        name: tmp_path / name for name in (
            'authority', 'approval', 'observation', 'receipt', 'resources', 'runner',
            'supervision', 'results', 'log',
        )
    })
    paths.repository = repo
    manifest, skip_path = (repo / verifier.MANIFEST, repo / verifier.SKIP_POLICY)
    manifest.parent.mkdir()
    manifest.write_bytes(b'tests/test_example.py::test_one[\\x12]\n')
    skip = {'schema_version': 1, 'exceptions': []}
    write(skip_path, skip)

    def commit():
        git(repo, 'add', '--', 'policy')
        git(repo, 'commit', '--allow-empty', '-qm', 'Synthetic policy')
        return git(repo, 'rev-parse', 'HEAD'), git(repo, 'rev-parse', 'HEAD^{tree}')

    sha, tree = commit()
    now = datetime.now(timezone.utc)
    paths.runner.write_bytes(b"print('synthetic')\n")
    paths.log.write_bytes(b'synthetic\n')
    resources = {'schema_version': 1, 'policy_id': 'synthetic-limits', 'scope': 'linux-process-group',
                 'input_bytes': 262144, 'output_bytes': 8192, 'timeout_seconds': 10,
                 'address_space_bytes': 128 * 1024**2, 'max_user_processes': 1000}
    resource_hash = write(paths.resources, resources)
    environment = {'os': 'synthetic-linux', 'architecture': 'synthetic-arch', 'fingerprint_sha256': 'a' * 64}
    tools = [{'name': 'fixture', 'version': '1', 'sha256': 'b' * 64}]
    required = manifest.read_text().splitlines()
    identity = {
        'schema_version': 1, 'repository': verifier.REPOSITORY,
        'candidate_commit': sha, 'candidate_tree': tree, 'trusted_baseline_commit': sha,
        'runner_sha256': digest(paths.runner), 'policy_sha256': digest(skip_path),
        'test_manifest_sha256': digest(manifest), 'environment': environment,
    }
    approval = identity | {
        'required_test_ids': required.copy(), 'approved_new_test_ids': [], 'approved_skips': [],
        'expected_tools': tools, 'approved_by': 'fixture-owner',
        'approval_scope': {'purpose': 'g1-b3-regression', 'ref': 'refs/heads/develop',
                           'valid_from': stamp(now - timedelta(minutes=1)),
                           'valid_until': stamp(now + timedelta(minutes=1)),
                           'approval_reference': 'synthetic-only'},
        'resource_policy': {'policy_id': resources['policy_id'], 'policy_sha256': resource_hash},
    }
    times = {'started_at': stamp(now - timedelta(seconds=3)), 'finished_at': stamp(now - timedelta(seconds=1))}
    results = {'collected_test_ids': required, 'test_results': [{'test_id': required[0], 'outcome': 'PASS'}]}
    receipt = identity | times | results | {
        'approval_reference': 'synthetic-only', 'resource_policy_sha256': resource_hash,
        'tools': tools, 'raw_log_sha256': digest(paths.log), 'execution_exit_code': 0,
        'limits_exceeded': False, 'producer': 'fixture-runner', 'separate_verifier': 'fixture-auditor',
    }
    supervision = times | {
        'schema_version': 1, 'runner_sha256': digest(paths.runner), 'resource_policy_sha256': resource_hash,
        'enforcement': 'linux-process-group', 'execution_exit_code': 0, 'limits_exceeded': False,
        'raw_log_sha256': digest(paths.log),
    }
    observed = {'environment': environment, 'tools': tools, 'observed_skip_conditions': {}}
    data = SimpleNamespace(paths=paths, approval=approval, receipt=receipt, results=results, now=now,
                           supervision=supervision, observed=observed, policy_commit=sha, commit=commit,
                           skip=skip, skip_path=skip_path, manifest=manifest, resources=resources)

    def write_contract():
        approval_hash = write(paths.approval, approval)
        authority_pin = write(paths.authority, {
            'schema_version': 1, 'approval_sha256': approval_hash, 'policy_commit': data.policy_commit,
        })
        receipt.setdefault('raw_result_sha256', write(paths.results, results))
        observation_pin = write(paths.observation, observed | {
            'schema_version': 1, 'approval_sha256': approval_hash,
            'receipt_sha256': write(paths.receipt, receipt),
            'supervisor_sha256': write(paths.supervision, supervision),
        })
        return authority_pin, observation_pin

    def verify():
        authority_pin, observation_pin = write_contract()
        return verifier.verify_evidence(paths, authority_pin, observation_pin, repo, data.now)

    data.write_contract, data.verify = write_contract, verify
    return data


def rejects(code, action):
    with pytest.raises(verifier.Rejected, match=f'^{code}$'):
        action()


def test_valid_contract_with_literal_escaped_node_id(execution):
    assert execution.verify() == execution.approval['candidate_commit']
    assert execution.approval['required_test_ids'] == [r'tests/test_example.py::test_one[\x12]']


@pytest.mark.parametrize(('document', 'field', 'value', 'reason'), [
    ('approval', 'schema_version', True, 'SCHEMA_UNSUPPORTED'),
    ('approval', 'schema_version', 2, 'SCHEMA_UNSUPPORTED'),
    ('approval', 'repository', 'wrong', 'SCOPE_MISMATCH'),
    ('approval', 'candidate_commit', 'bad', 'SCHEMA_INVALID'),
    ('approval', 'candidate_tree', 'e' * 40, 'SCOPE_MISMATCH'),
    ('approval', 'test_manifest_sha256', 'f' * 64, 'FINGERPRINT_MISMATCH'),
    ('approval', 'policy_sha256', 'f' * 64, 'FINGERPRINT_MISMATCH'),
    ('approval', 'runner_sha256', 'f' * 64, 'FINGERPRINT_MISMATCH'),
    ('approval', 'required_test_ids', [], 'REQUIRED_MISSING'),
    ('approval', 'required_test_ids', ['a', 'a'], 'TEST_IDS_MISMATCH'),
    ('approval', 'approved_new_test_ids', None, 'SCHEMA_INVALID'),
    ('approval', 'approved_by', None, 'SCHEMA_INVALID'),
    ('approval', 'unexpected', 'synthetic', 'SCHEMA_INVALID'),
    ('receipt', 'candidate_commit', 'e' * 40, 'SCOPE_MISMATCH'),
    ('receipt', 'candidate_tree', 'e' * 40, 'SCOPE_MISMATCH'),
    ('receipt', 'tools', [{'name': 'fixture', 'version': '2', 'sha256': 'b' * 64}], 'FINGERPRINT_MISMATCH'),
    ('receipt', 'tools', [{'name': 'fixture', 'version': '1', 'sha256': 'b' * 64},
                          {'name': 'fixture', 'version': '2', 'sha256': 'c' * 64}], 'SCHEMA_INVALID'),
    ('receipt', 'approval_reference', 'different', 'SCOPE_MISMATCH'),
    ('receipt', 'limits_exceeded', 'false', 'SCHEMA_INVALID'),
    ('receipt', 'limits_exceeded', True, 'RESOURCE_EXCEEDED'),
    ('receipt', 'execution_exit_code', 2, 'EXECUTION_FAILED'),
    ('receipt', 'raw_result_sha256', 'd' * 64, 'INTEGRITY_MISMATCH'),
    ('receipt', 'raw_log_sha256', 'd' * 64, 'INTEGRITY_MISMATCH'),
    ('receipt', 'producer', 'fixture-auditor', 'AUTHORITY_UNVERIFIED'),
    ('receipt', 'collected_test_ids', [], 'COLLECTION_EMPTY'),
    ('receipt', 'test_results', [], 'EXECUTION_MISSING'),
    ('supervision', 'enforcement', 'unavailable', 'RESOURCE_POLICY_UNAPPROVED'),
])
def test_contract_rejects_exact_reason(execution, document, field, value, reason):
    getattr(execution, document)[field] = value
    rejects(reason, execution.verify)


@pytest.mark.parametrize(('kind', 'reason'), [
    ('missing', 'REQUIRED_MISSING'), ('unapproved', 'TEST_NOT_APPROVED'),
    ('duplicate', 'TEST_IDS_MISMATCH'), ('extra-result', 'TEST_IDS_MISMATCH'),
    ('fail', 'TEST_RESULT_FAILED'), ('error', 'TEST_RESULT_FAILED'),
    ('skip', 'SKIP_NOT_APPROVED'), ('raw-disagreement', 'INTEGRITY_MISMATCH'),
])
def test_collection_and_execution_contract(execution, kind, reason):
    required = execution.approval['required_test_ids'][0]
    row = {'test_id': required, 'outcome': 'PASS'}
    receipt = execution.receipt
    if kind == 'missing':
        receipt['collected_test_ids'] = ['synthetic-extra']
    elif kind == 'unapproved':
        receipt['collected_test_ids'] = [required, 'synthetic-extra']
    elif kind == 'duplicate':
        receipt['test_results'] = [row, row | {'outcome': 'FAIL'}]
    elif kind == 'extra-result':
        receipt['test_results'] = [row, row | {'test_id': 'synthetic-extra'}]
    elif kind == 'raw-disagreement':
        execution.results['test_results'] = [row | {'outcome': 'ERROR'}]
    else:
        receipt['test_results'] = [row | {'outcome': kind.upper()}]
        if kind == 'skip':
            receipt['test_results'][0]['skip_condition_id'] = 'synthetic-condition'
    if kind != 'raw-disagreement':
        for key in execution.results:
            execution.results[key] = receipt[key]
    rejects(reason, execution.verify)


@pytest.mark.parametrize(('raw', 'reason'), [
    (b'{"a":{"nested":{"b":1,"b":2}}}', 'JSON_DUPLICATE_KEY'),
    (b'{"a":1,"a":2}', 'JSON_DUPLICATE_KEY'),
    (b'\xef\xbb\xbf{}', 'JSON_INVALID'),
    (b'{"a":"\xff"}', 'JSON_INVALID'),
    (b'{"a":NaN}', 'JSON_INVALID'),
    (b'{"a":1e999}', 'JSON_INVALID'),
    (b'{"a":123.5}', 'JSON_INVALID'),
    (b'{"a":' + b'9' * 5000 + b'}', 'JSON_INVALID'),
    (b'{}{}', 'JSON_INVALID'),
    (b'{"a":' + b'[' * 100 + b']' * 100 + b'}', 'RESOURCE_EXCEEDED'),
])
def test_strict_json_parser(raw, reason):
    rejects(reason, lambda: verifier.decode_json(raw))


@pytest.mark.parametrize(('raw', 'reason'), [
    (b'\xef\xbb\xbfa\n', 'POLICY_INVALID'), (b'a\r\n', 'POLICY_INVALID'),
    (b'\xff\n', 'POLICY_INVALID'), (b'a', 'POLICY_INVALID'), (b'\n', 'POLICY_INVALID'),
    (b'a\n\n', 'POLICY_INVALID'), (b'b\na\n', 'POLICY_INVALID'), (b'a\na\n', 'TEST_IDS_MISMATCH'),
])
def test_manifest_format(raw, reason):
    rejects(reason, lambda: verifier.manifest_ids(raw))


def test_policy_mode_is_checked_from_git_not_worktree(execution):
    execution.manifest.chmod(0o755)
    assert execution.verify()
    commit, tree = execution.commit()
    execution.policy_commit = commit
    execution.approval.update(candidate_commit=commit, candidate_tree=tree)
    execution.receipt.update(candidate_commit=commit, candidate_tree=tree)
    rejects('POLICY_INVALID', execution.verify)


def test_policy_mode_same_path_symlink_is_rejected(execution):
    execution.skip_path.unlink()
    execution.skip_path.symlink_to('required-tests.txt')
    execution.policy_commit, _ = execution.commit()
    rejects('POLICY_INVALID', execution.verify)


def test_candidate_policy_cannot_replace_anchored_policy(execution):
    execution.manifest.write_bytes(b'different\n')
    commit, tree = execution.commit()
    execution.approval.update(candidate_commit=commit, candidate_tree=tree)
    execution.receipt.update(candidate_commit=commit, candidate_tree=tree)
    rejects('FINGERPRINT_MISMATCH', execution.verify)


@pytest.mark.parametrize(('case', 'reason'), [
    ('future', 'SCOPE_MISMATCH'), ('expired', 'SCOPE_MISMATCH'),
    ('reverse', 'SCOPE_MISMATCH'), ('timeout', 'EXECUTION_TIMEOUT'),
    ('invalid-date', 'SCHEMA_INVALID'), ('ref', 'SCOPE_MISMATCH'),
])
def test_execution_and_approval_time_windows(execution, case, reason):
    scope = execution.approval['approval_scope']
    if case == 'future':
        scope['valid_from'] = stamp(execution.now + timedelta(seconds=1))
    elif case == 'expired':
        scope['valid_until'] = stamp(execution.now - timedelta(microseconds=1))
    elif case == 'ref':
        scope['ref'] = 'refs/heads/main'
    elif case == 'invalid-date':
        scope['valid_until'] = '2026-02-30T01:00:00Z'
    elif case == 'timeout':
        old = stamp(execution.now - timedelta(seconds=40))
        execution.receipt['started_at'] = execution.supervision['started_at'] = old
    else:
        end = stamp(execution.now - timedelta(seconds=4))
        execution.receipt['finished_at'] = execution.supervision['finished_at'] = end
    rejects(reason, execution.verify)


@pytest.mark.parametrize('expired', [False, True])
def test_skip_requires_scoped_approval_and_independent_condition(execution, expired):
    approval = execution.approval
    required = approval['required_test_ids'][0]
    until = stamp(execution.now - timedelta(seconds=2) if expired else execution.now)
    check = {'test_id': required, 'condition_id': 'synthetic-condition', 'valid_until': until}
    execution.skip['exceptions'] = [check | {
        'environment': approval['environment'], 'approved_by': 'fixture-owner',
        'approved_at': stamp(execution.now - timedelta(minutes=2)),
        'reason': 'synthetic exception', 'management_id': 'SYNTHETIC-01',
    }]
    policy_hash = write(execution.skip_path, execution.skip)
    commit, tree = execution.commit()
    execution.policy_commit = commit
    for record in (approval, execution.receipt):
        record.update(candidate_commit=commit, candidate_tree=tree, policy_sha256=policy_hash)
    approval['approved_skips'] = [check]
    result = {'test_id': required, 'outcome': 'SKIP', 'skip_condition_id': 'synthetic-condition'}
    execution.results['test_results'] = execution.receipt['test_results'] = [result]
    execution.observed['observed_skip_conditions'] = {required: 'synthetic-condition'}
    if expired:
        rejects('SKIP_NOT_APPROVED', execution.verify)
    else:
        assert execution.verify() == commit
        execution.observed['observed_skip_conditions'] = {}
        rejects('SKIP_NOT_APPROVED', execution.verify)


def test_explicitly_approved_new_id_can_be_executed(execution):
    new = 'tests/test_new.py::test_one'
    execution.approval['approved_new_test_ids'] = [new]
    execution.receipt['collected_test_ids'].append(new)
    execution.receipt['test_results'].append({'test_id': new, 'outcome': 'PASS'})
    assert execution.verify()


def test_authority_and_observation_pins_are_external(execution):
    paths = execution.paths
    authority, observation = execution.write_contract()
    call = lambda a, o: verifier.verify_evidence(paths, a, o, paths.repository, execution.now)
    rejects('AUTHORITY_UNVERIFIED', lambda: call(None, observation))
    rejects('AUTHORITY_UNVERIFIED', lambda: call(authority, '0' * 64))
    execution.observed['environment'] = execution.observed['environment'] | {'os': 'different'}
    rejects('FINGERPRINT_MISMATCH', execution.verify)


def test_missing_output_and_oversized_input_fail_closed(execution):
    paths = execution.paths
    authority, observation = execution.write_contract()
    verify = lambda: verifier.verify_evidence(paths, authority, observation, paths.repository, execution.now)
    paths.log.unlink()
    rejects('RESULT_UNAVAILABLE', verify)
    paths.log.write_bytes(b'x' * (execution.resources['output_bytes'] + 1))
    rejects('RESOURCE_EXCEEDED', verify)
    paths.authority.write_bytes(b'x' * (verifier.MAX_INPUT + 1))
    rejects('RESOURCE_EXCEEDED', verify)


def test_cli_success_is_contract_match_without_authority_claim(execution):
    authority, observation = execution.write_contract()
    args = ['verify', '--authority-sha256', authority, '--observation-sha256', observation]
    for key, path in vars(execution.paths).items():
        args.extend(('--' + key, str(path)))
    command = [sys.executable, '-I', '-S', '-B', verifier.__file__, *args]
    run = subprocess.run(command, capture_output=True)
    assert run.returncode == 0 and not run.stderr
    result = json.loads(run.stdout)
    assert result['reason'] == 'EVIDENCE_MATCHED' and result['contract_matched']
    assert result['official_metadata_verified'] is result['operational_approval'] is False
    approval = execution.paths.approval
    approval.write_bytes(b'{"sensitive-fixture-value":1,"sensitive-fixture-value":2}')
    new_pin = write(execution.paths.authority, {
        'schema_version': 1, 'approval_sha256': digest(approval), 'policy_commit': execution.policy_commit,
    })
    command[command.index('--authority-sha256') + 1] = new_pin
    run = subprocess.run(command, capture_output=True)
    assert run.returncode == 1 and not run.stderr
    assert json.loads(run.stdout)['reason'] == 'JSON_DUPLICATE_KEY'
    assert b'sensitive-fixture-value' not in run.stdout


LINUX_USER = pytest.mark.skipif(
    sys.platform != 'linux' or getattr(os, 'geteuid', lambda: 0)() == 0,
    reason='actual Linux rlimits require an unprivileged user',
)


def supervised(execution, program, **overrides):
    paths = execution.paths
    paths.runner.write_bytes(program)
    caps = execution.resources | overrides
    resource_pin = write(paths.resources, caps)
    return verifier.supervise(paths.runner, digest(paths.runner), paths.resources, resource_pin, paths.log.parent)


@LINUX_USER
def test_real_supervision_observes_limits_and_binds_receipt(execution):
    expected = execution.resources['address_space_bytes']
    code = f"""import resource
assert resource.getrlimit(resource.RLIMIT_AS) == ({expected}, {expected})
assert resource.getrlimit(resource.RLIMIT_NPROC) == (1000, 1000)
assert resource.getrlimit(resource.RLIMIT_FSIZE) == (8192, 8192)
print('synthetic output')
""".encode()
    log, observation = supervised(execution, code)
    assert log == b'synthetic output\n'
    assert observation['raw_log_sha256'] == verifier.hash_bytes(log)
    assert observation['execution_exit_code'] == 0 and not observation['limits_exceeded']
    execution.paths.log.write_bytes(log)
    execution.supervision.update(observation)
    execution.now = datetime.now(timezone.utc)
    for record in (execution.approval, execution.receipt):
        record['runner_sha256'] = observation['runner_sha256']
    for key in ('raw_log_sha256', 'started_at', 'finished_at'):
        execution.receipt[key] = observation[key]
    assert execution.verify()


@LINUX_USER
@pytest.mark.parametrize(('program', 'limits', 'reason'), [
    (b"print('x' * 10000)", {}, 'RESOURCE_EXCEEDED'),
    (b'import time; time.sleep(20)', {'timeout_seconds': 1}, 'EXECUTION_TIMEOUT'),
    (b'import os; os._exit(7)', {}, 'EXECUTION_FAILED'),
    (b'large = bytearray(96 * 1024**2)', {'address_space_bytes': 64 * 1024**2}, 'RESOURCE_EXCEEDED'),
])
def test_real_supervision_blocks_limits_and_abnormal_exit(execution, program, limits, reason):
    rejects(reason, lambda: supervised(execution, program, **limits))


@LINUX_USER
def test_real_supervision_cleans_child_on_timeout(execution):
    code = b"""import os
import time
from pathlib import Path
child = os.fork()
if child == 0:
    time.sleep(1.8)
    Path('child-survived').touch()
    os._exit(0)
Path('child-started').touch()
time.sleep(30)
"""
    import time
    rejects('EXECUTION_TIMEOUT', lambda: supervised(execution, code, timeout_seconds=1))
    root = execution.paths.log.parent
    assert (root / 'child-started').exists()
    time.sleep(1)
    assert not (root / 'child-survived').exists()


def test_supervision_rejects_unsupported_runtime(execution, monkeypatch):
    monkeypatch.setattr(verifier.sys, 'platform', 'unsupported')
    rejects('RESOURCE_UNSUPPORTED', lambda: supervised(execution, b"print('unused')"))


@LINUX_USER
def test_real_supervision_enforces_process_count(execution):
    program = b"""import os
try:
    os.fork()
except BlockingIOError:
    print('synthetic process limit applied')
else:
    os._exit(7)
"""
    log, _ = supervised(execution, program, max_user_processes=1)
    assert log == b'synthetic process limit applied\n'

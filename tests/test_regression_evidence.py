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
    resources = {'schema_version': 2, 'policy_id': 'synthetic-limits', 'scope': 'linux-process-group',
                 'input_bytes': 262144, 'output_bytes': 8192, 'file_bytes': 16384, 'timeout_seconds': 10,
                 'address_space_bytes': 128 * 1024**2, 'max_user_processes': 4096}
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
        'schema_version': 2, 'runner_sha256': digest(paths.runner), 'resource_policy_sha256': resource_hash,
        'resource_policy': resources, 'status': 'completed', 'reason': 'SUPERVISION_COMPLETED',
        'stage': 'execution', 'log_status': 'complete', 'evidence_status': 'recorded',
        'log_bytes': paths.log.stat().st_size,
        'enforcement': 'linux-process-group', 'execution_exit_code': 0, 'limits_exceeded': False,
        'raw_log_sha256': digest(paths.log),
    }
    observed = {'environment': environment, 'tools': tools, 'observed_skip_conditions': {}}
    data = SimpleNamespace(paths=paths, approval=approval, receipt=receipt, results=results, now=now,
                           supervision=supervision, observed=observed, policy_commit=sha, commit=commit,
                           skip=skip, skip_path=skip_path, manifest=manifest, resources=resources, result_bytes=None)

    def write_contract():
        approval_hash = write(paths.approval, approval)
        authority_pin = write(paths.authority, {
            'schema_version': 1, 'approval_sha256': approval_hash, 'policy_commit': data.policy_commit,
        })
        if data.result_bytes is None:
            raw_hash = write(paths.results, results)
        else:
            paths.results.write_bytes(data.result_bytes)
            raw_hash = digest(paths.results)
        receipt.setdefault('raw_result_sha256', raw_hash)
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
assert resource.getrlimit(resource.RLIMIT_NPROC) == ({execution.resources['max_user_processes']},) * 2
assert resource.getrlimit(resource.RLIMIT_FSIZE) == (16384, 16384)
print('synthetic output')
""".encode()
    log, observation = supervised(execution, code)
    assert log == b'synthetic output\n'
    assert observation['raw_log_sha256'] == verifier.hash_bytes(log)
    assert observation['execution_exit_code'] == 0 and not observation['limits_exceeded']
    execution.paths.log.write_bytes(log)
    execution.supervision.update(observation | {'evidence_status': 'recorded'})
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


def revision_command(execution, program, **overrides):
    paths = execution.paths
    paths.runner.write_bytes(program)
    policy = execution.resources | {'schema_version': 2, 'file_bytes': 16384} | overrides
    policy_pin = write(paths.resources, policy)
    evidence = paths.log.parent / 'revision-evidence'
    return [
        sys.executable, '-I', '-S', '-B', verifier.__file__, 'supervise',
        '--runner', str(paths.runner), '--runner-sha256', digest(paths.runner),
        '--resources', str(paths.resources), '--resource-sha256', policy_pin,
        '--cwd', str(paths.log.parent), '--output-dir', str(evidence),
    ], evidence, policy


@LINUX_USER
@pytest.mark.parametrize('size,expected', [(12000, 'SUPERVISION_COMPLETED'), (18000, 'RESOURCE_EXCEEDED')])
def test_revision_file_limit_is_independent(execution, size, expected):
    command, evidence, policy = revision_command(
        execution, f"from pathlib import Path\nPath('synthetic.out').write_bytes(b'x'*{size})\n".encode(),
    )
    ran = subprocess.run(command, capture_output=True)
    result = json.loads(ran.stdout)
    assert not ran.stderr and result['reason'] == expected
    assert ran.returncode == (0 if expected == 'SUPERVISION_COMPLETED' else 1)
    record = json.loads((evidence / 'supervision.json').read_bytes())
    assert record['resource_policy'] == policy
    assert (execution.paths.log.parent / 'synthetic.out').stat().st_size == min(size, policy['file_bytes'])
    assert record['reason'] == expected


@LINUX_USER
@pytest.mark.parametrize(('program', 'expected', 'status', 'log_status'), [
    (b"print('synthetic private log', flush=True); import time; time.sleep(20)",
     'EXECUTION_TIMEOUT', -9, 'partial'),
    (b"print('synthetic private log', flush=True); import os; os._exit(7)",
     'EXECUTION_FAILED', 7, 'complete'),
    (b"print('synthetic private log', flush=True); raise RuntimeError('synthetic error')",
     'EXECUTION_FAILED', 1, 'complete'),
    (b"print('synthetic private log', flush=True); import os; os.kill(os.getpid(), 15)",
     'EXECUTION_FAILED', -15, 'complete'),
    (b"print('synthetic private log', flush=True); print('x'*16000)",
     'RESOURCE_EXCEEDED', None, 'truncated'),
])
def test_revision_preserves_bounded_failed_run(execution, program, expected, status, log_status):
    command, evidence, policy = revision_command(execution, program, timeout_seconds=2)
    ran = subprocess.run(command, capture_output=True)
    result = json.loads(ran.stdout)
    assert ran.returncode == 1 and not ran.stderr and result['reason'] == expected
    assert not result['contract_matched'] and not result['operational_approval']
    assert not result['official_metadata_verified'] and b'synthetic private log' not in ran.stdout
    record = json.loads((evidence / 'supervision.json').read_bytes())
    log = evidence / 'raw.log'
    assert record['status'] == 'failed' and record['reason'] == expected
    assert record['stage'] == 'execution' and record['log_status'] == log_status
    assert record['resource_policy'] == policy
    assert record['enforcement'] == 'linux-process-group'
    assert record['evidence_status'] == 'recorded'
    assert record['raw_log_sha256'] == digest(log)
    assert b'synthetic private log' in log.read_bytes()
    assert record['log_bytes'] == log.stat().st_size <= policy['output_bytes']
    assert verifier.timestamp(record['started_at']) <= verifier.timestamp(record['finished_at'])
    assert type(record['execution_exit_code']) is int
    if status is not None:
        assert record['execution_exit_code'] == status


def test_revision_rejects_nul_without_traceback(execution, capsys):
    command, evidence, _ = revision_command(execution, b'pass\n')
    args = command[5:]
    args[args.index('--cwd') + 1] += '\0synthetic private path'
    assert verifier.main(args) == 1
    captured = capsys.readouterr()
    assert captured.err == '' and 'synthetic private path' not in captured.out
    assert json.loads(captured.out)['reason'] == 'INVALID_PATH'
    assert not evidence.exists()


def test_revision_rejects_nul_in_direct_file_api(execution):
    rejects('INVALID_PATH', lambda: verifier.read_file(Path(str(execution.paths.log) + '\0x'), 8))


def test_revision_records_no_execution_for_unsupported_platform(execution, monkeypatch, capsys):
    command, evidence, _ = revision_command(execution, b'pass\n')
    monkeypatch.setattr(verifier.sys, 'platform', 'unsupported')
    assert verifier.main(command[5:]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result['reason'] == 'RESOURCE_UNSUPPORTED'
    record = json.loads((evidence / 'supervision.json').read_bytes())
    assert record['status'] == 'failed' and record['stage'] == 'preflight'
    assert record['started_at'] is record['finished_at'] is record['execution_exit_code'] is None
    assert record['log_status'] == 'not_created' and record['raw_log_sha256'] is None
    assert not (evidence / 'raw.log').exists()


def test_revision_requires_explicit_v2_policy_and_record(execution):
    old_policy = execution.resources.copy()
    del old_policy['file_bytes']
    old_policy['schema_version'] = 1
    rejects('SCHEMA_UNSUPPORTED', lambda: verifier.validate_resources(json.dumps(old_policy).encode()))
    old_policy['schema_version'] = 2
    rejects('SCHEMA_INVALID', lambda: verifier.validate_resources(json.dumps(old_policy).encode()))
    execution.supervision['schema_version'] = 1
    rejects('SCHEMA_UNSUPPORTED', execution.verify)


def test_revision_failed_supervision_cannot_match_contract(execution):
    execution.supervision.update(status='failed', reason='EXECUTION_TIMEOUT', limits_exceeded=True)
    rejects('EXECUTION_FAILED', execution.verify)


def test_revision_structured_results_do_not_use_capture_limit(execution):
    execution.result_bytes = json.dumps(execution.results).encode() + b' ' * 9000
    assert execution.verify()


@LINUX_USER
def test_revision_records_controlled_error_after_launch(execution, monkeypatch, capsys):
    command, evidence, _ = revision_command(execution, b'import time; time.sleep(20)')

    def lost_capture(*_args):
        raise OSError('synthetic private failure')

    monkeypatch.setattr(verifier, 'capture_output', lost_capture)
    assert verifier.main(command[5:]) == 2
    result = capsys.readouterr()
    assert result.err == '' and 'synthetic private failure' not in result.out
    assert json.loads(result.out)['reason'] == 'VERIFIER_ERROR'
    record = json.loads((evidence / 'supervision.json').read_bytes())
    assert record['execution_exit_code'] == -9 and record['stage'] == 'execution'
    assert record['raw_log_sha256'] == digest(evidence / 'raw.log')
    assert record['log_status'] == 'partial'


@LINUX_USER
def test_revision_reports_unavailable_log_when_write_fails(execution, monkeypatch, capsys):
    command, evidence, _ = revision_command(execution, b"print('synthetic private log')")
    write_original = verifier.write_evidence_file

    def simulate_error(path, content):
        if path.name == 'raw.log':
            raise OSError('synthetic private storage error')
        write_original(path, content)

    monkeypatch.setattr(verifier, 'write_evidence_file', simulate_error)
    assert verifier.main(command[5:]) == 2
    result = capsys.readouterr()
    assert result.err == '' and 'synthetic private' not in result.out
    assert json.loads(result.out)['evidence_status'] == 'log_write_failed'
    record = json.loads((evidence / 'supervision.json').read_bytes())
    assert record['status'] == 'failed' and record['stage'] == 'evidence_write'
    assert record['execution_reason'] == 'SUPERVISION_COMPLETED'
    assert record['execution_exit_code'] == 0 and record['raw_log_sha256'] is None
    assert record['log_status'] == 'unavailable' and not (evidence / 'raw.log').exists()


@pytest.fixture
def connected_checkout(execution):
    repo = execution.paths.repository
    base, candidate = execution.policy_commit, execution.commit()[0]
    git(repo, 'checkout', '--detach', candidate)
    return {
        'schema_version': 1, 'repository': verifier.REPOSITORY,
        'base': base, 'candidate': candidate, 'tree': git(repo, 'rev-parse', 'HEAD^{tree}'),
        'checkout_commit': candidate, 'checkout_kind': 'head', 'policy_commit': base,
        'policy_relation': 'base', 'checkout': str(repo), 'objects': str(repo / '.git/objects'),
        'tools': {'git': '/usr/bin/git'}, 'checkout_config_sha256': digest(repo / '.git/config'),
    }


def test_pm19_observes_clean_exact_checkout(connected_checkout):
    entries = verifier.observe_git(connected_checkout)
    snapshot = verifier.observe_checkout(connected_checkout, entries)
    assert snapshot == verifier.observe_checkout(connected_checkout, entries)


@pytest.mark.parametrize('kind', ['tracked', 'untracked', 'ignored-cache', 'import-file', 'mode'])
def test_pm19_checkout_rejects_unapproved_worktree_bytes(connected_checkout, kind):
    plan = connected_checkout
    entries = verifier.observe_git(plan)
    root = Path(plan['checkout'])
    if kind == 'tracked':
        (root / verifier.MANIFEST).write_text('modified\n')
    elif kind == 'mode':
        (root / verifier.MANIFEST).chmod(0o755)
    else:
        (root / {'untracked': 'external.txt', 'ignored-cache': '.pytest_cache', 'import-file': 'pytest.py'}[kind]).touch()
    rejects('CHECKOUT_DIRTY', lambda: verifier.observe_checkout(plan, entries))


@pytest.mark.parametrize('different', ['checkout_commit', 'tree', 'checkout', 'kind'])
def test_pm19_rejects_distinct_commit_even_with_same_tree(connected_checkout, different):
    plan = connected_checkout
    if different == 'checkout':
        entries = verifier.observe_git(plan)
        plan['checkout'] = str(Path(plan['checkout']).parent)
        rejects('CHECKOUT_MISMATCH', lambda: verifier.observe_checkout(plan, entries))
    else:
        if different == 'checkout_commit':
            plan['checkout_commit'] = plan['base']
        if different == 'tree':
            plan['tree'] = '0' * 40
        if different == 'kind':
            plan['checkout_kind'] = 'test-merge'
        reason = 'GIT_LINEAGE_MISMATCH' if different == 'kind' else 'CHECKOUT_MISMATCH'
        rejects(reason, lambda: verifier.observe_git(plan))


def test_pm19_checks_test_merge_parent_order(connected_checkout):
    plan = connected_checkout
    repo = Path(plan['checkout'])
    merge = git(repo, 'commit-tree', plan['tree'], '-p', plan['base'], '-p', plan['candidate'], '-m', 'Synthetic')
    plan.update(checkout_commit=merge, checkout_kind='test-merge')
    git(repo, 'checkout', '--detach', merge)
    assert verifier.observe_checkout(plan, verifier.observe_git(plan))
    plan['checkout_commit'] = git(repo, 'commit-tree', plan['tree'], '-p', plan['candidate'],
                                  '-p', plan['base'], '-m', 'Wrong order')
    rejects('GIT_LINEAGE_MISMATCH', lambda: verifier.observe_git(plan))


@pytest.mark.parametrize(('scenario', 'reason'), [
    ('unrelated', 'GIT_LINEAGE_MISMATCH'), ('policy', 'POLICY_LINEAGE_MISMATCH'),
    ('shallow', 'INCOMPLETE_GIT_HISTORY'), ('missing', 'GIT_OBSERVATION_FAILED'),
    ('tool', 'GIT_OBSERVATION_FAILED'),
])
def test_pm19_git_object_and_lineage_failures(connected_checkout, scenario, reason):
    plan = connected_checkout
    repo = Path(plan['checkout'])
    if scenario == 'unrelated':
        plan['candidate'] = git(repo, 'commit-tree', plan['tree'], '-m', 'Unrelated')
    elif scenario == 'policy':
        plan['policy_relation'] = 'ancestor-of-base'
        plan['policy_commit'] = git(repo, 'commit-tree', plan['tree'], '-m', 'Unrelated policy')
    elif scenario == 'shallow':
        (repo / '.git/shallow').write_text(plan['base'] + '\n')
    elif scenario == 'missing':
        plan['candidate'] = '0' * 40
    else:
        plan['tools']['git'] = '/usr/bin/false'
    rejects(reason, lambda: verifier.observe_git(plan))


def pm19_results(outcome='PASS', status=0):
    node = r'tests/test_sample.py::test_value[\x12]'
    result = {'test_id': node, 'outcome': outcome}
    summary = verifier.summarize([node], [result], status)
    element = {'PASS': '', 'FAIL': '<failure />', 'ERROR': '<error />', 'SKIP': '<skipped />'}[outcome]
    junit = (f'<testsuites><testsuite tests="1" errors="{int(outcome == "ERROR")}" '
             f'failures="{int(outcome == "FAIL")}" skipped="{int(outcome == "SKIP")}">'
             f'<testcase name="test_value"><properties><property name="krx_nodeid" value="{node}"/>'
             f'</properties>{element}</testcase></testsuite></testsuites>').encode()
    events = verifier.canonical(summary | {'collected_test_ids': [node], 'test_results': [result]})
    log = b'real stdout would precede summary\n' + verifier.SUMMARY_PREFIX + verifier.canonical(summary)
    return junit, events, log


@pytest.mark.parametrize(('outcome', 'status'), [('PASS', 0), ('FAIL', 1), ('ERROR', 1)])
def test_pm19_matches_junit_exact_literal_nodeids(outcome, status):
    raw, summary = verifier.convert_pytest(*pm19_results(outcome, status), status)
    assert verifier.decode_json(raw)['test_results'][0]['test_id'].endswith(r'[\x12]')
    assert summary['outcomes'][outcome] == 1


@pytest.mark.parametrize(('alteration', 'reason'), [
    ('dtd', 'JUNIT_INVALID'), ('short', 'JUNIT_INVALID'), ('large', 'JUNIT_INVALID'),
    ('ambiguous', 'JUNIT_ID_AMBIGUOUS'), ('structure', 'JUNIT_INVALID'),
    ('xml-outcome', 'JUNIT_MISMATCH'), ('summary', 'RESULT_SUMMARY_MISMATCH'),
    ('log', 'LOG_SUMMARY_MISMATCH'), ('exit', 'RESULT_SUMMARY_MISMATCH'),
    ('missing-test', 'EXECUTION_MISSING'), ('no-collection', 'COLLECTION_EMPTY'),
    ('duplicate', 'TEST_IDS_MISMATCH'),
])
def test_pm19_conversion_rejects_inconsistent_artifacts(alteration, reason):
    junit, raw, log = pm19_results()
    data, status = verifier.decode_json(raw), 0
    if alteration == 'dtd':
        junit = b'<!DOCTYPE testsuites SYSTEM "fixture.xml">' + junit
    elif alteration == 'short':
        junit = junit[:-4]
    elif alteration == 'large':
        junit += b' ' * verifier.MAX_INPUT
    elif alteration == 'ambiguous':
        junit = junit.replace(b'krx_nodeid', b'wrong_name')
    elif alteration == 'structure':
        junit = b'<arbitrary />'
    elif alteration == 'xml-outcome':
        junit = pm19_results('FAIL', 1)[0]
    elif alteration == 'summary':
        data['executed'] = 2
    elif alteration == 'log':
        log = b'283 passed\n'
    elif alteration == 'exit':
        status = 1
    elif alteration == 'missing-test':
        data['test_results'] = []
    elif alteration == 'no-collection':
        data['collected_test_ids'] = []
    else:
        data['collected_test_ids'] *= 2
    rejects(reason, lambda: verifier.convert_pytest(junit, verifier.canonical(data), log, status))


def test_pm19_hash_observes_bytes_with_same_path(tmp_path):
    import time
    tool = tmp_path / 'fixture-tool'
    tool.write_bytes(b'same version, original')
    original = verifier.fingerprint_file(tool, time.monotonic() + 1)
    tool.write_bytes(b'same version, changed!')
    assert verifier.fingerprint_file(tool, time.monotonic() + 1) != original
    tool.unlink()
    rejects('TOOL_OBSERVATION_FAILED', lambda: verifier.fingerprint_file(tool, time.monotonic() + 1))


def test_pm19_package_record_detects_changed_code(tmp_path):
    import base64
    import hashlib
    import time
    meta = tmp_path / 'fixture-1.dist-info'
    meta.mkdir()
    (meta / 'METADATA').write_text('Name: fixture\nVersion: 1\n')
    module = tmp_path / 'fixture.py'
    module.write_bytes(b'# test\n')
    code = base64.urlsafe_b64encode(hashlib.sha256(module.read_bytes()).digest()).decode().rstrip('=')
    (meta / 'RECORD').write_text(f'fixture.py,sha256={code},7\nfixture-1.dist-info/RECORD,,\n')
    assert verifier.package_evidence('fixture', tmp_path, time.monotonic() + 2)[0] == '1'
    module.write_bytes(b'# edit\n')
    rejects('PACKAGE_INTEGRITY_MISMATCH', lambda: verifier.package_evidence('fixture', tmp_path, time.monotonic() + 2))


def test_pm19_actual_pytest_junit_conversion(tmp_path):
    site_packages = Path(pytest.__file__).resolve().parent.parent

    (tmp_path / 'pyproject.toml').write_text('[tool.pytest.ini_options]\n')
    (tmp_path / 'test_data.py').write_text(
        'import pytest\n@pytest.mark.parametrize("value", [1, 2])\n'
        'def test_values(value):\n    assert value in (1, 2)\n'
    )
    output = tmp_path / 'outputs'
    output.mkdir()
    run = subprocess.run(
        [sys.executable, '-I', '-S', '-B', verifier.__file__, '_pytest', str(output),
         str(site_packages)], cwd=tmp_path,
        env={'PATH': '/usr/bin:/bin', 'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1'},
        capture_output=True, check=False,
    )
    assert run.returncode == 0, run.stdout.decode()
    converted, summary = verifier.convert_pytest((output / 'junit.xml').read_bytes(),
                                                 (output / 'pytest-events.json').read_bytes(),
                                                 run.stdout + run.stderr, run.returncode)
    assert summary['outcomes']['PASS'] == 2
    assert verifier.decode_json(converted)['collected_test_ids'] == [
        'test_data.py::test_values[1]', 'test_data.py::test_values[2]',
    ]


def test_pm19_execution_plan_disallows_missing_tool_paths(tmp_path):
    plan = dict.fromkeys(verifier.PLAN_FIELDS.split(), str(tmp_path))
    plan.update(schema_version=1, repository=verifier.REPOSITORY, checkout_kind='head',
                policy_relation='base', browser_profile='system-chromium',
                tools={name: str(tmp_path / name) for name in verifier.EXECUTION_TOOLS},
                approval_sha256='a' * 64, checkout_config_sha256='c' * 64, **dict.fromkeys(('base', 'candidate', 'tree', 'checkout_commit',
                                                          'policy_commit'), 'b' * 40))
    assert verifier.validate_execution_plan(plan) is plan
    del plan['tools']['gitleaks']
    rejects('SCHEMA_INVALID', lambda: verifier.validate_execution_plan(plan))


def test_pm19_policy_bytes_mutation_fails_lineage(connected_checkout):
    plan = connected_checkout
    repo = Path(plan['checkout'])
    (repo / verifier.MANIFEST).write_text('alternate\n')
    git(repo, 'add', verifier.MANIFEST)
    git(repo, 'commit', '-qm', 'Different policy contents')
    plan.update(candidate=git(repo, 'rev-parse', 'HEAD'), checkout_commit=git(repo, 'rev-parse', 'HEAD'),
                tree=git(repo, 'rev-parse', 'HEAD^{tree}'))
    rejects('POLICY_LINEAGE_MISMATCH', lambda: verifier.observe_git(plan))


@pytest.fixture
def pm19b_authority(execution, connected_checkout, monkeypatch):
    paths = execution.paths
    plan = connected_checkout
    checkout = Path(plan['checkout'])
    validity = paths.authority.parent / 'validity.json'
    plan_path = validity.parent / 'plan.json'
    execution.approval.update(
        candidate_commit=plan['candidate'], candidate_tree=plan['tree'],
        trusted_baseline_commit=plan['base'],
    )
    lifecycle_policy = {'schema_version': 1, 'approval_types': {
        'development': {'max_validity_seconds': 120, 'clock_skew_seconds': 2},
    }}
    authority = {'schema_version': 2, 'authority_kind': 'synthetic', 'state': 'active',
                 'issuer': execution.approval['approved_by'], 'approval_type': 'development',
                 'issued_at': execution.approval['approval_scope']['valid_from'],
                 'policy_commit': plan['base']}
    plan.update(runner=str(paths.runner), browser_profile='system-chromium',
                site_packages=str(validity.parent),
                tools={name: '/usr/bin/git' if name == 'git' else str(validity.parent / name)
                       for name in verifier.EXECUTION_TOOLS})
    args = SimpleNamespace(authority=paths.authority, approval=paths.approval, plan=plan_path,
                           validity_policy=validity, resources=paths.resources, allow_synthetic_authority=True,
                           output_dir=validity.parent / 'execute-output')
    monkeypatch.setattr(verifier, 'utc_clock', lambda: execution.now)

    def prepare():
        authority['approval_sha256'] = plan['approval_sha256'] = write(paths.approval, execution.approval)
        authority['validity_policy_sha256'] = args.validity_policy_sha256 = write(validity, lifecycle_policy)
        authority['plan_sha256'] = args.plan_sha256 = write(plan_path, plan)
        args.authority_sha256 = write(paths.authority, authority)

    prepare()
    return SimpleNamespace(execution=execution, args=args, plan=plan, authority=authority,
                           policy=lifecycle_policy, prepare=prepare, checkout=checkout)


def test_pm19b_accepts_pinned_authority_before_checkout(pm19b_authority):
    state = pm19b_authority
    binding = verifier.execution_preflight(state.args)
    assert binding.approval == state.execution.approval and binding.plan == state.plan


@pytest.mark.parametrize(('change', 'reason'), [
    ('pin-none', 'AUTHORITY_PIN_REQUIRED'), ('missing', 'AUTHORITY_UNAVAILABLE'),
    ('pin-bad-json', 'AUTHORITY_PIN_MISMATCH'), ('bad-json', 'JSON_INVALID'),
    ('version', 'SCHEMA_UNSUPPORTED'), ('unknown', 'SCHEMA_INVALID'),
    ('approval', 'APPROVAL_PIN_MISMATCH'), ('issuer', 'AUTHORITY_ISSUER_MISMATCH'),
    ('scope', 'SCOPE_MISMATCH'), ('repo', 'SCOPE_MISMATCH'),
    ('base', 'SCOPE_MISMATCH'), ('head', 'SCOPE_MISMATCH'), ('tree', 'SCOPE_MISMATCH'),
    ('policy-commit', 'AUTHORITY_BINDING_MISMATCH'), ('policy-hash', 'AUTHORITY_BINDING_MISMATCH'),
    ('kind', 'AUTHORITY_KIND_UNAPPROVED'), ('synthetic-disabled', 'AUTHORITY_KIND_UNAPPROVED'),
    ('inactive', 'AUTHORITY_INACTIVE'), ('self', 'AUTHORITY_PATH_UNAPPROVED'),
    ('plan', 'AUTHORITY_BINDING_MISMATCH'), ('execution-kind', 'AUTHORITY_UNVERIFIED'),
])
def test_pm19b_preflight_refuses_invalid_authority_before_candidate(pm19b_authority, monkeypatch, change, reason):
    state = pm19b_authority
    args = state.args
    sentinel = args.output_dir.parent / 'started'
    monkeypatch.setattr(verifier, 'observe_git', lambda *_: sentinel.touch())
    if change == 'pin-none':
        args.authority_sha256 = None
    elif change == 'missing':
        args.authority.unlink()
    elif change in ('pin-bad-json', 'bad-json'):
        args.authority.write_bytes(b'{malformed')
        if change == 'bad-json':
            args.authority_sha256 = digest(args.authority)
    elif change == 'approval':
        args.approval.write_bytes(b'{}\n')
    elif change == 'synthetic-disabled':
        args.allow_synthetic_authority = False
    elif change == 'self':
        args.authority = state.checkout / 'candidate-authority.json'
        args.authority_sha256 = write(args.authority, state.authority)
    elif change == 'plan':
        args.plan_sha256 = 'e' * 64
    elif change == 'execution-kind':
        plan = state.plan | {'checkout_kind': 'test-merge'}
        write(args.plan, plan)
    else:
        if change in ('scope', 'repo', 'base', 'head', 'tree'):
            approval = state.execution.approval
            if change == 'scope':
                approval['approval_scope']['ref'] = 'refs/heads/main'
            else:
                field = {'repo': 'repository', 'base': 'trusted_baseline_commit',
                         'head': 'candidate_commit', 'tree': 'candidate_tree'}[change]
                approval[field] = 'other-repo' if change == 'repo' else 'e' * 40
            state.prepare()
        else:
            key, value = {
                'version': ('schema_version', 1), 'unknown': ('unexpected', True),
                'issuer': ('issuer', 'different'), 'policy-commit': ('policy_commit', 'e' * 40),
                'policy-hash': ('validity_policy_sha256', 'e' * 64), 'kind': ('authority_kind', 'owner'),
                'inactive': ('state', 'withdrawn'),
            }[change]
            state.authority[key] = value
            args.authority_sha256 = write(args.authority, state.authority)

    output = {}
    rejects(reason, lambda: verifier.produce_execution(args, output))
    assert output['candidate_started'] is False
    assert not sentinel.exists() and not args.output_dir.exists()


@pytest.mark.parametrize(('case', 'reason'), [
    ('active', None), ('start', None), ('exact-max', None),
    ('expired', 'APPROVAL_EXPIRED'), ('end', 'APPROVAL_EXPIRED'),
    ('future-issue', 'APPROVAL_ISSUED_IN_FUTURE'), ('pending', 'APPROVAL_NOT_YET_VALID'),
    ('reverse', 'APPROVAL_WINDOW_INVALID'), ('zero', 'APPROVAL_WINDOW_INVALID'),
    ('too-long', 'APPROVAL_MAX_PERIOD_EXCEEDED'), ('bad-date', 'SCHEMA_INVALID'),
    ('naive', 'SCHEMA_INVALID'), ('offset', 'SCHEMA_INVALID'),
    ('bad-max', 'APPROVAL_POLICY_INVALID'), ('missing-max', 'SCHEMA_INVALID'),
    ('wrong-type', 'APPROVAL_TYPE_UNSUPPORTED'),
])
def test_pm19b_enforces_approval_boundaries(pm19b_authority, case, reason):
    state = pm19b_authority
    scope = state.execution.approval['approval_scope']
    now = state.execution.now
    if case == 'start':
        scope['valid_from'] = stamp(now)
    elif case in ('end', 'expired'):
        scope['valid_until'] = stamp(now - timedelta(seconds=10 if case == 'expired' else 0))
    elif case == 'future-issue':
        scope['valid_from'] = stamp(now + timedelta(seconds=2))
        state.authority['issued_at'] = stamp(now + timedelta(seconds=1))
    elif case == 'pending':
        scope['valid_from'] = stamp(now + timedelta(seconds=1))
    elif case == 'reverse':
        scope['valid_until'] = stamp(now - timedelta(minutes=1, seconds=1))
    elif case == 'zero':
        scope['valid_until'] = scope['valid_from']
    elif case == 'too-long':
        scope['valid_until'] = stamp(now + timedelta(minutes=1, microseconds=1))
    elif case == 'bad-date':
        scope['valid_until'] = '2026-02-30T00:00:00Z'
    elif case == 'naive':
        scope['valid_until'] = '2026-12-16T01:00:00'
    elif case == 'offset':
        scope['valid_until'] = '2026-12-16T01:00:00+09:00'
    elif case == 'bad-max':
        state.policy['approval_types']['development']['max_validity_seconds'] = True
    elif case == 'missing-max':
        del state.policy['approval_types']['development']['max_validity_seconds']
    elif case == 'wrong-type':
        state.authority['approval_type'] = 'official-ci'
    state.prepare()
    if reason:
        rejects(reason, lambda: verifier.execution_preflight(state.args))
    else:
        assert verifier.execution_preflight(state.args).approval == state.execution.approval


def test_pm19b_pin_checked_before_processing_authority_in_connected_verify(pm19b_authority):
    args = pm19b_authority.args
    args.authority.write_bytes(b'{"bad":1,"bad":2}')
    rejects('AUTHORITY_PIN_MISMATCH', lambda: verifier.verify_connected_execution(args))


def test_pm19b_authority_binding_invalidates_old_approval_when_renewed(pm19b_authority):
    state = pm19b_authority
    old = verifier.execution_preflight(state.args)
    assert verifier.execution_preflight(state.args) == old  # Same immutable scope can be retried.
    authority_pin = state.args.authority_sha256
    scope = state.execution.approval['approval_scope']
    scope['approval_reference'] = 'fresh-synthetic-approval'
    state.prepare()
    fresh = verifier.execution_preflight(state.args)
    assert old.bindings() != fresh.bindings()
    state.args.authority_sha256 = authority_pin
    rejects('AUTHORITY_PIN_MISMATCH', lambda: verifier.execution_preflight(state.args))


def test_pm19b_clock_skew_fails_closed(monkeypatch, execution):
    monkeypatch.setattr(verifier.time, 'monotonic', lambda: 112)
    now = execution.now
    verifier.approval_clock_consistent(now, 100, now + timedelta(seconds=10), 2)
    rejects('APPROVAL_CLOCK_SKEW',
            lambda: verifier.approval_clock_consistent(now, 100, now + timedelta(seconds=9), 2))


def test_pm19b_lifecycle_rejects_finish_at_expiry(pm19b_authority):
    binding = verifier.execution_preflight(pm19b_authority.args)
    now = pm19b_authority.execution.now
    record = {'started_at': stamp(now), 'finished_at': stamp(binding.expires_at)}
    rejects('APPROVAL_EXPIRED_DURING_EXECUTION',
            lambda: verifier.validate_run_lifecycle(binding, now, record, binding.expires_at))


@LINUX_USER
def test_pm19b_launch_guard_blocks_real_runner_before_popen(execution):
    paths = execution.paths
    marker = paths.runner.parent / 'runner-started'
    paths.runner.write_text(f'from pathlib import Path\nPath({str(marker)!r}).touch()\n')

    def guard():
        raise verifier.Rejected('APPROVAL_EXPIRED')

    with pytest.raises(verifier.SupervisionFailed, match='^APPROVAL_EXPIRED$') as failure:
        verifier.supervise(paths.runner, digest(paths.runner), paths.resources, digest(paths.resources),
                           marker.parent, launch_guard=guard)
    assert not marker.exists()
    assert failure.value.log is None and failure.value.record['execution_exit_code'] is None


@pytest.mark.parametrize(('change', 'reason'), [
    ('expired', 'APPROVAL_EXPIRED_DURING_EXECUTION'),
    ('approval-mutated', 'APPROVAL_PIN_MISMATCH'),
    ('resource-mutated', 'RESOURCE_POLICY_UNAPPROVED'),
])
def test_pm19b_retains_failed_postflight_evidence(pm19b_authority, monkeypatch, change, reason):
    state = pm19b_authority
    args = state.args
    approval = state.execution.approval
    observed = (approval['environment'], [
        {'name': 'runner', 'sha256': approval['runner_sha256'], 'version': 'fixture'},
    ], {'path': '/usr/bin:/bin'})
    approval['expected_tools'] = observed[1]
    state.prepare()
    clock_now = state.execution.now
    timed = change == 'expired'
    if timed:
        scope = approval['approval_scope']
        scope['valid_until'] = stamp(clock_now + timedelta(seconds=1))
        state.prepare()

    monkeypatch.setattr(verifier, 'collect_environment', lambda _plan: observed)
    monkeypatch.setattr(verifier, 'approval_clock_consistent', lambda *_: None)

    def launched(_args, output, *, launch_guard, **_options):
        launch_guard()
        args.output_dir.mkdir()
        finished = clock_now + timedelta(seconds=1) if timed else clock_now
        if change == 'approval-mutated':
            args.approval.write_bytes(b'{}\n')
        if change == 'resource-mutated':
            args.resources.write_bytes(b'{}\n')
        state.execution.now = finished
        write(args.output_dir / 'supervision.json', {'started_at': stamp(clock_now), 'finished_at': stamp(finished)})
        (args.output_dir / 'raw.log').write_bytes(b'synthetic captured log\n')
        output.update(candidate_started=True, execution_exit_code=0)

    monkeypatch.setattr(verifier, 'supervise_to_disk', launched)
    output = {}
    rejects(reason, lambda: verifier.produce_execution(args, output))
    lifecycle = json.loads((args.output_dir / 'approval-lifecycle.json').read_bytes())
    assert lifecycle['candidate_started'] is True and lifecycle['postflight'] == reason
    assert output['stage'] == 'authority_postflight'
    assert (args.output_dir / 'raw.log').read_bytes() == b'synthetic captured log\n'
    assert not (args.output_dir / 'execution.json').exists()

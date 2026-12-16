"""Verify PM17 regression evidence against externally pinned local records.

The exit status describes contract matching. The caller must protect the pins,
repository, runtime, and observation channel outside the candidate execution.
"""

from __future__ import annotations

import argparse
import base64
import csv
from hashlib import sha1
import io
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
import platform
import shutil
import sysconfig
import tempfile
from xml.etree import ElementTree
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import time


REPOSITORY = 'Stockrec85/krx-alpha-engine'
MANIFEST = 'policy/required-tests.txt'
SKIP_POLICY = 'policy/skip-policy.json'
MAX_INPUT = 8 * 1024 * 1024
MAX_OUTPUT = 32 * 1024 * 1024
MAX_JSON_DEPTH = 32
OID = re.compile(r'[0-9a-f]{40}')
DIGEST = re.compile(r'[0-9a-f]{64}')
UTC_TIME = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z')
RESOURCE_FIELDS = {
    'input_bytes': (1, MAX_INPUT),
    'output_bytes': (1, MAX_OUTPUT),
    'file_bytes': (1, 2**63 - 1),
    'timeout_seconds': (1, 3600),
    # Only bound the numeric representation here. The approved runner and
    # platform determine a usable per-process address-space ceiling.
    'address_space_bytes': (1, 2**63 - 1),
    'max_user_processes': (1, 65536),
}


class Rejected(Exception):
    """A stable reason code. Never include caller-provided text."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def require(condition, code='SCHEMA_INVALID'):
    if not condition:
        raise Rejected(code)


def shape(value, fields):
    require(type(value) is dict and value.keys() == set(fields.split()))


def version(value):
    require(type(value.get('schema_version')) is int and value['schema_version'] == 1,
            'SCHEMA_UNSUPPORTED')


def label(value):
    require(type(value) is str and bool(value) and value == value.strip()
            and all(ord(char) >= 32 and ord(char) != 127 for char in value))
    # Reject lone escaped surrogates, which JSON decoders can otherwise accept.
    try:
        value.encode('utf-8')
    except UnicodeError:
        raise Rejected('SCHEMA_INVALID') from None
    return value


def fingerprint(value, pattern=DIGEST):
    require(type(value) is str and pattern.fullmatch(value) is not None)
    return value


def timestamp(value):
    require(type(value) is str and UTC_TIME.fullmatch(value) is not None)
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise Rejected('SCHEMA_INVALID') from None


def ids(values):
    require(type(values) is list)
    unique = {label(value) for value in values}
    require(len(unique) == len(values), 'TEST_IDS_MISMATCH')
    return unique


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'JSON_DUPLICATE_KEY')
        result[key] = value
    return result


def invalid_number(_value):
    raise Rejected('JSON_INVALID')


def parse_integer(value):
    require(len(value) <= 20, 'JSON_INVALID')
    return int(value)


def decode_json(raw):
    require(len(raw) <= MAX_INPUT, 'RESOURCE_EXCEEDED')
    try:
        text = raw.decode('utf-8')
        require(not text.startswith('\ufeff'), 'JSON_INVALID')
        depth = 0
        quoted = escaped = False
        for char in text:
            if quoted:
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char in '[{':
                depth += 1
                require(depth <= MAX_JSON_DEPTH, 'RESOURCE_EXCEEDED')
            elif char in ']}':
                depth -= 1
        value = json.loads(text, object_pairs_hook=unique_pairs,
                           parse_int=parse_integer, parse_float=invalid_number, parse_constant=invalid_number)
    except (ValueError, RecursionError):
        raise Rejected('JSON_INVALID') from None
    require(type(value) is dict)
    return value


def valid_path(value):
    path = Path(value)
    require('\0' not in os.fspath(path), 'INVALID_PATH')
    return path


def read_file(path, limit):
    path = valid_path(path)
    # Reject symlinks and special files before opening. O_NONBLOCK also keeps a
    # path swapped to a FIFO after stat from blocking the verifier.
    try:
        require(stat.S_ISREG(path.lstat().st_mode), 'RESULT_UNAVAILABLE')
        flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_NOFOLLOW', 0)
        with os.fdopen(os.open(path, flags), 'rb') as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode), 'RESULT_UNAVAILABLE')
            require(info.st_size <= limit, 'RESOURCE_EXCEEDED')
            raw = stream.read(limit + 1)
    except OSError:
        raise Rejected('RESULT_UNAVAILABLE') from None
    require(len(raw) <= limit, 'RESOURCE_EXCEEDED')
    return raw


def hash_bytes(raw):
    return sha256(raw).hexdigest()


def check_hash(raw, expected, code='FINGERPRINT_MISMATCH'):
    require(hash_bytes(raw) == fingerprint(expected), code)


def manifest_ids(raw):
    try:
        text = raw.decode('utf-8')
    except UnicodeError:
        raise Rejected('POLICY_INVALID') from None
    require(text.endswith('\n') and not text.startswith('\ufeff') and '\r' not in text, 'POLICY_INVALID')
    rows = text[:-1].split('\n')
    require(rows == sorted(rows) and all(rows), 'POLICY_INVALID')
    return ids(rows)


def environment(value):
    shape(value, 'os architecture fingerprint_sha256')
    label(value['os'])
    label(value['architecture'])
    fingerprint(value['fingerprint_sha256'])


def tools_by_name(values):
    require(type(values) is list and bool(values))
    tools = {}
    for tool in values:
        shape(tool, 'name version sha256')
        name = label(tool['name'])
        require(name not in tools)
        tools[name] = (label(tool['version']), fingerprint(tool['sha256']))
    return tools


IDENTITY = ('schema_version repository candidate_commit candidate_tree trusted_baseline_commit '
            'runner_sha256 policy_sha256 test_manifest_sha256 environment')


def identity(record):
    version(record)
    require(type(record['repository']) is str and record['repository'] == REPOSITORY, 'SCOPE_MISMATCH')
    for key in ('candidate_commit', 'candidate_tree', 'trusted_baseline_commit'):
        fingerprint(record[key], OID)
    for key in ('runner_sha256', 'policy_sha256', 'test_manifest_sha256'):
        fingerprint(record[key])
    environment(record['environment'])


def skip_policy(raw):
    policy = decode_json(raw)
    shape(policy, 'schema_version exceptions')
    version(policy)
    require(b'\r' not in raw and raw.endswith(b'\n'), 'POLICY_INVALID')
    require(type(policy['exceptions']) is list)
    exceptions = {}
    for entry in policy['exceptions']:
        shape(entry, 'test_id environment reason approved_by approved_at valid_until condition_id management_id')
        test_id = label(entry['test_id'])
        require(test_id not in exceptions, 'POLICY_INVALID')
        environment(entry['environment'])
        for key in ('reason', 'approved_by', 'condition_id', 'management_id'):
            label(entry[key])
        require(timestamp(entry['approved_at']) < timestamp(entry['valid_until']), 'POLICY_INVALID')
        exceptions[test_id] = entry
    return exceptions


def approval_fields(record, required, exceptions):
    shape(record, IDENTITY + ' required_test_ids approved_new_test_ids approved_skips expected_tools '
          'approved_by approval_scope resource_policy')
    identity(record)
    label(record['approved_by'])
    require(ids(record['required_test_ids']) == required, 'REQUIRED_MISSING')
    approved_new = ids(record['approved_new_test_ids'])
    require(not required & approved_new, 'TEST_IDS_MISMATCH')
    tools_by_name(record['expected_tools'])
    scope = record['approval_scope']
    shape(scope, 'purpose ref valid_from valid_until approval_reference')
    require(scope['purpose'] == 'g1-b3-regression' and scope['ref'] == 'refs/heads/develop', 'SCOPE_MISMATCH')
    label(scope['approval_reference'])
    start, end = timestamp(scope['valid_from']), timestamp(scope['valid_until'])
    require(start < end, 'SCOPE_MISMATCH')
    policy = record['resource_policy']
    shape(policy, 'policy_id policy_sha256')
    label(policy['policy_id'])
    fingerprint(policy['policy_sha256'])
    skips = record['approved_skips']
    require(type(skips) is list)
    approved_skips = {}
    for skip in skips:
        shape(skip, 'test_id condition_id valid_until')
        test_id = label(skip['test_id'])
        label(skip['condition_id'])
        until = timestamp(skip['valid_until'])
        entry = exceptions.get(test_id)
        require(test_id not in approved_skips and test_id in (required | approved_new)
                and entry is not None and entry['condition_id'] == skip['condition_id']
                and entry['environment'] == record['environment']
                and timestamp(entry['approved_at']) <= start
                and start < until <= min(end, timestamp(entry['valid_until'])), 'SKIP_NOT_APPROVED')
        approved_skips[test_id] = skip
    return approved_new, approved_skips


def results_by_id(values):
    require(type(values) is list)
    results = {}
    for result in values:
        require(type(result) is dict)
        outcome = result.get('outcome')
        require(outcome in ('PASS', 'FAIL', 'SKIP', 'ERROR'))
        shape(result, 'test_id outcome skip_condition_id' if outcome == 'SKIP' else 'test_id outcome')
        test_id = label(result['test_id'])
        require(test_id not in results, 'TEST_IDS_MISMATCH')
        if outcome == 'SKIP':
            label(result['skip_condition_id'])
        results[test_id] = result
    return results


def validate_resources(raw):
    caps = decode_json(raw)
    require(type(caps.get('schema_version')) is int and caps['schema_version'] == 2,
            'SCHEMA_UNSUPPORTED')
    shape(caps, 'schema_version policy_id scope ' + ' '.join(RESOURCE_FIELDS))
    label(caps['policy_id'])
    require(caps['scope'] == 'linux-process-group', 'RESOURCE_POLICY_UNAPPROVED')
    for key, (minimum, maximum) in RESOURCE_FIELDS.items():
        require(type(caps[key]) is int and minimum <= caps[key] <= maximum, 'RESOURCE_POLICY_UNAPPROVED')
    return caps


def git_value(repository, *arguments):
    # The repository is supplied by the trusted caller. Only fixed plumbing
    # commands and validated hexadecimal OIDs reach Git. Disable replacements.
    repository = valid_path(repository)
    try:
        run = subprocess.run(
            ['/usr/bin/git', '--no-replace-objects', '-C', str(repository), *arguments],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=5, check=True,
            env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'GIT_CONFIG_GLOBAL': os.devnull,
                 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_TERMINAL_PROMPT': '0', 'GIT_NO_LAZY_FETCH': '1'},
        )
    except (OSError, subprocess.SubprocessError):
        raise Rejected('RESULT_UNAVAILABLE') from None
    return run.stdout


def policy_bytes(repository, commit, path, limit):
    entry = git_value(repository, 'ls-tree', commit, '--', path)
    match = re.fullmatch(rb'100644 blob ([0-9a-f]{40})\t' + re.escape(path.encode()) + rb'\n', entry)
    require(match is not None, 'POLICY_INVALID')
    blob = match[1].decode('ascii')
    size = git_value(repository, 'cat-file', '-s', blob)
    require(bool(re.fullmatch(rb'[0-9]{1,20}\n', size)), 'POLICY_INVALID')
    require(int(size) <= limit, 'RESOURCE_EXCEEDED')
    raw = git_value(repository, 'cat-file', 'blob', blob)
    require(len(raw) == int(size), 'INTEGRITY_MISMATCH')
    return raw


def verify_evidence(inputs, authority_pin, observation_pin, repository, now, *, binding=None):
    # Pins arrive through trusted channels. A caller who chooses its own pins
    # can create a consistent synthetic record, never official authorization.
    require(authority_pin is not None and observation_pin is not None, 'AUTHORITY_UNVERIFIED')
    if binding is None:
        authority_raw = read_file(inputs.authority, MAX_INPUT)
        check_hash(authority_raw, authority_pin, 'AUTHORITY_UNVERIFIED')
        authority = decode_json(authority_raw)
        shape(authority, 'schema_version approval_sha256 policy_commit')
        version(authority)
        approval_raw = read_file(inputs.approval, MAX_INPUT)
        check_hash(approval_raw, authority['approval_sha256'], 'AUTHORITY_UNVERIFIED')
    else:
        authority_raw, authority, approval_raw = binding.authority_raw, binding.authority, binding.approval_raw
    approval = decode_json(approval_raw)
    # Check shape before extracting any nested values.
    shape(approval, IDENTITY + ' required_test_ids approved_new_test_ids approved_skips expected_tools '
          'approved_by approval_scope resource_policy')
    identity(approval)
    shape(approval['resource_policy'], 'policy_id policy_sha256')
    policy_commit = fingerprint(authority['policy_commit'], OID)
    caps_raw = read_file(inputs.resources, MAX_INPUT)
    check_hash(caps_raw, approval['resource_policy']['policy_sha256'])
    caps = validate_resources(caps_raw)
    require(caps['policy_id'] == approval['resource_policy']['policy_id'], 'RESOURCE_POLICY_UNAPPROVED')
    limit = caps['input_bytes']
    require(all(len(raw) <= limit for raw in (authority_raw, approval_raw, caps_raw)), 'RESOURCE_EXCEEDED')
    tree = git_value(repository, 'rev-parse', '--verify', approval['candidate_commit'] + '^{tree}')
    require(tree == (approval['candidate_tree'] + '\n').encode(), 'SCOPE_MISMATCH')
    base = approval['trusted_baseline_commit']
    require(git_value(repository, 'rev-parse', '--verify', base + '^{commit}') == (base + '\n').encode(),
            'SCOPE_MISMATCH')

    manifest = policy_bytes(repository, policy_commit, MANIFEST, limit)
    skip_raw = policy_bytes(repository, policy_commit, SKIP_POLICY, limit)
    if policy_commit != approval['candidate_commit']:
        require(policy_bytes(repository, approval['candidate_commit'], MANIFEST, limit) == manifest
                and policy_bytes(repository, approval['candidate_commit'], SKIP_POLICY, limit) == skip_raw,
                'FINGERPRINT_MISMATCH')
    check_hash(manifest, approval['test_manifest_sha256'])
    check_hash(skip_raw, approval['policy_sha256'])
    check_hash(read_file(inputs.runner, limit), approval['runner_sha256'])
    required, exceptions = manifest_ids(manifest), skip_policy(skip_raw)
    approved_new, approved_skips = approval_fields(approval, required, exceptions)

    receipt_raw = read_file(inputs.receipt, limit)
    observation_raw = read_file(inputs.observation, limit)
    check_hash(observation_raw, observation_pin, 'AUTHORITY_UNVERIFIED')
    observation = decode_json(observation_raw)
    shape(observation, 'schema_version approval_sha256 receipt_sha256 supervisor_sha256 '
          'environment tools observed_skip_conditions')
    version(observation)
    check_hash(approval_raw, observation['approval_sha256'], 'INTEGRITY_MISMATCH')
    check_hash(receipt_raw, observation['receipt_sha256'], 'INTEGRITY_MISMATCH')
    supervisor_raw = read_file(inputs.supervision, limit)
    check_hash(supervisor_raw, observation['supervisor_sha256'], 'INTEGRITY_MISMATCH')
    supervisor = decode_json(supervisor_raw)
    require(type(supervisor.get('schema_version')) is int and supervisor['schema_version'] == 2,
            'SCHEMA_UNSUPPORTED')
    shape(supervisor, 'schema_version runner_sha256 resource_policy_sha256 resource_policy enforcement '
          'started_at finished_at execution_exit_code limits_exceeded raw_log_sha256 '
          'status reason stage log_status log_bytes evidence_status')
    require(supervisor['status'] == 'completed' and supervisor['reason'] == 'SUPERVISION_COMPLETED'
            and supervisor['stage'] == 'execution' and supervisor['evidence_status'] == 'recorded'
            and supervisor['log_status'] == 'complete', 'EXECUTION_FAILED')
    require(supervisor['resource_policy'] == caps
            and all(type(supervisor['resource_policy'][key]) is int for key in RESOURCE_FIELDS),
            'RESOURCE_POLICY_UNAPPROVED')
    receipt = decode_json(receipt_raw)
    shape(receipt, IDENTITY + ' approval_reference resource_policy_sha256 collected_test_ids test_results '
          'started_at finished_at tools raw_log_sha256 raw_result_sha256 execution_exit_code limits_exceeded '
          'producer separate_verifier')
    identity(receipt)
    environment(observation['environment'])
    require(observation['environment'] == approval['environment']
            and tools_by_name(observation['tools']) == tools_by_name(approval['expected_tools']),
            'FINGERPRINT_MISMATCH')
    for key in ('repository', 'candidate_commit', 'candidate_tree', 'trusted_baseline_commit'):
        require(receipt[key] == approval[key], 'SCOPE_MISMATCH')
    for key in ('runner_sha256', 'policy_sha256', 'test_manifest_sha256', 'environment'):
        require(receipt[key] == approval[key], 'FINGERPRINT_MISMATCH')
    for record in (receipt, supervisor):
        require(type(record['execution_exit_code']) is int and type(record['limits_exceeded']) is bool)
        require(not record['limits_exceeded'], 'RESOURCE_EXCEEDED')
        require(record['execution_exit_code'] == 0, 'EXECUTION_FAILED')
    require(supervisor['enforcement'] == caps['scope'], 'RESOURCE_POLICY_UNAPPROVED')
    for key in ('runner_sha256', 'resource_policy_sha256', 'started_at', 'finished_at', 'raw_log_sha256'):
        require(supervisor[key] == receipt[key], 'INTEGRITY_MISMATCH')
    scope = approval['approval_scope']
    require(label(receipt['approval_reference']) == scope['approval_reference'], 'SCOPE_MISMATCH')
    require(receipt['resource_policy_sha256'] == approval['resource_policy']['policy_sha256']
            and tools_by_name(receipt['tools']) == tools_by_name(approval['expected_tools']), 'FINGERPRINT_MISMATCH')
    require(label(receipt['producer']) != label(receipt['separate_verifier']), 'AUTHORITY_UNVERIFIED')
    started, finished = timestamp(receipt['started_at']), timestamp(receipt['finished_at'])
    require(timestamp(scope['valid_from']) <= started <= finished <= now <= timestamp(scope['valid_until']),
            'SCOPE_MISMATCH')
    require((finished - started).total_seconds() <= caps['timeout_seconds'], 'EXECUTION_TIMEOUT')
    raw_log = read_file(inputs.log, caps['output_bytes'])
    check_hash(raw_log, receipt['raw_log_sha256'], 'INTEGRITY_MISMATCH')
    require(type(supervisor['log_bytes']) is int and supervisor['log_bytes'] == len(raw_log),
            'INTEGRITY_MISMATCH')
    raw_results = read_file(inputs.results, min(limit, caps['file_bytes']))
    check_hash(raw_results, receipt['raw_result_sha256'], 'INTEGRITY_MISMATCH')
    original = decode_json(raw_results)
    shape(original, 'collected_test_ids test_results')

    collected = ids(receipt['collected_test_ids'])
    require(bool(collected), 'COLLECTION_EMPTY')
    require(required <= collected, 'REQUIRED_MISSING')
    require(collected <= required | approved_new, 'TEST_NOT_APPROVED')
    results = results_by_id(receipt['test_results'])
    require(collected <= results.keys(), 'EXECUTION_MISSING')
    require(collected == results.keys(), 'TEST_IDS_MISMATCH')
    require(ids(original['collected_test_ids']) == collected
            and results_by_id(original['test_results']) == results, 'INTEGRITY_MISMATCH')
    conditions = observation['observed_skip_conditions']
    require(type(conditions) is dict)
    require(set(conditions) == {key for key, result in results.items() if result['outcome'] == 'SKIP'},
            'SKIP_NOT_APPROVED')
    for key, result in results.items():
        require(result['outcome'] not in ('FAIL', 'ERROR'), 'TEST_RESULT_FAILED')
        if result['outcome'] == 'SKIP':
            skip = approved_skips.get(key)
            require(skip is not None and conditions[key] == skip['condition_id'] == result['skip_condition_id']
                    and finished <= timestamp(skip['valid_until']), 'SKIP_NOT_APPROVED')
    return approval['candidate_commit']


# The helper imposes hard limits before running the same pinned bytes it reads
# from stdin. No candidate module is imported by the parent verifier.
SUPERVISOR = """
import errno
import os
import resource
import sys

try:
    resource.setrlimit(resource.RLIMIT_AS, (int(sys.argv[1]),) * 2)
    resource.setrlimit(resource.RLIMIT_NPROC, (int(sys.argv[2]),) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (int(sys.argv[3]),) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.write(int(sys.argv[4]), b'1')
    os.close(int(sys.argv[4]))
except (OSError, ValueError):
    sys.exit(125)
try:
    program = sys.stdin.buffer.read()
    sys.stdin.close()
    sys.argv = ['<approved-runner>', *sys.argv[5:]]
    exec(compile(program, '<approved-runner>', 'exec'), {'__name__': '__main__', '__file__': '<approved-runner>'})
except MemoryError:
    sys.exit(126)
except OSError as error:
    if error.errno == errno.EFBIG:
        sys.exit(126)
    raise
"""


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def group_exists(group):
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return False
    return True


def kill_group(group):
    try:
        os.killpg(group, signal.SIGKILL)
    except ProcessLookupError:
        pass


class SupervisionFailed(Rejected):
    def __init__(self, code, log, record):
        super().__init__(code)
        self.log = log
        self.record = record


def capture_output(stream, output_limit, deadline, buffer, record):
    with selectors.DefaultSelector() as selector:
        selector.register(stream, selectors.EVENT_READ)
        while True:
            remaining = deadline - time.monotonic()
            require(remaining > 0 and selector.select(remaining), 'EXECUTION_TIMEOUT')
            room = output_limit - len(buffer)
            chunk = os.read(stream.fileno(), min(65536, room + 1))
            if not chunk:
                record['log_status'] = 'complete'
                return
            buffer.extend(chunk[:room])
            if len(chunk) > room:
                record['log_status'] = 'truncated'
                raise Rejected('RESOURCE_EXCEEDED')


def run_bounded(code, caps, cwd, buffer, record, *, runner_args=(), environment=None, launch_guard=None):
    import tempfile

    # The setup marker is separate from the runner log and is written only
    # after all rlimits have been installed in the child.
    with tempfile.TemporaryFile() as staged, tempfile.TemporaryFile() as setup:
        staged.write(code)
        staged.seek(0)
        if launch_guard is not None:
            launch_guard()
        started = utc_now()
        deadline = time.monotonic() + caps['timeout_seconds']
        process = subprocess.Popen(
            [sys.executable, '-I', '-S', '-B', '-c', SUPERVISOR,
             str(caps['address_space_bytes']), str(caps['max_user_processes']),
             str(caps['file_bytes']), str(setup.fileno()), *runner_args],
            cwd=cwd, env=environment if environment is not None else {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8'},
            stdin=staged, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            start_new_session=True, pass_fds=(setup.fileno(),),
        )
        record.update(stage='execution', started_at=started, log_status='partial')
        with process:
            try:
                capture_output(process.stdout, caps['output_bytes'], deadline, buffer, record)
                remaining = deadline - time.monotonic()
                require(remaining > 0, 'EXECUTION_TIMEOUT')
                try:
                    status = process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    raise Rejected('EXECUTION_TIMEOUT') from None
                require(not group_exists(process.pid), 'CHILD_PROCESS_REMAINED')
                require(status != 125, 'RESOURCE_UNSUPPORTED')
                require(status not in (126, -signal.SIGXFSZ), 'RESOURCE_EXCEEDED')
                require(status == 0, 'EXECUTION_FAILED')
            finally:
                try:
                    kill_group(process.pid)
                finally:
                    process.stdout.close()
                    record['execution_exit_code'] = process.wait()
                    record['finished_at'] = utc_now()
                    setup.seek(0)
                    if setup.read(1) == b'1':
                        record['enforcement'] = caps['scope']
        require(record['enforcement'] is not None, 'RESOURCE_UNSUPPORTED')


def supervise(runner, runner_pin, resource_record, resource_pin, cwd, *, runner_args=(), environment=None, launch_guard=None):
    """Bound a pinned runner and retain diagnostic evidence of failed starts and runs."""
    record = {
        'schema_version': 2, 'status': 'failed', 'reason': None, 'stage': 'preflight',
        'runner_sha256': None, 'resource_policy_sha256': None, 'resource_policy': None,
        'enforcement': None, 'started_at': None, 'finished_at': None,
        'execution_exit_code': None, 'limits_exceeded': False,
        'raw_log_sha256': None, 'log_status': 'not_created', 'log_bytes': 0,
        'evidence_status': 'in_memory',
    }
    buffer = bytearray()
    try:
        cwd = valid_path(cwd)
        cap_raw = read_file(resource_record, MAX_INPUT)
        check_hash(cap_raw, resource_pin, 'RESOURCE_POLICY_UNAPPROVED')
        caps = validate_resources(cap_raw)
        require(len(cap_raw) <= caps['input_bytes'], 'RESOURCE_EXCEEDED')
        record.update(resource_policy=caps, resource_policy_sha256=resource_pin)
        require(sys.platform == 'linux' and os.geteuid() != 0, 'RESOURCE_UNSUPPORTED')
        code = read_file(runner, caps['input_bytes'])
        check_hash(code, runner_pin)
        record.update(runner_sha256=runner_pin, stage='launch')
        child_options = {'runner_args': runner_args, 'environment': environment}
        if launch_guard is not None:
            child_options['launch_guard'] = launch_guard
        run_bounded(code, caps, cwd, buffer, record, **child_options)
        record.update(status='completed', reason='SUPERVISION_COMPLETED')
    except Rejected as error:
        record.update(reason=error.code,
                      limits_exceeded=error.code in ('EXECUTION_TIMEOUT', 'RESOURCE_EXCEEDED'))
    except (OSError, subprocess.SubprocessError, MemoryError):
        reason = 'EXECUTION_START_FAILED' if record['stage'] == 'launch' else 'VERIFIER_ERROR'
        record['reason'] = reason

    log = None if record['started_at'] is None else bytes(buffer)
    if log is not None:
        record.update(raw_log_sha256=hash_bytes(log), log_bytes=len(log))
    if record['status'] != 'completed':
        raise SupervisionFailed(record['reason'], log, record)
    return log, record


def write_evidence_file(path, content):
    import tempfile

    # Publish each file only after the complete write. The containing directory
    # is exclusive to this invocation and is private to the caller.
    with tempfile.NamedTemporaryFile(dir=path.parent) as staging:
        staging.write(content)
        staging.flush()
        os.fsync(staging.fileno())
        os.link(staging.name, path)


def supervise_to_disk(args, output, **child_options):
    output.update(evidence_status='not_created', stage='output_preparation', log_status='not_created')
    try:
        args.output_dir.mkdir(mode=0o700)
    except OSError:
        raise Rejected('EVIDENCE_WRITE_FAILED') from None
    try:
        log, record = supervise(args.runner, args.runner_sha256, args.resources, args.resource_sha256, args.cwd, **child_options)
    except SupervisionFailed as failure:
        log, record = failure.log, failure.record

    evidence_error = False
    if log is not None:
        path = args.output_dir / 'raw.log'
        try:
            write_evidence_file(path, log)
        except OSError:
            evidence_error = True
            record.update(status='failed', raw_log_sha256=None, log_bytes=0, log_status='unavailable')
    record['evidence_status'] = 'log_write_failed' if evidence_error else 'recorded'
    if evidence_error:
        record['execution_reason'] = record['reason']
        record.update(reason='EVIDENCE_WRITE_FAILED', stage='evidence_write')
    output.update({key: record[key] for key in ('execution_exit_code', 'stage', 'log_status')})
    if args.mode == 'execute':
        output['candidate_started'] = record['started_at'] is not None
    record_path = args.output_dir / 'supervision.json'
    try:
        write_evidence_file(record_path, (json.dumps(record, sort_keys=True) + '\n').encode())
    except OSError:
        output.update(evidence_status='record_write_failed', stage='evidence_write',
                      execution_reason=record.get('execution_reason', record['reason']))
        raise Rejected('EVIDENCE_WRITE_FAILED') from None
    output['evidence_status'] = record['evidence_status']
    if record['status'] == 'failed':
        raise Rejected(record['reason'])
    output['reason'] = record['reason']


# PM19-A supplements the v1 approval/receipt and v2 resource/supervision
# contracts with an independently pinned execution plan and observation.
EXECUTION_TOOLS = ('git', 'uv', 'gitleaks', 'chromium', 'ffmpeg')
SUMMARY_PREFIX = b'KRX_PYTEST_SUMMARY '
PLAN_FIELDS = ('schema_version repository base candidate tree checkout_commit checkout_kind policy_commit '
               'policy_relation checkout objects runner tools browser_profile site_packages approval_sha256 checkout_config_sha256')
GIT_LIMIT = 1024 * 1024
FILE_LIMIT = 1024 * 1024 * 1024
OUTCOMES = ('PASS', 'FAIL', 'ERROR', 'SKIP')


def read_execution_plan(path, pin):
    raw = read_file(path, MAX_INPUT)
    check_hash(raw, pin, 'AUTHORITY_UNVERIFIED')
    return validate_execution_plan(decode_json(raw))


def absolute_path(value):
    path = valid_path(label(value))
    require(path.is_absolute(), 'INVALID_PATH')
    return path


def validate_execution_plan(plan):
    shape(plan, PLAN_FIELDS)
    version(plan)
    require(plan['repository'] == REPOSITORY, 'SCOPE_MISMATCH')
    for key in ('base', 'candidate', 'tree', 'checkout_commit', 'policy_commit'):
        fingerprint(plan[key], OID)
    fingerprint(plan['approval_sha256'])
    fingerprint(plan['checkout_config_sha256'])
    require(plan['checkout_kind'] in ('head', 'test-merge'), 'SCOPE_MISMATCH')
    require(plan['policy_relation'] in ('base', 'ancestor-of-base'), 'POLICY_LINEAGE_MISMATCH')
    require(plan['browser_profile'] in ('playwright', 'system-chromium'), 'ENVIRONMENT_UNSUPPORTED')
    names = (*EXECUTION_TOOLS, 'headless-shell') if plan['browser_profile'] == 'playwright' else EXECUTION_TOOLS
    shape(plan['tools'], ' '.join(names))
    for value in (plan['checkout'], plan['objects'], plan['runner'], plan['site_packages'], *plan['tools'].values()):
        absolute_path(value)
    return plan


def bounded_git(directory, objects, binary, *args):
    env = {'GIT_OBJECT_DIRECTORY': str(objects), 'PATH': '/usr/bin:/bin', 'GIT_CONFIG_NOSYSTEM': '1',
           'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_TERMINAL_PROMPT': '0', 'GIT_NO_LAZY_FETCH': '1',
           'LC_ALL': 'C'}
    try:
        with subprocess.Popen(
            [str(binary), '--no-replace-objects', '--git-dir', str(directory), *args],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        ) as child:
            try:
                output = bytearray()
                limit = time.monotonic() + 10
                capture_output(child.stdout, GIT_LIMIT, limit, output, {})
                status = child.wait(timeout=max(0.001, limit - time.monotonic()))
            finally:
                if child.poll() is None:
                    kill_group(child.pid)
        return status, bytes(output)
    except (OSError, subprocess.SubprocessError, Rejected):
        raise Rejected('GIT_OBSERVATION_FAILED') from None


def observe_git(plan):
    objects = absolute_path(plan['objects'])
    require(objects.is_dir(), 'GIT_OBSERVATION_FAILED')
    require(not any(p.exists() or p.is_symlink() for p in (objects / 'info/alternates', objects.parent / 'shallow',
                                                         objects.parent / 'info/grafts')),
            'INCOMPLETE_GIT_HISTORY')
    binary = absolute_path(plan['tools']['git'])
    with tempfile.TemporaryDirectory() as directory:
        bare = Path(directory)
        (bare / 'refs').mkdir()
        (bare / 'objects').mkdir()
        (bare / 'HEAD').write_text('ref: refs/heads/observation\n')

        def git(*args):
            status, raw = bounded_git(bare, objects, binary, *args)
            require(status == 0, 'GIT_OBSERVATION_FAILED')
            return raw

        def ancestor(base, head, reason):
            status, _ = bounded_git(bare, objects, binary, 'merge-base', '--is-ancestor', base, head)
            require(status in (0, 1), 'GIT_OBSERVATION_FAILED')
            require(status == 0, reason)

        base, candidate, actual, policy = (plan[k] for k in ('base', 'candidate', 'checkout_commit', 'policy_commit'))
        for commit in (base, candidate, actual, policy):
            require(git('cat-file', '-t', commit) == b'commit\n', 'GIT_OBSERVATION_FAILED')
        ancestor(base, candidate, 'GIT_LINEAGE_MISMATCH')
        if plan['policy_relation'] == 'base':
            require(policy == base, 'POLICY_LINEAGE_MISMATCH')
        else:
            ancestor(policy, base, 'POLICY_LINEAGE_MISMATCH')
        checkout_tree = git('rev-parse', actual + '^{tree}').strip().decode('ascii')
        require(checkout_tree == plan['tree']
                and git('rev-parse', candidate + '^{tree}').strip().decode('ascii') == checkout_tree,
                'CHECKOUT_MISMATCH')
        if plan['checkout_kind'] == 'head':
            require(candidate == actual, 'CHECKOUT_MISMATCH')
        else:
            parents = git('cat-file', 'commit', actual).split(b'\n\n', 1)[0].splitlines()
            require([line[7:].decode('ascii') for line in parents if line.startswith(b'parent ')] == [base, candidate],
                    'GIT_LINEAGE_MISMATCH')
        for path in (MANIFEST, SKIP_POLICY):
            def policy_blob(commit):
                return git('ls-tree', commit, '--', path)
            policy_entry = policy_blob(policy)
            require(policy_entry.startswith(b'100644 blob ') and policy_blob(actual) == policy_entry,
                    'POLICY_LINEAGE_MISMATCH')
        entries = git('ls-tree', '-r', '-z', checkout_tree).split(b'\0')[:-1]
        require(bool(entries), 'GIT_OBSERVATION_FAILED')
        return entries


def observe_checkout(plan, entries):
    root = absolute_path(plan['checkout'])
    require(root == root.resolve() and (root / '.git').is_dir() and not (root / '.git').is_symlink(),
            'CHECKOUT_MISMATCH')
    require(read_file(root / '.git/HEAD', 128) == (plan['checkout_commit'] + '\n').encode(), 'CHECKOUT_MISMATCH')
    check_hash(read_file(root / '.git/config', MAX_INPUT), plan['checkout_config_sha256'], 'CHECKOUT_MISMATCH')
    approved = {}
    for entry in entries:
        meta, raw_path = entry.split(b'\t', 1)
        mode, kind, oid = meta.split()
        name = raw_path.decode('utf-8')
        require(kind == b'blob' and mode in (b'100644', b'100755')
                and all(part not in ('', '.', '..', '.git') for part in name.split('/')), 'CHECKOUT_MISMATCH')
        approved[name] = (mode, oid)
    found = set()
    directory_names = {parent.as_posix() for name in approved for parent in Path(name).parents}
    deadline = time.monotonic() + 30
    for directory, dirs, files in os.walk(root, followlinks=False):
        require(time.monotonic() < deadline, 'EXECUTION_TIMEOUT')
        directory = Path(directory)
        if directory == root and '.git' in dirs:
            dirs.remove('.git')
        require(all(not (directory / name).is_symlink()
                    and (directory / name).relative_to(root).as_posix() in directory_names for name in dirs),
                'CHECKOUT_DIRTY')
        for file in files:
            path = directory / file
            name = path.relative_to(root).as_posix()
            require(name in approved, 'CHECKOUT_DIRTY')
            mode, oid = approved[name]
            raw = read_file(path, MAX_INPUT)
            blob = sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest().encode()
            executable = bool(path.lstat().st_mode & stat.S_IXUSR)
            require(blob == oid and executable == (mode == b'100755'), 'CHECKOUT_DIRTY')
            found.add(name)
    require(found == approved.keys(), 'CHECKOUT_DIRTY')
    return hash_bytes(b'\0'.join(entries))


def fingerprint_file(path, deadline):
    try:
        with path.open('rb') as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_size <= FILE_LIMIT, 'TOOL_OBSERVATION_FAILED')
            def checked_read(size):
                require(time.monotonic() < deadline, 'EXECUTION_TIMEOUT')
                return stream.read(size)
            digest = sha256()
            seen = 0
            while chunk := checked_read(1024 * 1024):
                seen += len(chunk)
                require(seen <= before.st_size, 'TOOL_CHANGED')
                digest.update(chunk)
            after = path.stat()
            stable = lambda meta: (meta.st_dev, meta.st_ino, meta.st_size, meta.st_mtime_ns, meta.st_ctime_ns)
            require(seen == before.st_size and stable(before) == stable(after), 'TOOL_CHANGED')
    except OSError:
        raise Rejected('TOOL_OBSERVATION_FAILED') from None
    return digest.hexdigest()


def package_evidence(package, site, deadline):
    from importlib.metadata import distributions

    matches = [item for item in distributions(path=[str(site)]) if item.metadata['Name'].lower() == package]
    require(len(matches) == 1, 'TOOL_OBSERVATION_FAILED')
    dist = matches[0]
    entries = [item for item in dist.files or () if item.name == 'RECORD']
    require(len(entries) == 1, 'PACKAGE_INTEGRITY_MISMATCH')
    record = read_file(site / entries[0], MAX_INPUT)
    seen = set()
    for row in csv.reader(io.StringIO(record.decode('utf-8'))):
        require(len(row) == 3 and row[0] not in seen, 'PACKAGE_INTEGRITY_MISMATCH')
        name, recorded, size = row
        seen.add(name)
        if not recorded:
            require(name == str(entries[0]) or name.endswith('.pyc'), 'PACKAGE_INTEGRITY_MISMATCH')
            continue
        path = (site / name).resolve()
        require(path.is_relative_to(site.parent.parent.parent), 'PACKAGE_INTEGRITY_MISMATCH')
        computed = fingerprint_file(path, deadline)
        encoded = base64.urlsafe_b64encode(bytes.fromhex(computed)).decode().rstrip('=')
        require(recorded == 'sha256=' + encoded and size == str(path.stat().st_size), 'PACKAGE_INTEGRITY_MISMATCH')
    packages = ('pytest', '_pytest') if package == 'pytest' else (package,)
    for name in packages:
        for module in (site / name).rglob('*'):
            require(time.monotonic() < deadline, 'EXECUTION_TIMEOUT')
            if module.suffix in ('.py', '.so', '.pyd'):
                require(not module.is_symlink() and module.relative_to(site).as_posix() in seen,
                        'PACKAGE_INTEGRITY_MISMATCH')
    return dist.version, hash_bytes(record)


def collect_environment(plan):
    require(sys.platform == 'linux', 'ENVIRONMENT_UNSUPPORTED')
    root = absolute_path(plan['checkout'])
    site = absolute_path(plan['site_packages'])
    require(site == Path(sysconfig.get_path('purelib')).resolve() or
            site == (Path(sys.executable).parent.parent / 'lib' /
                     f'python{sys.version_info.major}.{sys.version_info.minor}' / 'site-packages').resolve(),
            'TOOL_PATH_MISMATCH')
    deadline = time.monotonic() + 50
    launcher = absolute_path(plan['runner'])
    require(not launcher.resolve().is_relative_to(root), 'TOOL_PATH_MISMATCH')
    paths = {name: absolute_path(plan['tools'][name]) for name in sorted(plan['tools'])}
    require(len(set(path.resolve() for path in paths.values())) == len(paths), 'TOOL_PATH_MISMATCH')
    search_path = os.pathsep.join(dict.fromkeys([*(str(paths[name].parent) for name in ('git', 'uv', 'gitleaks')),
                                               '/usr/bin', '/bin']))
    for name in ('git', 'uv', 'gitleaks'):
        picked = shutil.which(name, path=search_path)
        require(picked is not None and Path(picked).resolve() == paths[name].resolve(), 'TOOL_PATH_MISMATCH')
    require(all(os.access(path, os.X_OK) for path in paths.values()), 'TOOL_OBSERVATION_FAILED')
    if plan['browser_profile'] == 'playwright':
        require(paths['headless-shell'].name in ('chrome-headless-shell', 'headless_shell'),
                'TOOL_PATH_MISMATCH')
    paths.update(python=Path(sys.executable), runner=launcher, verifier=Path(__file__).resolve(),
                 lock=root / 'uv.lock', manifest=root / MANIFEST, skips=root / SKIP_POLICY)
    observations = []
    for name, path in paths.items():
        observations.append({'name': name, 'version': platform.python_version() if name == 'python' else 'file',
                             'sha256': fingerprint_file(path, deadline), 'path': str(path.resolve())})
    for package in ('pytest', 'playwright'):
        release, digest = package_evidence(package, site, deadline)
        observations.append({'name': package, 'version': release, 'sha256': digest, 'path': str(site)})
    inputs = {'os': sys.platform, 'architecture': platform.machine(), 'profile': plan['browser_profile'],
              'path': search_path, 'tools': observations}
    environment = {'os': inputs['os'], 'architecture': inputs['architecture'],
                   'fingerprint_sha256': hash_bytes(canonical(inputs))}
    tools = [{key: row[key] for key in ('name', 'version', 'sha256')} for row in observations]
    return environment, tools, inputs


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True) + '\n').encode()


def pytest_runner(output, site):
    # Existing bytecode caches in the installed environment are outside RECORD.
    sys.pycache_prefix = str(output / 'isolated-python-cache')
    sys.path.append(site)
    import pytest

    # The pinned pytest installation is loaded before candidate imports.
    sys.path.insert(0, str(Path.cwd() / 'src'))
    rows = {}
    collected = []

    class Reports:
        def pytest_collection_finish(self, session):
            for item in session.items:
                collected.append(item.nodeid)
                item.user_properties.append(('krx_nodeid', item.nodeid))

        def pytest_runtest_logreport(self, report):
            rows.setdefault(report.nodeid, {})[report.when] = report.outcome

    rc = int(pytest.main(['-q', '-p', 'no:cacheprovider', '-c', 'pyproject.toml',
                          '--junitxml', str(output / 'junit.xml'), '-o', 'junit_family=xunit1'],
                         plugins=[Reports()]))
    results = []
    for node, phases in rows.items():
        values = tuple(phases.get(phase) for phase in ('setup', 'call', 'teardown'))
        if values[0] == 'failed' or values[2] == 'failed':
            outcome = 'ERROR'
        elif 'skipped' in values:
            outcome = 'SKIP'
        elif values[1] == 'failed':
            outcome = 'FAIL'
        elif values == ('passed', 'passed', 'passed'):
            outcome = 'PASS'
        else:
            continue
        results.append({'test_id': node, 'outcome': outcome})
    summary = summarize(collected, results, rc)
    write_evidence_file(output / 'pytest-events.json', canonical(summary | {
        'collected_test_ids': collected, 'test_results': results,
    }))
    print(SUMMARY_PREFIX.decode() + canonical(summary).decode().strip(), flush=True)
    return rc


def summarize(collected, results, rc):
    return {'collected': len(collected), 'executed': len(results), 'exit_code': rc,
            'outcomes': {kind: sum(row['outcome'] == kind for row in results) for kind in OUTCOMES}}


def junit_results(raw):
    # ElementTree never resolves external resources here; reject declarations
    # and bound size, tree depth and element count before interpreting records.
    require(b'<!' not in raw and b'\0' not in raw and len(raw) <= MAX_INPUT, 'JUNIT_INVALID')
    parser = ElementTree.XMLPullParser(events=('start', 'end'))
    depth = count = 0
    roots = []
    try:
        raw.decode('utf-8')
        for position in range(0, len(raw), 16384):
            parser.feed(raw[position:position + 16384])
            for event, node in parser.read_events():
                if event == 'start':
                    depth += 1
                    count += 1
                    require(depth <= 12 and count <= 50000, 'JUNIT_INVALID')
                    if depth == 1:
                        roots.append(node)
                else:
                    depth -= 1
        parser.close()
    except (ElementTree.ParseError, UnicodeError):
        raise Rejected('JUNIT_INVALID') from None
    require(len(roots) == 1 and roots[0].tag == 'testsuites' and len(roots[0]) == 1, 'JUNIT_INVALID')
    suite = roots[0][0]
    require(suite.tag == 'testsuite' and all(child.tag in ('testcase', 'properties') for child in suite),
            'JUNIT_INVALID')
    results = {}
    for case in suite.findall('testcase'):
        keys = case.findall('./properties/property[@name="krx_nodeid"]')
        require(len(keys) == 1 and keys[0].get('value'), 'JUNIT_ID_AMBIGUOUS')
        node = keys[0].get('value')
        require(node not in results, 'JUNIT_ID_AMBIGUOUS')
        kinds = {'error': 'ERROR', 'failure': 'FAIL', 'skipped': 'SKIP'}
        require(all(child.tag in (*kinds, 'properties', 'system-out', 'system-err') for child in case),
                'JUNIT_INVALID')
        outcomes = [kinds[child.tag] for child in case if child.tag in kinds]
        require(len(outcomes) <= 1, 'JUNIT_ID_AMBIGUOUS')
        results[node] = outcomes[0] if outcomes else 'PASS'
    for field, kind in (('tests', None), ('errors', 'ERROR'), ('failures', 'FAIL'), ('skipped', 'SKIP')):
        expected = len(results) if kind is None else list(results.values()).count(kind)
        require(suite.get(field) == str(expected), 'JUNIT_MISMATCH')
    return results


def convert_pytest(junit, events_raw, log, exit_code):
    events = decode_json(events_raw)
    shape(events, 'collected_test_ids test_results collected executed exit_code outcomes')
    collected = ids(events['collected_test_ids'])
    require(bool(collected), 'COLLECTION_EMPTY')
    require(type(events['test_results']) is list, 'SCHEMA_INVALID')
    for row in events['test_results']:
        shape(row, 'test_id outcome')
        label(row['test_id'])
        require(row['outcome'] in OUTCOMES, 'SCHEMA_INVALID')
    results = {row['test_id']: row for row in events['test_results']}
    require(len(results) == len(events['test_results']), 'TEST_IDS_MISMATCH')
    require(collected == results.keys(), 'EXECUTION_MISSING')
    require(junit_results(junit) == {node: row['outcome'] for node, row in results.items()}, 'JUNIT_MISMATCH')
    summary = summarize(collected, list(results.values()), exit_code)
    claimed = {key: events[key] for key in summary}
    require(canonical(claimed) == canonical(summary), 'RESULT_SUMMARY_MISMATCH')
    lines = [line for line in log.splitlines() if line.startswith(SUMMARY_PREFIX)]
    require(len(lines) == 1 and lines[0] == SUMMARY_PREFIX + canonical(summary).strip(),
            'LOG_SUMMARY_MISMATCH')
    failed = summary['outcomes']['ERROR'] + summary['outcomes']['FAIL']
    require(exit_code == (1 if failed else 0), 'RESULT_SUMMARY_MISMATCH')
    return canonical({key: events[key] for key in ('collected_test_ids', 'test_results')}), summary


@dataclass(frozen=True)
class ExecutionAuthority:
    authority_raw: bytes
    approval_raw: bytes
    authority: dict
    approval: dict
    plan: dict
    issued_at: datetime
    valid_from: datetime
    expires_at: datetime
    clock_skew_seconds: int

    def require_active(self, now):
        require(now >= self.issued_at, 'APPROVAL_ISSUED_IN_FUTURE')
        require(now >= self.valid_from, 'APPROVAL_NOT_YET_VALID')
        require(now < self.expires_at, 'APPROVAL_EXPIRED')

    def bindings(self):
        return {
            'authority_sha256': hash_bytes(self.authority_raw),
            'approval_sha256': hash_bytes(self.approval_raw),
            'validity_policy_sha256': self.authority['validity_policy_sha256'],
            'plan_sha256': self.authority['plan_sha256'],
            'approval_type': self.authority['approval_type'],
            'candidate_commit': self.plan['candidate'], 'candidate_tree': self.plan['tree'],
            'expires_at': self.approval['approval_scope']['valid_until'],
        }


def utc_clock():
    try:
        now = datetime.now(timezone.utc)
        require(now.tzinfo is timezone.utc, 'APPROVAL_CLOCK_FAILED')
        return now
    except (OSError, OverflowError, ValueError):
        raise Rejected('APPROVAL_CLOCK_FAILED') from None


def pinned_document(path, pin, reason):
    require(pin is not None, 'AUTHORITY_PIN_REQUIRED')
    try:
        raw = read_file(path, MAX_INPUT)
    except Rejected as error:
        if error.code != 'RESULT_UNAVAILABLE':
            raise
        raise Rejected(reason + '_UNAVAILABLE') from None
    check_hash(raw, pin, reason + '_PIN_MISMATCH')
    return raw


def approval_validity(approval, authority, policy_raw):
    policy = decode_json(policy_raw)
    shape(policy, 'schema_version approval_types')
    version(policy)
    approval_type = label(authority['approval_type'])
    require(approval_type in ('development', 'independent-qa'), 'APPROVAL_TYPE_UNSUPPORTED')
    require(type(policy['approval_types']) is dict and approval_type in policy['approval_types'],
            'APPROVAL_POLICY_INVALID')
    for key, limits in policy['approval_types'].items():
        require(key in ('development', 'independent-qa', 'official-ci', 'merge'), 'APPROVAL_POLICY_INVALID')
        shape(limits, 'max_validity_seconds clock_skew_seconds')
        maximum, skew = limits['max_validity_seconds'], limits['clock_skew_seconds']
        require(type(maximum) is int and type(skew) is int and 0 <= skew < maximum,
                'APPROVAL_POLICY_INVALID')
    limits = policy['approval_types'][approval_type]
    scope = approval['approval_scope']
    shape(scope, 'purpose ref valid_from valid_until approval_reference')
    require(scope['purpose'] == 'g1-b3-regression' and scope['ref'] == 'refs/heads/develop',
            'SCOPE_MISMATCH')
    label(scope['approval_reference'])
    issued, start, end = map(timestamp, (authority['issued_at'], scope['valid_from'], scope['valid_until']))
    require(issued <= start < end, 'APPROVAL_WINDOW_INVALID')
    require((end - issued).total_seconds() <= limits['max_validity_seconds'], 'APPROVAL_MAX_PERIOD_EXCEEDED')
    return issued, start, end, limits['clock_skew_seconds']


def execution_preflight(args):
    # Verify the caller's Authority pin against exactly the bytes we decode,
    # before reading a plan, invoking Git, or loading candidate-controlled data.
    authority_raw = pinned_document(args.authority, args.authority_sha256, 'AUTHORITY')
    authority = decode_json(authority_raw)
    require(type(authority.get('schema_version')) is int and authority['schema_version'] == 2,
            'SCHEMA_UNSUPPORTED')
    shape(authority, 'schema_version authority_kind state issuer approval_sha256 policy_commit '
          'plan_sha256 validity_policy_sha256 approval_type issued_at')
    require(authority['authority_kind'] == 'synthetic' and args.allow_synthetic_authority,
            'AUTHORITY_KIND_UNAPPROVED')
    require(authority['state'] == 'active', 'AUTHORITY_INACTIVE')
    approval_raw = pinned_document(args.approval, authority['approval_sha256'], 'APPROVAL')
    approval = decode_json(approval_raw)
    shape(approval, IDENTITY + ' required_test_ids approved_new_test_ids approved_skips expected_tools '
          'approved_by approval_scope resource_policy')
    identity(approval)
    require(label(authority['issuer']) == label(approval['approved_by']), 'AUTHORITY_ISSUER_MISMATCH')
    policy_raw = pinned_document(args.validity_policy, args.validity_policy_sha256, 'VALIDITY_POLICY')
    require(hash_bytes(policy_raw) == fingerprint(authority['validity_policy_sha256']), 'AUTHORITY_BINDING_MISMATCH')
    validity = approval_validity(approval, authority, policy_raw)
    now = utc_clock()
    require(now >= validity[0], 'APPROVAL_ISSUED_IN_FUTURE')
    require(now >= validity[1], 'APPROVAL_NOT_YET_VALID')
    require(now < validity[2], 'APPROVAL_EXPIRED')
    require(args.plan_sha256 == fingerprint(authority['plan_sha256']), 'AUTHORITY_BINDING_MISMATCH')
    plan = read_execution_plan(args.plan, args.plan_sha256)
    require(plan['approval_sha256'] == authority['approval_sha256']
            and plan['policy_commit'] == fingerprint(authority['policy_commit'], OID),
            'AUTHORITY_BINDING_MISMATCH')
    require((approval['trusted_baseline_commit'], approval['candidate_commit'], approval['candidate_tree'])
            == (plan['base'], plan['candidate'], plan['tree']), 'SCOPE_MISMATCH')
    checkout = absolute_path(plan['checkout']).resolve()
    for path in (args.authority, args.approval, args.validity_policy, args.plan, args.resources):
        require(not path.resolve().is_relative_to(checkout), 'AUTHORITY_PATH_UNAPPROVED')
    return ExecutionAuthority(authority_raw, approval_raw, authority, approval, plan, *validity)


def approval_clock_consistent(before, monotonic_before, after, skew):
    elapsed = time.monotonic() - monotonic_before
    require(abs((after - before).total_seconds() - elapsed) <= skew, 'APPROVAL_CLOCK_SKEW')


def validate_run_lifecycle(binding, before, record, checked):
    started, finished = timestamp(record['started_at']), timestamp(record['finished_at'])
    require(before <= started <= finished <= checked, 'APPROVAL_CLOCK_SKEW')
    require(binding.valid_from <= before, 'APPROVAL_NOT_YET_VALID')
    require(finished < binding.expires_at, 'APPROVAL_EXPIRED_DURING_EXECUTION')


def record_lifecycle(directory, binding, before, record, checked, reason):
    evidence = {
        'schema_version': 1, **binding.bindings(),
        'preflight_at': before.isoformat().replace('+00:00', 'Z'),
        'started_at': record['started_at'], 'finished_at': record['finished_at'],
        'postflight_at': checked.isoformat().replace('+00:00', 'Z'),
        'preflight': 'passed', 'postflight': reason,
        'candidate_started': record['started_at'] is not None,
    }
    raw = canonical(evidence)
    try:
        write_evidence_file(directory / 'approval-lifecycle.json', raw)
    except OSError:
        raise Rejected('EVIDENCE_WRITE_FAILED') from None
    return hash_bytes(raw)


def execution_approval(approval, observed):
    environment, tools, inspected = observed
    require(environment == approval['environment']
            and tools_by_name(tools) == tools_by_name(approval['expected_tools']), 'FINGERPRINT_MISMATCH')
    require(approval['runner_sha256'] == next(row['sha256'] for row in tools if row['name'] == 'runner'),
            'FINGERPRINT_MISMATCH')
    return approval


def approved_execution_resources(path, approval):
    raw = read_file(path, MAX_INPUT)
    shape(approval['resource_policy'], 'policy_id policy_sha256')
    check_hash(raw, approval['resource_policy']['policy_sha256'], 'RESOURCE_POLICY_UNAPPROVED')
    caps = validate_resources(raw)
    require(caps['policy_id'] == approval['resource_policy']['policy_id'], 'RESOURCE_POLICY_UNAPPROVED')
    return caps


def produce_execution(args, output):
    output.update(stage='authority_preflight', candidate_started=False, evidence_status='not_created',
                  log_status='not_created')
    binding = execution_preflight(args)
    plan = binding.plan
    checkout = absolute_path(plan['checkout'])
    output_dir = args.output_dir.resolve()
    require(not output_dir.is_relative_to(checkout), 'INVALID_PATH')
    entries = observe_git(plan)
    before = observe_checkout(plan, entries)
    observed = collect_environment(plan)
    approval = execution_approval(binding.approval, observed)
    manifest = read_file(checkout / MANIFEST, MAX_INPUT)
    skip_raw = read_file(checkout / SKIP_POLICY, MAX_INPUT)
    check_hash(manifest, approval['test_manifest_sha256'])
    check_hash(skip_raw, approval['policy_sha256'])
    approval_fields(approval, manifest_ids(manifest), skip_policy(skip_raw))
    caps = approved_execution_resources(args.resources, approval)
    args.runner = absolute_path(plan['runner'])
    args.runner_sha256 = approval['runner_sha256']
    args.resource_sha256 = approval['resource_policy']['policy_sha256']
    args.cwd = checkout
    env = {'PATH': observed[2]['path'], 'LC_ALL': 'C.UTF-8', 'HOME': str(output_dir),
           'XDG_CACHE_HOME': str(output_dir / 'cache'), 'TMPDIR': str(output_dir),
           'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'KRX_PRIVATE_DIR': '',
           'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
           'KRX_CHROMIUM_EXECUTABLE': plan['tools']['chromium']}
    failure = None
    preflight_at = utc_clock()
    preflight_tick = time.monotonic()

    def launch_guard():
        require(execution_preflight(args) == binding, 'AUTHORITY_BINDING_MISMATCH')
        now = utc_clock()
        approval_clock_consistent(preflight_at, preflight_tick, now, binding.clock_skew_seconds)
        binding.require_active(now)

    try:
        supervise_to_disk(args, output, runner_args=('_pytest', str(output_dir), plan['site_packages']),
                          environment=env, launch_guard=launch_guard)
    except Rejected as error:
        failure = error
    if not output['candidate_started']:
        raise failure
    supervision = output_dir / 'supervision.json'
    if not supervision.is_file():
        raise Rejected('EVIDENCE_WRITE_FAILED')
    record = decode_json(read_file(supervision, caps['input_bytes']))
    checked = utc_clock()
    postflight = 'passed'
    try:
        approval_clock_consistent(preflight_at, preflight_tick, checked, binding.clock_skew_seconds)
        validate_run_lifecycle(binding, preflight_at, record, checked)
        current = execution_preflight(args)
        require(current == binding, 'AUTHORITY_BINDING_MISMATCH')
        require(approved_execution_resources(args.resources, approval) == caps, 'RESOURCE_POLICY_UNAPPROVED')
        after = observe_checkout(plan, entries)
        require(after == before and collect_environment(plan) == observed, 'EXECUTION_INPUT_CHANGED')
    except Rejected as error:
        postflight = error.code
    lifecycle_sha = record_lifecycle(output_dir, binding, preflight_at, record, checked, postflight)
    if postflight != 'passed':
        if failure is not None:
            output['execution_reason'] = failure.code
        output.update(stage='authority_postflight', approval_lifecycle='failed')
        raise Rejected(postflight)
    if failure is not None and failure.code != 'EXECUTION_FAILED':
        raise failure
    files, converted, summary = execution_outputs(output_dir, record, caps)
    expected = ids(approval['required_test_ids']) | ids(approval['approved_new_test_ids'])
    actual = ids(decode_json(converted)['collected_test_ids'])
    require(actual == expected, 'TEST_IDS_MISMATCH')
    write_evidence_file(output_dir / 'results.json', converted)
    write_evidence_file(output_dir / 'execution.json', canonical({
        'schema_version': 2, 'approval_lifecycle_sha256': lifecycle_sha,
        'plan_sha256': args.plan_sha256, 'checkout': plan['checkout'],
        'checkout_kind': plan['checkout_kind'], 'checkout_commit': plan['checkout_commit'],
        'tree': plan['tree'], 'policy_commit': plan['policy_commit'], 'before': before, 'after': after,
        'environment': observed[0], 'tools': observed[1], 'environment_inputs': observed[2],
        'converter_sha256': next(row['sha256'] for row in observed[1] if row['name'] == 'verifier'),
        'files': files | {'results.json': hash_bytes(converted)}, 'summary': summary,
        'conversion_status': 'converted',
    }))
    if failure is not None:
        raise failure
    output['reason'] = 'EXECUTION_EVIDENCE_COLLECTED'


def execution_outputs(directory, record, caps):
    bounds = {'junit.xml': min(caps['input_bytes'], caps['file_bytes']), 'pytest-events.json': caps['input_bytes'],
              'raw.log': caps['output_bytes'], 'supervision.json': caps['input_bytes']}
    streams = {name: read_file(directory / name, limit) for name, limit in bounds.items()}
    check_hash(streams['raw.log'], record['raw_log_sha256'], 'INTEGRITY_MISMATCH')
    converted, summary = convert_pytest(streams['junit.xml'], streams['pytest-events.json'],
                                       streams['raw.log'], record['execution_exit_code'])
    return {name: hash_bytes(raw) for name, raw in streams.items()}, converted, summary


def verify_connected_execution(args):
    binding = execution_preflight(args)
    plan = binding.plan
    directory = args.execution_dir
    caps = approved_execution_resources(args.resources, binding.approval)
    raw = read_file(directory / 'execution.json', caps['input_bytes'])
    check_hash(raw, args.execution_sha256, 'AUTHORITY_UNVERIFIED')
    execution = decode_json(raw)
    require(type(execution.get('schema_version')) is int and execution['schema_version'] == 2, 'SCHEMA_UNSUPPORTED')
    shape(execution, 'schema_version plan_sha256 checkout checkout_kind checkout_commit tree policy_commit '
          'before after environment tools environment_inputs converter_sha256 files summary conversion_status '
          'approval_lifecycle_sha256')
    require(execution['plan_sha256'] == args.plan_sha256 and execution['conversion_status'] == 'converted'
            and all(execution[key] == plan[key] for key in ('checkout', 'checkout_kind', 'checkout_commit',
                                                          'tree', 'policy_commit')), 'SCOPE_MISMATCH')
    entries = observe_git(plan)
    checkout_fingerprint = observe_checkout(plan, entries)
    require(execution['before'] == execution['after'] == checkout_fingerprint, 'CHECKOUT_MISMATCH')
    current = collect_environment(plan)
    require((execution['environment'], execution['tools'], execution['environment_inputs']) == current,
            'FINGERPRINT_MISMATCH')
    approval = execution_approval(binding.approval, current)
    require(execution['converter_sha256'] == next(row['sha256'] for row in current[1] if row['name'] == 'verifier'),
            'FINGERPRINT_MISMATCH')
    record = decode_json(read_file(directory / 'supervision.json', caps['input_bytes']))
    require(type(record.get('execution_exit_code')) is int and record['execution_exit_code'] == 0,
            'EXECUTION_FAILED')
    files, converted, summary = execution_outputs(directory, record, caps)
    require(summary['outcomes']['SKIP'] == 0, 'SKIP_NOT_APPROVED')
    require(execution['files'] == files | {'results.json': hash_bytes(converted)}
            and canonical(execution['summary']) == canonical(summary), 'INTEGRITY_MISMATCH')
    require(read_file(directory / 'results.json', caps['input_bytes']) == converted, 'INTEGRITY_MISMATCH')
    lifecycle_raw = read_file(directory / 'approval-lifecycle.json', caps['input_bytes'])
    check_hash(lifecycle_raw, execution['approval_lifecycle_sha256'], 'INTEGRITY_MISMATCH')
    lifecycle = decode_json(lifecycle_raw)
    bindings = binding.bindings()
    shape(lifecycle, 'schema_version preflight_at started_at finished_at postflight_at preflight postflight '
          'candidate_started ' + ' '.join(bindings))
    version(lifecycle)
    require(all(lifecycle[key] == value for key, value in bindings.items())
            and lifecycle['preflight'] == lifecycle['postflight'] == 'passed'
            and lifecycle['candidate_started'] is True
            and all(lifecycle[key] == record[key] for key in ('started_at', 'finished_at')),
            'AUTHORITY_BINDING_MISMATCH')
    now = utc_clock()
    checked = timestamp(lifecycle['postflight_at'])
    require(checked <= now, 'APPROVAL_CLOCK_SKEW')
    validate_run_lifecycle(binding, timestamp(lifecycle['preflight_at']), record, checked)
    require(execution_preflight(args) == binding, 'AUTHORITY_BINDING_MISMATCH')
    binding.require_active(utc_clock())
    require(ids(decode_json(converted)['collected_test_ids']) ==
            ids(approval['required_test_ids']) | ids(approval['approved_new_test_ids']), 'TEST_IDS_MISMATCH')
    args.results, args.log, args.supervision = (directory / name for name in
                                               ('results.json', 'raw.log', 'supervision.json'))
    args.runner = absolute_path(plan['runner'])
    return verify_evidence(args, args.authority_sha256, args.observation_sha256, args.repository,
                           now, binding=binding)


class EvidenceParser(argparse.ArgumentParser):
    def error(self, _message):
        raise Rejected('SCHEMA_INVALID')


def parser():
    root = EvidenceParser(description=__doc__)
    commands = root.add_subparsers(dest='mode', required=True)
    verify = commands.add_parser('verify')
    for name in ('authority', 'approval', 'observation', 'receipt', 'resources', 'runner',
                 'supervision', 'results', 'log', 'repository'):
        verify.add_argument('--' + name, type=valid_path, required=True)
    verify.add_argument('--authority-sha256')
    verify.add_argument('--observation-sha256')
    supervise_command = commands.add_parser('supervise')
    for name in ('runner', 'resources', 'cwd', 'output-dir'):
        supervise_command.add_argument('--' + name, type=valid_path, required=True)
    supervise_command.add_argument('--runner-sha256', required=True)
    supervise_command.add_argument('--resource-sha256', required=True)
    execute = commands.add_parser('execute')
    connected = commands.add_parser('verify-execution')
    for command in (execute, connected):
        command.add_argument('--plan', type=valid_path, required=True)
        command.add_argument('--plan-sha256', required=True)
        command.add_argument('--approval', type=valid_path, required=True)
        command.add_argument('--resources', type=valid_path, required=True)
        command.add_argument('--authority', type=valid_path, required=True)
        command.add_argument('--authority-sha256')
        command.add_argument('--validity-policy', type=valid_path, required=True)
        command.add_argument('--validity-policy-sha256')
        command.add_argument('--allow-synthetic-authority', action='store_true')
    execute.add_argument('--output-dir', type=valid_path, required=True)
    for name in ('repository', 'observation', 'receipt', 'execution-dir'):
        connected.add_argument('--' + name, type=valid_path, required=True)
    for name in ('observation', 'execution'):
        connected.add_argument('--' + name + '-sha256', required=True)
    return root


def main(argv=None):
    output = {'schema_version': 1, 'mode': None, 'contract_matched': False,
              'official_metadata_verified': False, 'operational_approval': False,
              'candidate_commit': None, 'execution_exit_code': None}
    try:
        args = parser().parse_args(argv)
        output['mode'] = args.mode
        if args.mode == 'verify':
            output['candidate_commit'] = verify_evidence(
                args, args.authority_sha256, args.observation_sha256,
                args.repository, datetime.now(timezone.utc),
            )
            output.update(reason='EVIDENCE_MATCHED', contract_matched=True, execution_exit_code=0)
        elif args.mode == 'verify-execution':
            output['candidate_commit'] = verify_connected_execution(args)
            output.update(reason='EVIDENCE_MATCHED', contract_matched=True, execution_exit_code=0,
                          execution_evidence_verified=True)
        elif args.mode == 'execute':
            produce_execution(args, output)
        else:
            supervise_to_disk(args, output)
        status = 0
    except Rejected as error:
        output['reason'] = error.code
        status = 2 if error.code in ('VERIFIER_ERROR', 'EVIDENCE_WRITE_FAILED') else 1
    except (OSError, subprocess.SubprocessError, MemoryError):
        output['reason'] = 'VERIFIER_ERROR'
        status = 2
    print(json.dumps(output, sort_keys=True))
    return status


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '_pytest':
        raise SystemExit(pytest_runner(Path(sys.argv[2]), sys.argv[3]))
    raise SystemExit(main())

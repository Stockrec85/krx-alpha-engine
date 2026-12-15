"""Verify PM17 regression evidence against externally pinned local records.

The exit status describes contract matching. The caller must protect the pins,
repository, runtime, and observation channel outside the candidate execution.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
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


def verify_evidence(inputs, authority_pin, observation_pin, repository, now):
    # Pins arrive through trusted channels. A caller who chooses its own pins
    # can create a consistent synthetic record, never official authorization.
    require(authority_pin is not None and observation_pin is not None, 'AUTHORITY_UNVERIFIED')
    authority_raw = read_file(inputs.authority, MAX_INPUT)
    check_hash(authority_raw, authority_pin, 'AUTHORITY_UNVERIFIED')
    authority = decode_json(authority_raw)
    shape(authority, 'schema_version approval_sha256 policy_commit')
    version(authority)
    approval_raw = read_file(inputs.approval, MAX_INPUT)
    check_hash(approval_raw, authority['approval_sha256'], 'AUTHORITY_UNVERIFIED')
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


def run_bounded(code, caps, cwd, buffer, record):
    import tempfile

    # The setup marker is separate from the runner log and is written only
    # after all rlimits have been installed in the child.
    with tempfile.TemporaryFile() as staged, tempfile.TemporaryFile() as setup:
        staged.write(code)
        staged.seek(0)
        started = utc_now()
        deadline = time.monotonic() + caps['timeout_seconds']
        process = subprocess.Popen(
            [sys.executable, '-I', '-S', '-B', '-c', SUPERVISOR,
             str(caps['address_space_bytes']), str(caps['max_user_processes']),
             str(caps['file_bytes']), str(setup.fileno())],
            cwd=cwd, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8'},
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


def supervise(runner, runner_pin, resource_record, resource_pin, cwd):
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
        run_bounded(code, caps, cwd, buffer, record)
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


def supervise_to_disk(args, output):
    output.update(evidence_status='not_created', stage='output_preparation', log_status='not_created')
    try:
        args.output_dir.mkdir(mode=0o700)
    except OSError:
        raise Rejected('EVIDENCE_WRITE_FAILED') from None
    try:
        log, record = supervise(args.runner, args.runner_sha256, args.resources, args.resource_sha256, args.cwd)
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
    raise SystemExit(main())

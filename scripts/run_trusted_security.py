"""Run the repository security checks from an operator-managed Linux installation."""

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from types import ModuleType


AUTHORITY_FILE = Path('/etc/krx-alpha-engine/trusted-security.json')
OFFICIAL_REPOSITORY = 'Stockrec85/krx-alpha-engine'
SHA = re.compile(r'[0-9a-f]{40}')
DIGEST = re.compile(r'[0-9a-f]{64}')
TOOLS = ('python', 'git', 'gitleaks')
SCRIPTS = ('run_trusted_security', 'check_public_paths')
ISOLATED = sys.flags.isolated and sys.flags.no_site
CHECKS = ('public_paths', 'secret_history', 'incremental_diff')
NOT_RUN = 'not_run'
SUCCESS = 'success'
FAILURE = 'failure'
DIAGNOSTIC_SUCCESS_EXIT = 3


class SecurityError(Exception):
    """A public reason code. No command output or file names accompany it."""


@dataclass(frozen=True)
class Snapshot:
    repository: str
    target: str
    pr: int | None
    base: str
    head: str
    head_tree: str
    merge: str
    merge_tree: str


def checksum(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def protected_file(path):
    """The OS administrator, outside the release process, owns the trust roots."""
    resolved = path.resolve(strict=True)
    if not path.is_absolute() or path != resolved:
        raise SecurityError('unprotected_authority_path')
    for location in (path, *path.parents):
        info = location.stat()
        if info.st_uid != 0 or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise SecurityError('unprotected_authority_path')
    if not path.is_file():
        raise SecurityError('authority_file_invalid')
    return path


def read_record(path):
    if not path.is_file():
        raise SecurityError('input_record_unavailable')
    with path.open('rb') as stream:
        contents = stream.read(65537)
    if len(contents) > 65536:
        raise SecurityError('input_record_too_large')
    try:
        value = json.loads(contents)
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
        raise SecurityError('input_record_invalid') from None
    if not isinstance(value, dict):
        raise SecurityError('input_record_invalid')
    return value


def verify_pin(record):
    try:
        path = protected_file(Path(record['path']))
        digest = checksum(path)
    except FileNotFoundError:
        raise SecurityError('trusted_pin_unavailable') from None
    if not DIGEST.fullmatch(record['sha256']) or digest != record['sha256']:
        raise SecurityError('trusted_pin_mismatch')
    return path


def read_pinned_source(record):
    path = protected_file(Path(record['path']))
    source = path.read_bytes()
    if not DIGEST.fullmatch(record['sha256']) or sha256(source).hexdigest() != record['sha256']:
        raise SecurityError('trusted_pin_mismatch')
    return source


def load_authority():
    if not sys.platform.startswith('linux') or not ISOLATED:
        raise SecurityError('isolated_linux_launcher_required')
    if os.geteuid() == 0:
        raise SecurityError('privileged_launcher_forbidden')
    authority = read_record(protected_file(AUTHORITY_FILE))
    if (type(authority['schema']) is not int or authority['schema'] != 1
            or authority['repository'] != OFFICIAL_REPOSITORY
            or authority['target'] not in ('refs/heads/main', 'refs/heads/develop')
            or not SHA.fullmatch(authority['base'])
            or not re.fullmatch(r'[a-zA-Z0-9_.-]{1,64}', authority['scope'])
            or not DIGEST.fullmatch(authority['scope_sha256'])
            or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', authority['gitleaks_version'])):
        raise SecurityError('authority_record_invalid')

    tools = {name: verify_pin(authority['tools'][name]) for name in TOOLS}
    launcher = verify_pin(authority['scripts']['run_trusted_security'])
    policy = verify_pin(authority['policy'])
    if (tools['python'] != Path(sys.executable).resolve()
            or tools['git'].name != 'git'
            or launcher != Path(__file__).resolve()):
        raise SecurityError('trusted_runtime_mismatch')
    guard_source = read_pinned_source(authority['scripts']['check_public_paths'])
    return authority, tools, guard_source, policy


def validate_snapshot(snapshot, authority, mode, git=None):
    if (snapshot.repository != authority['repository'] or snapshot.target != authority['target']
            or snapshot.base != authority['base']):
        raise SecurityError('trusted_baseline_mismatch')
    if ((snapshot.pr is not None or mode == 'approval')
            and (type(snapshot.pr) is not int or snapshot.pr < 1)):
        raise SecurityError('candidate_pr_invalid')
    references = (snapshot.base, snapshot.head, snapshot.head_tree, snapshot.merge, snapshot.merge_tree)
    if any(not isinstance(oid, str) or not SHA.fullmatch(oid) for oid in references):
        raise SecurityError('candidate_oid_invalid')
    if git is None:
        return
    for commit in (snapshot.base, snapshot.head, snapshot.merge):
        try:
            object_type = git('cat-file', '-t', commit).strip()
        except SecurityError:
            raise SecurityError('candidate_commit_unavailable') from None
        if object_type != b'commit':
            raise SecurityError('candidate_commit_invalid')
    parents = git('show', '-s', '--format=%P', snapshot.merge).decode('ascii').split()
    head_tree = git('rev-parse', snapshot.head + '^{tree}').decode('ascii').strip()
    merge_tree = git('rev-parse', snapshot.merge + '^{tree}').decode('ascii').strip()
    if (parents != [snapshot.base, snapshot.head] or head_tree != snapshot.head_tree
            or merge_tree != snapshot.merge_tree or merge_tree != head_tree):
        raise SecurityError('candidate_parent_or_tree_mismatch')
    git('merge-base', '--is-ancestor', snapshot.base, snapshot.head)
    git('fsck', '--strict', '--no-reflogs', snapshot.merge)


def run_command(program, arguments, cwd, env, input=None, *, capture=True):
    return subprocess.run(
        [str(program), *arguments], cwd=cwd, env=env, input=input,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        check=False, timeout=120,
    )


def prepare_scan_repository(workspace, bundle, git_path):
    try:
        mode = bundle.stat().st_mode
    except OSError:
        raise SecurityError('candidate_bundle_unavailable') from None
    if not stat.S_ISREG(mode):
        raise SecurityError('candidate_bundle_invalid')
    git_dir = workspace / 'objects'
    git_dir.mkdir()
    empty = workspace / 'empty'
    empty.mkdir()
    env = {
        'PATH': str(git_path.parent), 'HOME': str(empty), 'XDG_CONFIG_HOME': str(empty),
        'LC_ALL': 'C', 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
        'GIT_ATTR_NOSYSTEM': '1', 'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_TERMINAL_PROMPT': '0',
        'GIT_ALLOW_PROTOCOL': '', 'GIT_CONFIG_COUNT': '2',
        'GIT_CONFIG_KEY_0': 'core.hooksPath', 'GIT_CONFIG_VALUE_0': os.devnull,
        'GIT_CONFIG_KEY_1': 'core.attributesFile', 'GIT_CONFIG_VALUE_1': os.devnull,
    }

    def git(*arguments, input=None, capture=True):
        result = run_command(git_path, arguments, git_dir, env, input, capture=capture)
        if result.returncode:
            raise SecurityError('git_object_check_failed')
        return result.stdout

    git('init', '--bare', '--template=')
    try:
        git('bundle', 'unbundle', str(bundle.absolute()))
    except SecurityError:
        raise SecurityError('candidate_bundle_import_failed') from None
    if git('rev-parse', '--is-shallow-repository').strip() != b'false':
        raise SecurityError('candidate_history_shallow')
    return git, git_dir, env


def run_trusted_checks(snapshot, git, git_dir, env, path_guard, scanner, policy, expected_version, checks):
    revisions = (snapshot.base + '..' + snapshot.merge,)
    entries = set(path_guard.tree_entries(snapshot.merge_tree, git))
    entries.update(path_guard.historical_entries(revisions, git))
    blocked, invalid_example = path_guard.verify_entries(entries, git)
    checks['public_paths'] = FAILURE if blocked or invalid_example else SUCCESS
    if checks['public_paths'] == FAILURE:
        return 'public_paths_rejected'

    version = run_command(scanner, ['version'], git_dir, env)
    if version.returncode or version.stdout.strip() != expected_version.encode('ascii'):
        checks['secret_history'] = FAILURE
        return 'scanner_version_mismatch'
    # A verifier-owned empty ignore file prevents use of candidate suppression input.
    ignore = git_dir.parent / 'empty.ignore'
    ignore.touch()
    log = ' '.join(('--full-history', '-m', '--root', '--no-ext-diff', '--no-textconv', '--text', *revisions))
    scan = run_command(scanner, [
        'git', '--redact=100', '--no-banner', '--ignore-gitleaks-allow', '--exit-code=42',
        '--config', str(policy), '--gitleaks-ignore-path', str(ignore), '--log-opts=' + log, '.',
    ], git_dir, env, capture=False)
    checks['secret_history'] = FAILURE if scan.returncode else SUCCESS
    if scan.returncode:
        return 'secret_finding' if scan.returncode == 42 else 'scanner_failed'

    try:
        git('diff', '--no-ext-diff', '--no-textconv', '--text', '--check',
            snapshot.base, snapshot.merge, '--', capture=False)
    except SecurityError:
        checks['incremental_diff'] = FAILURE
        return 'incremental_diff_failed'
    checks['incremental_diff'] = SUCCESS
    return 'checks_passed'


def binding_digest(binding):
    return sha256(json.dumps(binding, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def build_evidence(mode, snapshot, authority, checks, reason, started_at, prior=None, *, binding_verified=False):
    complete = (binding_verified and reason == 'checks_passed'
                and all(checks[name] == SUCCESS for name in CHECKS))
    binding = None
    if binding_verified:
        binding = {
            'snapshot': asdict(snapshot), 'scope': authority['scope'],
            'scope_sha256': authority['scope_sha256'],
            'policy_sha256': authority['policy']['sha256'],
            'scripts': {name: authority['scripts'][name]['sha256'] for name in SCRIPTS},
            'tools': {name: authority['tools'][name]['sha256'] for name in TOOLS},
            'gitleaks_version': authority['gitleaks_version'],
        }
    fingerprint = binding_digest(binding) if binding else None
    return {
        'schema': 1, 'mode': mode, 'status': SUCCESS if complete else (
            FAILURE if binding_verified or FAILURE in checks.values() else NOT_RUN),
        'reason': reason, 'checks': checks, 'binding': binding, 'binding_sha256': fingerprint,
        'approval_checks_passed': mode == 'approval' and complete,
        'approval_granted': False,
        'official_metadata_verified': False,
        'prior_binding_matches': (
            bool(fingerprint and prior.get('binding_sha256') == fingerprint
                 and prior.get('binding') == binding) if prior is not None else None),
        'execution': {'identity': 'local_process_unverified', 'started_utc': started_at,
                      'finished_utc': datetime.now(timezone.utc).isoformat()},
        'external_review': None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('approval', 'diagnostic'), required=True)
    parser.add_argument('--candidate', type=Path, required=True, help='Candidate snapshot JSON')
    parser.add_argument('--bundle', type=Path, required=True, help='Self-contained Git bundle')
    parser.add_argument('--prior-evidence', type=Path, help='Compare binding, never reuse results')
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    checks = dict.fromkeys(CHECKS, NOT_RUN)
    snapshot = authority = prior = None
    verified = False
    try:
        authority, tools, guard_source, policy = load_authority()
        snapshot = Snapshot(**read_record(args.candidate))
        validate_snapshot(snapshot, authority, args.mode)
        prior = read_record(args.prior_evidence) if args.prior_evidence else None
        # SourceFileLoader may use an unpinned bytecode cache. Execute the verified input directly.
        guard = ModuleType('trusted_public_paths')
        exec(compile(guard_source, '<pinned check_public_paths>', 'exec'), guard.__dict__)
        with tempfile.TemporaryDirectory(prefix='krx-security-', dir='/tmp') as temp:
            git, git_dir, env = prepare_scan_repository(Path(temp), args.bundle, tools['git'])
            validate_snapshot(snapshot, authority, args.mode, git)
            verified = True
            reason = run_trusted_checks(snapshot, git, git_dir, env, guard,
                                        tools['gitleaks'], policy, authority['gitleaks_version'], checks)
    except SecurityError as error:
        reason = str(error)
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        reason = 'trusted_input_or_tool_unavailable'
    evidence = build_evidence(args.mode, snapshot, authority, checks, reason, started, prior,
                              binding_verified=verified)
    print(json.dumps(evidence, sort_keys=True))
    if evidence['status'] != SUCCESS:
        return 1
    return DIAGNOSTIC_SUCCESS_EXIT if args.mode == 'diagnostic' else 0


if __name__ == '__main__':
    raise SystemExit(main())

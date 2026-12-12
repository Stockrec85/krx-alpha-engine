"""Run the path guard and a redacted Gitleaks scan over the same commit scope."""

import argparse
import re
import subprocess

from check_public_paths import FULL_HISTORY, git_output, verify_paths


def resolve_scope(base):
    if git_output('rev-parse', '--is-shallow-repository').strip() != b'false':
        raise ValueError('Full Git checkout required for security checks.')

    if re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', base) and base.strip('0'):
        ancestor = subprocess.run(
            ['git', 'merge-base', '--is-ancestor', base, 'HEAD'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        if ancestor.returncode == 0:
            return (f'{base}..HEAD',), (base, 'HEAD')
    return FULL_HISTORY, ('HEAD',)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='', help='Commit SHA supplied by the event, if available')
    args = parser.parse_args()

    try:
        revisions, diff_scope = resolve_scope(args.base)
        count = int(git_output('rev-list', '--count', *revisions))
        print(f'Checking {"full accessible history" if revisions == FULL_HISTORY else "incoming history"}'
              f' ({count} commits).', flush=True)
        if verify_paths(revisions):
            return 1

        # Include roots and each merge-parent diff. Log opts apply only to verified SHAs or constants.
        leak_scan = subprocess.run(
            ['gitleaks', 'git', '--redact=100', '--no-banner', '--ignore-gitleaks-allow',
             '--log-opts=' + ' '.join(('--full-history', '-m', '--root', *revisions)), '.'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        if leak_scan.returncode:
            print('Gitleaks detected a finding or failed to scan. Inspect a redacted local report.')
            return 1
        print('Gitleaks passed.')

        # git diff --check can print offending source lines, so keep raw output offline.
        whitespace = subprocess.run(
            ['git', 'diff', '--check', *diff_scope, '--'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        if whitespace.returncode:
            print('Git diff check failed. Review the diff locally.')
            return 1
        print('Git diff check passed.')
    except ValueError as error:
        print(error)
        return 1
    except (OSError, subprocess.CalledProcessError):
        print('Security checks could not complete. Verify Git and Gitleaks locally.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

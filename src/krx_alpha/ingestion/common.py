"""Read-only transport, per-request pacing and private task checkpoints."""

import json
import logging
import os
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

LOG = logging.getLogger(__name__)


class CollectorError(Exception):
    """An error described using safe metadata only."""

    def __init__(self, code, *, retryable=False, retry_after=None):
        super().__init__(code)
        self.code = code
        self.retryable = retryable
        self.retry_after = retry_after


class Blocked(CollectorError):
    pass


class AuthenticationFailed(Blocked):
    pass


def require_env(*names):
    values = [os.getenv(name, '').strip() for name in names]
    if not all(values):
        raise Blocked('missing_credentials')
    return values


def safe_code(value):
    value = str(value)
    return value if re.fullmatch(r'[A-Z]{1,5}[0-9]{3,6}|-?[0-9]{1,4}', value) else 'unknown'


class Pace:
    def __init__(self, interval, attempts, *, sleep=time.sleep, clock=time.monotonic):
        self.interval = interval
        self.attempts = attempts
        self.sleep = sleep
        self.clock = clock
        self.next_call = 0
        self.call_count = 0

    def run(self, operation, label):
        for attempt in range(1, self.attempts + 1):
            self.sleep(max(0, self.next_call - self.clock()))
            self.next_call = self.clock() + self.interval
            self.call_count += 1
            try:
                return operation()
            except CollectorError as error:
                LOG.warning('%s %s attempt %d', label, error.code, attempt)
                if not error.retryable or attempt == self.attempts:
                    raise
                self.sleep(max(error.retry_after or 0, min(2 ** (attempt - 1), 30)))


class Transport:
    def __init__(self, pace, timeout, session=None):
        self.pace = pace
        self.timeout = timeout
        self.session = session or requests.Session()

    def request(self, method, url, *, label, validate=None, binary=False, observe_body=None, **kwargs):
        def operation():
            try:
                response = self.session.request(
                    method, url, timeout=(self.timeout, self.timeout),
                    allow_redirects=False, **kwargs,
                )
            except requests.Timeout:
                raise CollectorError('timeout', retryable=True) from None
            except requests.ConnectionError:
                raise CollectorError('connection_error', retryable=True) from None
            except requests.RequestException:
                raise CollectorError('http_request_failed') from None
            if not 200 <= response.status_code < 300:
                hint = response.headers.get('Retry-After', '')
                delay = int(hint) if hint.isascii() and hint.isdigit() else None
                # Very long provider wait windows are resumed in a later run.
                transient = response.status_code in (408, 425, 429, 500, 502, 503, 504)
                raise CollectorError(f'http_{response.status_code}',
                                     retryable=transient and (delay is None or delay <= 60),
                                     retry_after=delay)
            if observe_body is not None:
                observe_body(response.content, datetime.now(timezone.utc))
            if binary:
                return response.content
            try:
                payload = response.json()
            except ValueError:
                raise CollectorError('invalid_json') from None
            if not isinstance(payload, dict):
                raise CollectorError('invalid_payload')
            if validate:
                validate(payload)
            return payload, response.headers

        return self.pace.run(operation, label)


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def records(payload, field):
    value = payload.get(field)
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise CollectorError('invalid_' + field)
    return value


def private_root(directory, repo):
    directory = Path(directory).expanduser().resolve()
    if directory.is_relative_to(repo.resolve()):
        raise ValueError('private output must be outside the Git checkout')
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


class Checkpoints:
    """Each provider request unit is committed atomically and resumes by exact task key."""

    def __init__(self, directory):
        database = Path(directory) / 'phase1.sqlite3'
        if database.is_symlink():
            raise ValueError('private database must not be a symlink')
        self.connection = sqlite3.connect(database, timeout=30)
        self.connection.execute('''
            CREATE TABLE IF NOT EXISTS task_results (
                task TEXT PRIMARY KEY, provider TEXT NOT NULL, version TEXT NOT NULL,
                collected_at TEXT NOT NULL, payload TEXT NOT NULL
            )
        ''')
        self.connection.commit()
        if os.name != 'nt':
            database.chmod(0o600)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.connection.close()

    def run(self, provider, version, task, collect, *, refresh=False):
        key = json.dumps([provider, version, task], ensure_ascii=False, sort_keys=True)
        with self.connection:
            self.connection.execute('BEGIN IMMEDIATE')
            stored = self.connection.execute(
                'SELECT collected_at, payload FROM task_results WHERE task = ?', (key,),
            ).fetchone()
            if stored and not refresh:
                return json.loads(stored[1]), stored[0], True
            data = collect()
            timestamp = now_utc()
            payload = json.dumps(data, ensure_ascii=False, allow_nan=False)
            self.connection.execute(
                'INSERT OR REPLACE INTO task_results VALUES (?, ?, ?, ?, ?)',
                (key, provider, version, timestamp, payload),
            )
        return data, timestamp, False

"""Append-only private records for forward swing decisions and outcomes."""

from datetime import datetime, timedelta
import json

from .pilot_storage import canonical_json, digest


SCHEMA = """
CREATE TABLE IF NOT EXISTS decisions (
    entry_date TEXT PRIMARY KEY,
    frozen_at TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outcomes (
    entry_date TEXT REFERENCES decisions(entry_date),
    sha256 TEXT NOT NULL,
    evaluated_at TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (entry_date, sha256)
);
"""


def frozen_decision(db, day):
    stored = db.execute('SELECT sha256, payload FROM decisions WHERE entry_date = ?', [str(day)]).fetchone()
    if stored is None:
        return None
    sha, body = stored
    if digest(body) != sha:
        raise ValueError('frozen decision hash mismatch')
    return json.loads(body)


def freeze_decision(db, entry, now, payload):
    """Persist a decision only in its original opening window, once per entry date."""
    cutoff = entry.opens - timedelta(minutes=1)
    if not cutoff <= now < entry.opens:
        raise ValueError('decision can only be frozen in the scheduled minute before entry')
    if datetime.fromisoformat(payload['report']['input_cutoff']) != cutoff:
        raise ValueError('decision input cutoff does not match the scheduled cutoff')
    if payload['report']['entry_date'] != str(entry.day):
        raise ValueError('decision entry date does not match the scheduled session')
    contents = {**payload, 'frozen_at': now.isoformat()}
    body = canonical_json(contents)
    with db:
        db.execute('INSERT OR IGNORE INTO decisions VALUES (?, ?, ?, ?)',
                   [str(entry.day), now.isoformat(), digest(body), body])
    return frozen_decision(db, entry.day)


def append_outcome(db, day, now, payload):
    body = canonical_json(payload)
    sha = digest(body)
    with db:
        db.execute('INSERT OR IGNORE INTO outcomes VALUES (?, ?, ?, ?)',
                   [str(day), sha, now.isoformat(), body])
    return sha

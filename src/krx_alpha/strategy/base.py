"""Strategy inputs contain completed, available observations only."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol


@dataclass(frozen=True)
class Session:
    day: date
    opens: datetime
    closes: datetime


@dataclass(frozen=True)
class Bar:
    ticker: str
    day: date
    opens: datetime
    ends: datetime
    available_at: datetime | None
    open: int
    high: int
    low: int
    close: int
    volume: int
    revision: int | None = None


@dataclass(frozen=True)
class SignalContext:
    as_of: datetime
    history: tuple[Bar, ...]
    sessions: tuple[Session, ...]
    session_index: int


class Strategy(Protocol):
    name: str
    cadence: str
    interval_minutes: int
    hold_sessions: int
    signal_clock: str
    inputs: tuple[str, ...]
    history_limit: int

    def should_enter(self, context: SignalContext) -> bool: ...

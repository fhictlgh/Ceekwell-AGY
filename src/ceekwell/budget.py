"""Thread-safe in-process global daily LLM call counter (UTC day)."""

from __future__ import annotations

from datetime import date, datetime, timezone
import threading
from typing import Callable


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DailyBudget:
    """Tracks global model calls per UTC day and resets automatically at UTC midnight."""

    def __init__(self, cap: int, clock: Callable[[], datetime] | None = None) -> None:
        self._cap = max(0, cap)
        self._clock = clock or _utc_now
        self._lock = threading.Lock()
        self._day: date = self._clock().astimezone(timezone.utc).date()
        self._used: int = 0

    def _reset_if_new_day_locked(self) -> None:
        today = self._clock().astimezone(timezone.utc).date()
        if today != self._day:
            self._day = today
            self._used = 0

    def try_consume(self) -> bool:
        """Atomically increment the counter if below cap; returns True if allowed."""
        with self._lock:
            self._reset_if_new_day_locked()
            if self._used >= self._cap:
                return False
            self._used += 1
            return True

    def count(self) -> int:
        with self._lock:
            self._reset_if_new_day_locked()
            return self._used

    def remaining(self) -> int:
        with self._lock:
            self._reset_if_new_day_locked()
            return max(0, self._cap - self._used)

    @property
    def cap(self) -> int:
        return self._cap

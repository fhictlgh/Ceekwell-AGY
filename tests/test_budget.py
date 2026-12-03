from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from ceekwell.budget import DailyBudget


def test_consumes_up_to_cap_then_rejects():
    budget = DailyBudget(cap=3)
    assert budget.try_consume() is True
    assert budget.try_consume() is True
    assert budget.try_consume() is True
    assert budget.try_consume() is False
    assert budget.count() == 3
    assert budget.remaining() == 0


def test_resets_at_utc_midnight():
    current_time = [datetime(2026, 12, 3, 23, 59, 59, tzinfo=timezone.utc)]
    budget = DailyBudget(cap=2, clock=lambda: current_time[0])

    assert budget.try_consume() is True
    assert budget.try_consume() is True
    assert budget.try_consume() is False

    current_time[0] = datetime(2026, 12, 4, 0, 0, 0, tzinfo=timezone.utc)
    assert budget.count() == 0
    assert budget.remaining() == 2
    assert budget.try_consume() is True


def test_thread_safe_increments():
    budget = DailyBudget(cap=50)

    def worker(_: int) -> int:
        return sum(1 for _ in range(20) if budget.try_consume())

    with ThreadPoolExecutor(max_workers=10) as pool:
        total = sum(pool.map(worker, range(10)))

    assert total == 50
    assert budget.count() == 50

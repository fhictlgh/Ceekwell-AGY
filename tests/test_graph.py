import logging
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from ceekwell.budget import DailyBudget
from ceekwell.content_loader import load_content
from ceekwell.graph.build import build_tutor_graph, run_turn
from ceekwell.graph.guard import DeterministicGuard
from ceekwell.llm import BudgetExhaustedError, LLMCallError
from ceekwell.models import RouteDecision, StrategyTable, TableRow, TurnInput

T = TypeVar("T", bound=BaseModel)


class FakeLLMClient:
    def __init__(self, responses: list[Any], model_name: str = "fake-gpt-6.1-sol") -> None:
        self._responses = list(responses)
        self.model_name = model_name
        self.calls: list[tuple[str, list[Any]]] = []

    def invoke_structured(
        self,
        schema: type[T],
        messages: list[Any],
        *,
        budget: DailyBudget | None = None,
    ) -> T:
        if budget is not None and not budget.try_consume():
            raise BudgetExhaustedError("Daily budget reached")
        self.calls.append((schema.__name__, messages))
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


def _valid_table() -> StrategyTable:
    return StrategyTable(
        focus_step=3,
        rows=[
            TableRow(step=1, status="applied", applied="Selects studentno and count.", feedback="Clear output columns."),
            TableRow(step=2, status="applied", applied="Uses `results`.", feedback="Right table."),
            TableRow(step=3, status="partly", applied="No WHERE clause.", feedback="Which rows should be filtered before grouping?"),
            TableRow(step=4, status="applied", applied="Groups by `studentno`.", feedback="Matches the requested granularity."),
            TableRow(step=5, status="not_applicable", applied="No group filter.", feedback="No group filter is needed for this question."),
        ],
    )


def _bad_table() -> StrategyTable:
    return StrategyTable(
        focus_step=3,
        rows=[
            TableRow(step=1, status="applied", applied="Selects studentno.", feedback="Try SELECT studentno FROM results."),
            TableRow(step=2, status="applied", applied="Uses `results`.", feedback="Right table."),
            TableRow(step=3, status="partly", applied="No WHERE clause.", feedback="Which rows?"),
            TableRow(step=4, status="applied", applied="Groups by `studentno`.", feedback="Good."),
            TableRow(step=5, status="not_applicable", applied="None.", feedback="Not needed for this question."),
        ],
    )


def _turn(question: str = "Count passing grades per student", sql: str = "SELECT studentno, COUNT(*) FROM results GROUP BY studentno", note: str = "") -> TurnInput:
    return TurnInput(
        dataset="StudentResults",
        question=question,
        initial_sql=sql,
        current_sql=sql,
        note=note,
        turn_number=0,
    )


def test_off_topic_returns_notice_after_one_call():
    content = load_content(Path("content"))
    budget = DailyBudget(cap=100)
    fake = FakeLLMClient([RouteDecision(intent="off_topic", skills=[], rationale="weather question")])
    graph = build_tutor_graph(fake, content, budget, DeterministicGuard(content.guard_rules))

    res = run_turn(graph, _turn(question="What is the weather today?"))
    assert res.type == "notice"
    assert res.notice is not None
    assert res.notice.code == "OFF_TOPIC"
    assert res.debug.llm_calls == 1
    assert len(fake.calls) == 1


def test_tutor_happy_path_returns_table_after_two_calls():
    content = load_content(Path("content"))
    budget = DailyBudget(cap=100)
    fake = FakeLLMClient(
        [
            RouteDecision(intent="tutor", skills=["ceekwell-grouping-planner"], rationale="grouping"),
            _valid_table(),
        ]
    )
    graph = build_tutor_graph(fake, content, budget, DeterministicGuard(content.guard_rules))

    res = run_turn(graph, _turn())
    assert res.type == "table"
    assert res.table is not None
    assert res.debug.llm_calls == 2
    assert res.debug.retries == 0
    assert res.debug.skills_used == ["ceekwell-scope-guard", "ceekwell-grouping-planner"]


def test_guard_failure_triggers_exactly_one_retry_and_passes():
    content = load_content(Path("content"))
    budget = DailyBudget(cap=100)
    fake = FakeLLMClient(
        [
            RouteDecision(intent="tutor", skills=[], rationale="ok"),
            _bad_table(),
            _valid_table(),
        ]
    )
    graph = build_tutor_graph(fake, content, budget, DeterministicGuard(content.guard_rules))

    res = run_turn(graph, _turn())
    assert res.type == "table"
    assert res.debug.retries == 1
    assert res.debug.llm_calls == 3
    assert len(res.debug.guard_violations) == 2
    assert "G4:FULL_QUERY" in res.debug.guard_violations[0]
    assert res.debug.guard_violations[1] == []
    # Retry prompt must include <guard_report>
    retry_human_msg = fake.calls[2][1][-1][1]
    assert "<guard_report>" in retry_human_msg


def test_guard_failure_twice_returns_guard_failed_notice():
    content = load_content(Path("content"))
    budget = DailyBudget(cap=100)
    fake = FakeLLMClient(
        [
            RouteDecision(intent="tutor", skills=[], rationale="ok"),
            _bad_table(),
            _bad_table(),
        ]
    )
    graph = build_tutor_graph(fake, content, budget, DeterministicGuard(content.guard_rules))

    res = run_turn(graph, _turn())
    assert res.type == "notice"
    assert res.notice is not None
    assert res.notice.code == "GUARD_FAILED"
    assert res.debug.retries == 1
    assert res.debug.llm_calls == 3


def test_budget_exhausted_returns_notice_without_calling_model():
    content = load_content(Path("content"))
    budget = DailyBudget(cap=0)
    fake = FakeLLMClient([RouteDecision(intent="tutor", skills=[], rationale="ok")])
    graph = build_tutor_graph(fake, content, budget, DeterministicGuard(content.guard_rules))

    res = run_turn(graph, _turn())
    assert res.type == "notice"
    assert res.notice is not None
    assert res.notice.code == "BUDGET_EXHAUSTED"
    assert res.debug.llm_calls == 0
    assert len(fake.calls) == 0


def test_llm_error_returns_llm_error_notice():
    content = load_content(Path("content"))
    budget = DailyBudget(cap=10)
    fake = FakeLLMClient([LLMCallError("timeout")])
    graph = build_tutor_graph(fake, content, budget, DeterministicGuard(content.guard_rules))

    res = run_turn(graph, _turn())
    assert res.type == "notice"
    assert res.notice is not None
    assert res.notice.code == "LLM_ERROR"


def test_operational_logs_never_contain_student_text(caplog):
    content = load_content(Path("content"))
    budget = DailyBudget(cap=100)
    fake = FakeLLMClient(
        [
            RouteDecision(intent="tutor", skills=[], rationale="ok"),
            _valid_table(),
        ]
    )
    graph = build_tutor_graph(fake, content, budget, DeterministicGuard(content.guard_rules))

    sentinel_q = "SECRET_QUESTION_XYZ_123"
    sentinel_sql = "SELECT SECRET_COL_999 FROM results"
    sentinel_note = "SECRET_NOTE_ABC_777"

    with caplog.at_level(logging.INFO, logger="ceekwell"):
        run_turn(graph, _turn(question=sentinel_q, sql=sentinel_sql, note=sentinel_note))

    combined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert sentinel_q not in combined_logs
    assert sentinel_sql not in combined_logs
    assert sentinel_note not in combined_logs


def test_revision_turn_uses_revision_delta_and_merges_onto_previous_table():
    from ceekwell.models import RevisionDelta

    content = load_content(Path("content"))
    budget = DailyBudget(cap=100)
    prev_table = _valid_table()
    delta = RevisionDelta(
        focus_step=4,
        updated_rows=[
            TableRow(step=3, status="applied", applied="Added `WHERE result >= 5.5`.", feedback="Row filter is now in place."),
            TableRow(step=4, status="partly", applied="Groups by `studentno`.", feedback="Does the grouping cover all non-aggregated columns?"),
        ],
    )
    fake = FakeLLMClient(
        [
            RouteDecision(intent="tutor", skills=[], rationale="revision"),
            delta,
        ]
    )
    graph = build_tutor_graph(fake, content, budget, DeterministicGuard(content.guard_rules))

    rev_turn = TurnInput(
        dataset="StudentResults",
        question="Count passing grades per student",
        initial_sql="SELECT studentno, COUNT(*) FROM results GROUP BY studentno",
        previous_sql="SELECT studentno, COUNT(*) FROM results GROUP BY studentno",
        current_sql="SELECT studentno, COUNT(*) FROM results WHERE result >= 5.5 GROUP BY studentno",
        note="Added WHERE clause",
        turn_number=1,
        previous_table=prev_table,
        focus_history=[3],
    )

    res = run_turn(graph, rev_turn)
    assert res.type == "table"
    assert res.table is not None
    assert res.impacted_steps == [3, 4]
    assert fake.calls[1][0] == "RevisionDelta"
    # Merged table keeps unchanged rows 1, 2, 5 from prev_table and updates 3, 4
    assert res.table.rows[0] == prev_table.rows[0]
    assert res.table.rows[1] == prev_table.rows[1]
    assert res.table.rows[2].status == "applied"
    assert res.table.rows[3].status == "partly"
    assert res.table.rows[4] == prev_table.rows[4]
    assert res.table.focus_step == 4

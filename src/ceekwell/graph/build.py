"""LangGraph assembly for the Ceekwell tutoring pipeline."""

from __future__ import annotations

import logging
import time
from typing import Any

from langgraph.graph import END, START, StateGraph

from ceekwell import strings
from ceekwell.budget import DailyBudget
from ceekwell.content_loader import AppContent
from ceekwell.graph.generate import make_generate_node
from ceekwell.graph.guard import GuardCheck
from ceekwell.graph.route import make_route_node
from ceekwell.graph.state import TutorGraphState
from ceekwell.llm import LLMClient
from ceekwell.models import DebugInfo, Notice, NoticeCode, TurnInput, TutorResponse

logger = logging.getLogger(__name__)

_INTENT_TO_NOTICE: dict[str, NoticeCode] = {
    "off_topic": "OFF_TOPIC",
    "question_unclear": "QUESTION_UNCLEAR",
    "not_sql_attempt": "NOT_SQL_ATTEMPT",
    "demands_answer_no_progress": "DEMANDS_ANSWER",
}


def build_tutor_graph(
    llm_client: LLMClient,
    content: AppContent,
    budget: DailyBudget,
    guard: GuardCheck,
):
    """Build and compile the route -> generate -> guard (1 retry) LangGraph pipeline."""
    route_node = make_route_node(llm_client, content, budget)
    generate_node = make_generate_node(llm_client, content, budget)

    def guard_node(state: TutorGraphState) -> dict[str, Any]:
        table = state.get("table")
        assert table is not None
        violations = guard.check(
            table,
            state["turn_input"],
            impacted_steps=state.get("impacted_steps"),
        )
        history = list(state.get("guard_violations", []))
        history.append(violations)
        return {"guard_violations": history}

    def _build_debug(state: TutorGraphState) -> DebugInfo:
        started = state.get("started_at_ms", int(time.monotonic() * 1000))
        elapsed = max(0, int(time.monotonic() * 1000) - started)
        return DebugInfo(
            route=state.get("route"),
            skills_used=list(state.get("skills_used", [])),
            guard_violations=list(state.get("guard_violations", [])),
            retries=state.get("retries", 0),
            llm_calls=state.get("llm_calls", 0),
            latency_ms=elapsed,
            model=llm_client.model_name,
        )

    def finalize_table_node(state: TutorGraphState) -> dict[str, Any]:
        debug = _build_debug(state)
        impacted = list(state.get("impacted_steps", [1, 2, 3, 4, 5]))
        response = TutorResponse(
            type="table",
            table=state["table"],
            impacted_steps=impacted,
            debug=debug,
        )
        logger.info(
            "turn_complete type=table intent=%s skills=%s guard_attempts=%s retries=%d llm_calls=%d latency_ms=%d",
            debug.route.intent if debug.route else "none",
            debug.skills_used,
            debug.guard_violations,
            debug.retries,
            debug.llm_calls,
            debug.latency_ms,
        )
        return {"response": response}

    def finalize_notice_node(state: TutorGraphState) -> dict[str, Any]:
        debug = _build_debug(state)
        code: NoticeCode
        if state.get("error_notice") is not None:
            code = state["error_notice"]  # type: ignore[assignment]
        elif state.get("route") is not None and state["route"].intent != "tutor":
            code = _INTENT_TO_NOTICE[state["route"].intent]
        else:
            code = "GUARD_FAILED"

        notice = Notice(code=code, message=strings.NOTICES[code])
        response = TutorResponse(type="notice", notice=notice, debug=debug)
        logger.info(
            "turn_complete type=notice code=%s intent=%s skills=%s guard_attempts=%s retries=%d llm_calls=%d latency_ms=%d error_class=%s",
            code,
            debug.route.intent if debug.route else "none",
            debug.skills_used,
            debug.guard_violations,
            debug.retries,
            debug.llm_calls,
            debug.latency_ms,
            state.get("error_class") or "none",
        )
        return {"response": response}

    def after_route(state: TutorGraphState) -> str:
        if state.get("error_notice") is not None:
            return "finalize_notice"
        route = state.get("route")
        if route is None or route.intent != "tutor":
            return "finalize_notice"
        return "generate"

    def after_generate(state: TutorGraphState) -> str:
        if state.get("error_notice") is not None:
            return "finalize_notice"
        return "guard"

    def after_guard(state: TutorGraphState) -> str:
        violations_history = state.get("guard_violations", [])
        latest = violations_history[-1] if violations_history else []
        if not latest:
            return "finalize_table"
        if state.get("retries", 0) == 0:
            return "generate"
        return "finalize_notice"

    builder = StateGraph(TutorGraphState)
    builder.add_node("route", route_node)
    builder.add_node("generate", generate_node)
    builder.add_node("guard", guard_node)
    builder.add_node("finalize_table", finalize_table_node)
    builder.add_node("finalize_notice", finalize_notice_node)

    builder.add_edge(START, "route")
    builder.add_conditional_edges(
        "route",
        after_route,
        {"generate": "generate", "finalize_notice": "finalize_notice"},
    )
    builder.add_conditional_edges(
        "generate",
        after_generate,
        {"guard": "guard", "finalize_notice": "finalize_notice"},
    )
    builder.add_conditional_edges(
        "guard",
        after_guard,
        {
            "finalize_table": "finalize_table",
            "generate": "generate",
            "finalize_notice": "finalize_notice",
        },
    )
    builder.add_edge("finalize_table", END)
    builder.add_edge("finalize_notice", END)

    return builder.compile()


def run_turn(graph: Any, turn_input: TurnInput) -> TutorResponse:
    """Invoke the compiled tutoring graph for a single TurnInput."""
    initial_state: TutorGraphState = {
        "turn_input": turn_input,
        "guard_violations": [],
        "retries": 0,
        "llm_calls": 0,
        "started_at_ms": int(time.monotonic() * 1000),
    }
    final_state = graph.invoke(initial_state)
    response = final_state.get("response")
    assert isinstance(response, TutorResponse)
    return response

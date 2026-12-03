"""LangGraph state definition for the Ceekwell tutoring pipeline."""

from __future__ import annotations

from typing import Literal, Optional, TypedDict

from ceekwell.models import (
    NoticeCode,
    RouteDecision,
    SkillName,
    StrategyTable,
    TurnInput,
    TutorResponse,
)


class TutorGraphState(TypedDict, total=False):
    turn_input: TurnInput
    route: Optional[RouteDecision]
    skills_used: list[SkillName]
    table: Optional[StrategyTable]
    impacted_steps: list[Literal[1, 2, 3, 4, 5]]
    guard_violations: list[list[str]]
    retries: int
    llm_calls: int
    error_notice: Optional[NoticeCode]
    error_class: Optional[str]
    started_at_ms: int
    response: Optional[TutorResponse]

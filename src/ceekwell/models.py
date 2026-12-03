"""Pydantic v2 data contracts between the LangGraph pipeline and Streamlit UI."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

DatasetKey = Literal["StudentResults", "CustomerSales", "ProjectOrganisation"]
SkillName = Literal[
    "ceekwell-scope-guard",
    "ceekwell-result-mismatch-diagnosis",
    "ceekwell-filter-placement-coach",
    "ceekwell-parallel-example-builder",
    "ceekwell-grouping-planner",
    "ceekwell-subquestion-splitter",
    "ceekwell-sales-region-analysis",
]
Status = Literal["applied", "partly", "not_applied", "not_applicable"]
Intent = Literal[
    "tutor",
    "off_topic",
    "question_unclear",
    "not_sql_attempt",
    "demands_answer_no_progress",
]
NoticeCode = Literal[
    "OFF_TOPIC",
    "QUESTION_UNCLEAR",
    "NOT_SQL_ATTEMPT",
    "DEMANDS_ANSWER",
    "GUARD_FAILED",
    "LLM_ERROR",
    "BUDGET_EXHAUSTED",
    "TURN_LIMIT",
]


class TableRow(BaseModel):
    step: Literal[1, 2, 3, 4, 5]
    status: Status
    applied: str = Field(min_length=1, max_length=300)
    feedback: str = Field(min_length=1, max_length=800)


class StrategyTable(BaseModel):
    rows: list[TableRow]
    focus_step: Optional[Literal[1, 2, 3, 4, 5]] = None

    @model_validator(mode="after")
    def five_rows_in_order(self) -> "StrategyTable":
        if [r.step for r in self.rows] != [1, 2, 3, 4, 5]:
            raise ValueError("StrategyTable must contain exactly 5 rows in order [1, 2, 3, 4, 5].")
        return self


class TurnInput(BaseModel):
    dataset: DatasetKey
    question: str = Field(min_length=1, max_length=300)
    initial_sql: str = Field(min_length=1, max_length=1000)
    current_sql: str = Field(min_length=1, max_length=1000)
    previous_sql: Optional[str] = None
    note: str = Field(default="", max_length=300)
    turn_number: int = Field(ge=0, le=6)
    previous_table: Optional[StrategyTable] = None
    focus_history: list[int] = Field(default_factory=list)


class RouteDecision(BaseModel):
    intent: Intent
    skills: list[SkillName] = Field(default_factory=list)
    student_sql_out_of_scope: list[str] = Field(default_factory=list)
    rationale: str = Field(default="", max_length=300)


class Notice(BaseModel):
    code: NoticeCode
    message: str


class DebugInfo(BaseModel):
    route: Optional[RouteDecision] = None
    skills_used: list[SkillName] = Field(default_factory=list)
    guard_violations: list[list[str]] = Field(default_factory=list)
    retries: int = 0
    llm_calls: int = 0
    latency_ms: int = 0
    model: str = ""


class TutorResponse(BaseModel):
    type: Literal["table", "notice"]
    table: Optional[StrategyTable] = None
    notice: Optional[Notice] = None
    debug: DebugInfo = Field(default_factory=DebugInfo)

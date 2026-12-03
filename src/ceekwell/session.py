"""Per-browser-session tutoring state, client-side validation, and phase transitions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from ceekwell import strings
from ceekwell.config import Settings
from ceekwell.models import DatasetKey, DebugInfo, Notice, StrategyTable, TurnInput, TutorResponse
from ceekwell.sanitize import normalize_sql_for_diff

Phase = Literal["SETUP", "TUTORING", "CAPPED"]


@dataclass
class TutorSession:
    phase: Phase = "SETUP"
    dataset: DatasetKey | None = None
    question: str = ""
    initial_sql: str = ""
    last_submitted_sql: str = ""
    previous_sql: str | None = None
    revisions_used: int = 0
    table: StrategyTable | None = None
    previous_table: StrategyTable | None = None
    impacted_steps: list[int] = field(default_factory=list)
    notice: Notice | None = None
    last_debug: DebugInfo | None = None
    focus_history: list[int] = field(default_factory=list)
    busy: bool = False


def reset_session() -> TutorSession:
    return TutorSession()


def validate_submission(
    session: TutorSession,
    dataset: DatasetKey | None,
    question: str,
    current_sql: str,
    note: str,
    settings: Settings,
) -> str | None:
    """Validate student submission before any LLM call. Returns an error string or None."""
    if dataset is None:
        return strings.ERR_NO_DATASET
    if not question.strip():
        return strings.ERR_EMPTY_QUESTION
    if not current_sql.strip():
        return strings.ERR_EMPTY_SQL
    if len(question) > settings.max_question_chars:
        return strings.ERR_QUESTION_TOO_LONG.format(limit=settings.max_question_chars)
    if len(current_sql) > settings.max_sql_chars:
        return strings.ERR_SQL_TOO_LONG.format(limit=settings.max_sql_chars)
    if len(note) > settings.max_note_chars:
        return strings.ERR_NOTE_TOO_LONG.format(limit=settings.max_note_chars)

    if session.phase == "TUTORING":
        same_sql = normalize_sql_for_diff(current_sql) == normalize_sql_for_diff(
            session.last_submitted_sql
        )
        if same_sql and not note.strip():
            return strings.ERR_UNCHANGED_SQL_NO_NOTE

    return None


def build_turn_input(
    session: TutorSession,
    dataset: DatasetKey,
    question: str,
    current_sql: str,
    note: str,
) -> TurnInput:
    """Construct the TurnInput contract for the next pipeline invocation."""
    if session.phase == "SETUP":
        return TurnInput(
            dataset=dataset,
            question=question.strip(),
            initial_sql=current_sql,
            current_sql=current_sql,
            previous_sql=None,
            note=note.strip(),
            turn_number=0,
            previous_table=None,
            focus_history=[],
        )

    return TurnInput(
        dataset=session.dataset or dataset,
        question=session.question or question.strip(),
        initial_sql=session.initial_sql,
        current_sql=current_sql,
        previous_sql=session.last_submitted_sql,
        note=note.strip(),
        turn_number=session.revisions_used + 1,
        previous_table=session.table,
        focus_history=list(session.focus_history),
    )


def apply_response(
    session: TutorSession,
    response: TutorResponse,
    *,
    dataset: DatasetKey,
    question: str,
    current_sql: str,
    max_revisions: int,
) -> None:
    """Apply a TutorResponse to TutorSession according to Spec Section 8.2 & 8.4."""
    session.last_debug = response.debug

    if response.type == "notice":
        session.notice = response.notice
        return

    # Successful table response
    assert response.table is not None
    session.notice = None
    focus_val = response.table.focus_step if response.table.focus_step is not None else 0

    if session.phase == "SETUP":
        session.dataset = dataset
        session.question = question.strip()
        session.initial_sql = current_sql
        session.last_submitted_sql = current_sql
        session.previous_sql = None
        session.previous_table = None
        session.table = response.table
        session.impacted_steps = list(response.impacted_steps) if response.impacted_steps else [1, 2, 3, 4, 5]
        session.focus_history = [focus_val]
        session.revisions_used = 0
        session.phase = "TUTORING"
        return

    # TUTORING -> TUTORING (or CAPPED)
    session.previous_table = session.table
    session.table = response.table
    session.impacted_steps = list(response.impacted_steps) if response.impacted_steps else [1, 2, 3, 4, 5]
    session.previous_sql = session.last_submitted_sql
    session.last_submitted_sql = current_sql
    session.focus_history.append(focus_val)
    session.revisions_used += 1

    if session.revisions_used >= max_revisions:
        session.phase = "CAPPED"
        session.notice = Notice(code="TURN_LIMIT", message=strings.NOTICES["TURN_LIMIT"])

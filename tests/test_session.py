from ceekwell.config import Settings
from ceekwell.models import DebugInfo, Notice, StrategyTable, TableRow, TutorResponse
from ceekwell.session import (
    TutorSession,
    apply_response,
    build_turn_input,
    reset_session,
    validate_submission,
)


def _table(focus: int | None = 3) -> StrategyTable:
    return StrategyTable(
        focus_step=focus,
        rows=[
            TableRow(step=1, status="applied", applied="ok", feedback="good"),
            TableRow(step=2, status="applied", applied="ok", feedback="good"),
            TableRow(step=3, status="partly" if focus == 3 else "applied", applied="ok", feedback="good"),
            TableRow(step=4, status="applied", applied="ok", feedback="good"),
            TableRow(step=5, status="not_applicable", applied="none", feedback="Not applicable here."),
        ],
    )


def _table_resp(focus: int | None = 3) -> TutorResponse:
    return TutorResponse(type="table", table=_table(focus), debug=DebugInfo())


def _notice_resp(code: str = "OFF_TOPIC") -> TutorResponse:
    return TutorResponse(
        type="notice",
        notice=Notice(code=code, message="notice text"),  # type: ignore[arg-type]
        debug=DebugInfo(),
    )


def test_setup_table_transitions_to_tutoring_without_counting_revision():
    session = TutorSession()
    apply_response(
        session,
        _table_resp(focus=3),
        dataset="StudentResults",
        question="Count rows",
        current_sql="SELECT COUNT(*) FROM results",
        max_revisions=6,
    )
    assert session.phase == "TUTORING"
    assert session.revisions_used == 0
    assert session.initial_sql == "SELECT COUNT(*) FROM results"
    assert session.last_submitted_sql == "SELECT COUNT(*) FROM results"
    assert session.previous_sql is None
    assert session.table is not None
    assert session.previous_table is None
    assert session.focus_history == [3]


def test_setup_notice_stays_in_setup():
    session = TutorSession()
    apply_response(
        session,
        _notice_resp("NOT_SQL_ATTEMPT"),
        dataset="StudentResults",
        question="Count rows",
        current_sql="hello",
        max_revisions=6,
    )
    assert session.phase == "SETUP"
    assert session.revisions_used == 0
    assert session.table is None
    assert session.notice is not None
    assert session.notice.code == "NOT_SQL_ATTEMPT"


def test_tutoring_table_overwrites_table_and_increments_revisions():
    session = TutorSession()
    first = _table_resp(focus=3)
    apply_response(
        session,
        first,
        dataset="StudentResults",
        question="Count rows",
        current_sql="SELECT COUNT(*) FROM results",
        max_revisions=6,
    )
    second = _table_resp(focus=None)
    apply_response(
        session,
        second,
        dataset="StudentResults",
        question="Count rows",
        current_sql="SELECT COUNT(*) FROM results WHERE result >= 5.5",
        max_revisions=6,
    )
    assert session.phase == "TUTORING"
    assert session.revisions_used == 1
    assert session.previous_table == first.table
    assert session.table == second.table
    assert session.previous_sql == "SELECT COUNT(*) FROM results"
    assert session.last_submitted_sql == "SELECT COUNT(*) FROM results WHERE result >= 5.5"
    assert session.focus_history == [3, 0]


def test_tutoring_notice_keeps_previous_table_and_does_not_count():
    session = TutorSession()
    first = _table_resp(focus=3)
    apply_response(
        session,
        first,
        dataset="StudentResults",
        question="Count rows",
        current_sql="SELECT COUNT(*) FROM results",
        max_revisions=6,
    )
    apply_response(
        session,
        _notice_resp("GUARD_FAILED"),
        dataset="StudentResults",
        question="Count rows",
        current_sql="SELECT COUNT(*) FROM results WHERE quarter = 1",
        max_revisions=6,
    )
    assert session.phase == "TUTORING"
    assert session.revisions_used == 0
    assert session.table == first.table
    assert session.notice is not None
    assert session.notice.code == "GUARD_FAILED"


def test_sixth_revision_moves_to_capped_with_turn_limit_notice():
    session = TutorSession()
    apply_response(
        session,
        _table_resp(focus=3),
        dataset="StudentResults",
        question="Count rows",
        current_sql="SELECT 1 FROM results",
        max_revisions=6,
    )
    for i in range(1, 7):
        apply_response(
            session,
            _table_resp(focus=3),
            dataset="StudentResults",
            question="Count rows",
            current_sql=f"SELECT {i + 1} FROM results",
            max_revisions=6,
        )
    assert session.revisions_used == 6
    assert session.phase == "CAPPED"
    assert session.notice is not None
    assert session.notice.code == "TURN_LIMIT"


def test_validation_blocks_empty_overlimit_and_identical_sql_without_note():
    settings = Settings(PORTKEY_API_KEY="pk")
    session = TutorSession()

    assert validate_submission(session, None, "q", "SELECT 1", "", settings) is not None
    assert validate_submission(session, "StudentResults", "   ", "SELECT 1", "", settings) is not None
    assert validate_submission(session, "StudentResults", "q", "   ", "", settings) is not None
    assert validate_submission(session, "StudentResults", "q" * 301, "SELECT 1", "", settings) is not None
    assert validate_submission(session, "StudentResults", "q", "s" * 1001, "", settings) is not None
    assert validate_submission(session, "StudentResults", "q", "SELECT 1", "n" * 301, settings) is not None
    assert validate_submission(session, "StudentResults", "q", "SELECT 1", "", settings) is None

    # Transition to TUTORING
    apply_response(
        session,
        _table_resp(focus=3),
        dataset="StudentResults",
        question="q",
        current_sql="SELECT studentno FROM results",
        max_revisions=6,
    )
    # Identical SQL (differing only in case/whitespace) with empty/whitespace note -> blocked
    assert (
        validate_submission(
            session, "StudentResults", "q", "select   studentno\n from results", "   ", settings
        )
        is not None
    )
    # Identical SQL WITH a note -> allowed
    assert (
        validate_submission(
            session, "StudentResults", "q", "select studentno from results", "I got 10 rows instead of 5", settings
        )
        is None
    )


def test_build_turn_input_and_reset():
    session = TutorSession()
    turn0 = build_turn_input(session, "StudentResults", "Count rows", "SELECT 1 FROM results", "")
    assert turn0.turn_number == 0
    assert turn0.previous_sql is None

    apply_response(
        session,
        _table_resp(focus=3),
        dataset="StudentResults",
        question="Count rows",
        current_sql="SELECT 1 FROM results",
        max_revisions=6,
    )
    turn1 = build_turn_input(
        session, "StudentResults", "Count rows", "SELECT COUNT(*) FROM results", "fixed"
    )
    assert turn1.turn_number == 1
    assert turn1.previous_sql == "SELECT 1 FROM results"
    assert turn1.previous_table == session.table

    fresh = reset_session()
    assert fresh.phase == "SETUP"
    assert fresh.revisions_used == 0


def test_configurable_limits_supported_by_build_turn_input():
    settings = Settings(PORTKEY_API_KEY="pk", MAX_QUESTION_CHARS=400, MAX_REVISIONS=8)
    session = TutorSession()
    long_q = "q" * 350
    assert validate_submission(session, "StudentResults", long_q, "SELECT 1", "", settings) is None
    turn = build_turn_input(session, "StudentResults", long_q, "SELECT 1", "")
    assert len(turn.question) == 350


def test_session_tracks_impacted_steps_on_turn0_and_revision():
    session = TutorSession()
    turn0_resp = TutorResponse(
        type="table",
        table=_table(focus=3),
        impacted_steps=[1, 2, 3, 4, 5],
        debug=DebugInfo(),
    )
    apply_response(
        session,
        turn0_resp,
        dataset="StudentResults",
        question="Count rows",
        current_sql="SELECT COUNT(*) FROM results",
        max_revisions=6,
    )
    assert session.impacted_steps == [1, 2, 3, 4, 5]

    rev_resp = TutorResponse(
        type="table",
        table=_table(focus=None),
        impacted_steps=[3],
        debug=DebugInfo(),
    )
    apply_response(
        session,
        rev_resp,
        dataset="StudentResults",
        question="Count rows",
        current_sql="SELECT COUNT(*) FROM results WHERE result >= 5.5",
        max_revisions=6,
    )
    assert session.impacted_steps == [3]

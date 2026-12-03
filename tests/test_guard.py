from pathlib import Path

from ceekwell.content_loader import load_content
from ceekwell.graph.guard import DeterministicGuard, format_guard_report
from ceekwell.models import StrategyTable, TableRow, TurnInput


def _make_turn(current_sql: str = "SELECT studentno, COUNT(*) FROM results GROUP BY studentno") -> TurnInput:
    return TurnInput(
        dataset="StudentResults",
        question="Count results per student",
        initial_sql=current_sql,
        current_sql=current_sql,
        turn_number=0,
    )


def _make_valid_table(
    *,
    focus_step: int | None = 3,
    row_overrides: dict[int, dict] | None = None,
) -> StrategyTable:
    overrides = row_overrides or {}
    defaults = {
        1: ("applied", "Output shows student number and count.", "Matches the requested columns."),
        2: ("applied", "Uses the `results` table.", "Good table choice."),
        3: ("partly", "No row filter included.", "Which rows should be filtered before grouping?"),
        4: ("applied", "Groups by `studentno`.", "Grouping matches the selected key."),
        5: ("not_applicable", "No group filter needed.", "No group-level condition is required here."),
    }
    rows = []
    for step in (1, 2, 3, 4, 5):
        status, applied, feedback = defaults[step]
        ov = overrides.get(step, {})
        rows.append(
            TableRow(
                step=step,
                status=ov.get("status", status),
                applied=ov.get("applied", applied),
                feedback=ov.get("feedback", feedback),
            )
        )
    return StrategyTable(rows=rows, focus_step=focus_step)


def _guard() -> DeterministicGuard:
    content = load_content(Path("content"))
    return DeterministicGuard(content.guard_rules)


def test_valid_table_passes_all_rules():
    guard = _guard()
    assert guard.check(_make_valid_table(), _make_turn()) == []


def test_g1_non_focus_feedback_length_limit():
    guard = _guard()
    table = _make_valid_table(
        focus_step=3,
        row_overrides={1: {"feedback": "x" * 401}},
    )
    assert "G1:SCHEMA" in guard.check(table, _make_turn())

    # Focus row may use up to 800 characters
    table_focus_ok = _make_valid_table(
        focus_step=3,
        row_overrides={3: {"feedback": "x" * 750 + "?"}},
    )
    assert "G1:SCHEMA" not in guard.check(table_focus_ok, _make_turn())


def test_g2_not_applicable_requires_reason():
    guard = _guard()
    bad = _make_valid_table(row_overrides={5: {"status": "not_applicable", "feedback": "N/A"}})
    assert "G2:NA_REASON" in guard.check(bad, _make_turn())


def test_g3_fenced_code_block_rejected():
    guard = _guard()
    bad = _make_valid_table(row_overrides={3: {"feedback": "Try ```sql\nWHERE x = 1\n```"}})
    assert "G3:FENCE" in guard.check(bad, _make_turn())


def test_g4_select_and_from_rejected_even_in_prose():
    guard = _guard()
    bad = _make_valid_table(
        row_overrides={3: {"feedback": "You could select the studentno from results first."}}
    )
    assert "G4:FULL_QUERY" in guard.check(bad, _make_turn())

    ok = _make_valid_table(row_overrides={3: {"feedback": "Check which column you pick in `SELECT`."}})
    assert "G4:FULL_QUERY" not in guard.check(ok, _make_turn())


def test_g5_inline_fragment_length_and_unbalanced_backtick():
    guard = _guard()
    long_frag = "`" + ("a" * 81) + "`"
    bad = _make_valid_table(row_overrides={3: {"feedback": f"Try {long_frag}?"}})
    assert "G5:FRAGMENT_LEN" in guard.check(bad, _make_turn())

    # Unbalanced backtick should not crash
    unbalanced = _make_valid_table(row_overrides={3: {"feedback": "Check `GROUP BY without closing?"}})
    assert isinstance(guard.check(unbalanced, _make_turn()), list)


def test_g6_copied_sql_12_tokens_rejected():
    guard = _guard()
    sql = "SELECT studentno, course, quarter, result FROM results WHERE education = 'ICT' AND result >= 5.5"
    turn = _make_turn(current_sql=sql)
    # 12+ consecutive tokens copied from student's SQL
    bad = _make_valid_table(
        row_overrides={
            2: {
                "applied": "Uses studentno, course, quarter, result and WHERE education = 'ICT' AND result >= 5.5"
            }
        }
    )
    # Use a 12-token contiguous span without SELECT+FROM to isolate G6
    bad2 = _make_valid_table(
        row_overrides={
            2: {
                "applied": "course, quarter, result FROM results WHERE education = 'ICT' AND result >= 5.5"
            }
        }
    )
    assert "G6:COPIED_SQL" in guard.check(bad2, turn)
    assert "G6:COPIED_SQL" not in guard.check(_make_valid_table(), turn)


def test_g7_out_of_scope_prose_passes_code_span_fails():
    guard = _guard()
    prose_ok = _make_valid_table(
        row_overrides={
            3: {"feedback": "Window functions like ROW_NUMBER are outside Semester 2. Can you group instead?"}
        }
    )
    assert "G7:OUT_OF_SCOPE" not in guard.check(prose_ok, _make_turn())

    code_bad = _make_valid_table(
        row_overrides={3: {"feedback": "Avoid `ROW_NUMBER() OVER (PARTITION BY studentno)` here."}}
    )
    assert "G7:OUT_OF_SCOPE" in guard.check(code_bad, _make_turn())


def test_g8_at_most_two_question_marks():
    guard = _guard()
    bad = _make_valid_table(
        row_overrides={
            1: {"feedback": "First question?"},
            2: {"feedback": "Second question?"},
            3: {"feedback": "Third question?"},
        }
    )
    assert "G8:QUESTIONS" in guard.check(bad, _make_turn())


def test_g9_links_images_html_rejected():
    guard = _guard()
    for snippet in (
        "See [docs](https://example.com)",
        "Look ![img](https://example.com/a.png)",
        "Use <b>WHERE</b> here",
    ):
        bad = _make_valid_table(row_overrides={3: {"feedback": snippet}})
        assert "G9:LINKS" in guard.check(bad, _make_turn())


def test_g10_skill_banner_rejected():
    guard = _guard()
    bad = _make_valid_table(
        row_overrides={1: {"feedback": "Skill ceekwell-scope-guard Invoked. Good work."}}
    )
    assert "G10:BANNER" in guard.check(bad, _make_turn())


def test_g11_focus_step_must_not_point_to_applied():
    guard = _guard()
    bad = _make_valid_table(focus_step=1)  # row 1 is "applied"
    assert "G11:FOCUS" in guard.check(bad, _make_turn())

    all_done = _make_valid_table(
        focus_step=None,
        row_overrides={3: {"status": "applied", "feedback": "Good row filter."}},
    )
    assert guard.check(all_done, _make_turn()) == []


def test_format_guard_report_mentions_codes():
    report = format_guard_report(["G4:FULL_QUERY", "G8:QUESTIONS"])
    assert "G4:FULL_QUERY" in report
    assert "G8:QUESTIONS" in report


def test_g5_and_g7_unclosed_and_multiline_backticks_cannot_bypass():
    guard = _guard()
    # Unclosed backtick with out-of-scope SQL
    unclosed_oos = _make_valid_table(
        row_overrides={3: {"feedback": "Avoid `ROW_NUMBER() OVER (PARTITION BY id)"}}
    )
    assert "G7:OUT_OF_SCOPE" in guard.check(unclosed_oos, _make_turn())

    # Unclosed backtick with >80 chars
    unclosed_long = _make_valid_table(
        row_overrides={3: {"feedback": "Try `" + ("a" * 85)}}
    )
    assert "G5:FRAGMENT_LEN" in guard.check(unclosed_long, _make_turn())

    # Multi-line single-backtick span with out-of-scope SQL
    multiline_oos = _make_valid_table(
        row_overrides={3: {"feedback": "Avoid `ROW_NUMBER()\nOVER ()` here."}}
    )
    assert "G7:OUT_OF_SCOPE" in guard.check(multiline_oos, _make_turn())


def test_g9_autolinks_empty_links_and_compact_sql_comparisons():
    guard = _guard()
    for snippet in (
        "Visit <https://example.com>",
        "Email <mailto:test@example.com>",
        "See [empty]()",
    ):
        bad = _make_valid_table(row_overrides={3: {"feedback": snippet}})
        assert "G9:LINKS" in guard.check(bad, _make_turn())

    # Compact SQL comparison inside backticks must NOT be falsely flagged as raw HTML
    compact_sql = _make_valid_table(
        row_overrides={3: {"feedback": "Check `a<b AND c>d` in your filter."}}
    )
    assert "G9:LINKS" not in guard.check(compact_sql, _make_turn())

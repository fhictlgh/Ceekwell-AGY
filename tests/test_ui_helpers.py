from pathlib import Path

from ceekwell.models import StrategyTable, TableRow
from ceekwell.ui.feedback import is_debug_enabled, render_table_markdown

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def _sample_table(focus_step: int | None = 3) -> StrategyTable:
    return StrategyTable(
        focus_step=focus_step,
        rows=[
            TableRow(step=1, status="applied", applied="Selects `studentno`.", feedback="Clear target."),
            TableRow(step=2, status="applied", applied="Uses `results`.", feedback="Correct table."),
            TableRow(
                step=3,
                status="partly",
                applied="Missing `WHERE` | pipe",
                feedback="Which rows need filtering [here](https://evil.example)? <b>Check</b>",
            ),
            TableRow(step=4, status="not_applied", applied="Not grouped yet.", feedback="Group per student."),
            TableRow(step=5, status="not_applicable", applied="None.", feedback="No group filter needed."),
        ],
    )


def test_render_table_markdown_has_five_rows_status_labels_and_focus_marker():
    md = render_table_markdown(_sample_table(focus_step=3))
    lines = [ln for ln in md.splitlines() if ln.strip()]
    # Header + separator + 5 data rows
    assert len(lines) == 7
    assert "1. Define the result" in md
    assert "5. Filter groups" in md
    assert "✅ Applied" in md
    assert "🟡 Partly" in md
    assert "❌ Not applied" in md
    assert "⚪ Not applicable" in md
    assert "👉 Focus here" in md
    # Sanitization checks
    assert "https://evil.example" not in md
    assert "<b>" not in md
    assert r"\|" in md


def test_is_debug_enabled_respects_query_param_and_token():
    assert is_debug_enabled({}, None) is False
    assert is_debug_enabled({"debug": "0"}, None) is False
    assert is_debug_enabled({"debug": "1"}, None) is True

    assert is_debug_enabled({"debug": "1"}, "secret123") is False
    assert is_debug_enabled({"debug": "1", "token": "wrong"}, "secret123") is False
    assert is_debug_enabled({"debug": "1", "token": "secret123"}, "secret123") is True


def test_streamlit_app_setup_to_tutoring_and_helper_buttons(monkeypatch):
    from streamlit.testing.v1 import AppTest

    from ceekwell.llm import SelfTestResult
    from ceekwell.models import DebugInfo, TutorResponse

    def _fake_self_test(self):
        return SelfTestResult(ok=True, structured_method="json_schema")

    def _fake_run_turn(_graph, _turn_input):
        return TutorResponse(type="table", table=_sample_table(focus_step=3), debug=DebugInfo(model="fake"))

    monkeypatch.setattr("ceekwell.llm.PortkeyLLMFactory.run_startup_self_test", _fake_self_test)
    monkeypatch.setattr("ceekwell.graph.build.run_turn", _fake_run_turn)

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception

    # Choose dataset, fill question and initial SQL, click Get feedback
    at.sidebar.selectbox[0].select("StudentResults").run()
    at.text_area[0].set_value("Count passing grades per student").run()
    at.text_area[1].set_value("select studentno from results").run()
    at.button(key="btn_submit_turn").click().run()
    assert not at.exception

    # Now in TUTORING: helper buttons must work without StreamlitAPIException
    at.button(key="btn_uppercase_keywords").click().run()
    assert not at.exception
    assert at.session_state["ceekwell_next_sql_input"] == "SELECT studentno FROM results"

    at.button(key="btn_reset_initial").click().run()
    assert not at.exception
    assert at.session_state["ceekwell_next_sql_input"] == "select studentno from results"


def test_streamlit_app_failed_self_test_shows_llm_error_notice(monkeypatch):
    from streamlit.testing.v1 import AppTest

    from ceekwell import strings
    from ceekwell.llm import SelfTestResult

    def _failing_self_test(self):
        return SelfTestResult(ok=False, error="gateway down")

    monkeypatch.setattr("ceekwell.llm.PortkeyLLMFactory.run_startup_self_test", _failing_self_test)

    # Clear cached runtime so the failing self-test is picked up
    import streamlit as st
    st.cache_resource.clear()

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception

    at.sidebar.selectbox[0].select("StudentResults").run()
    at.text_area[0].set_value("Count rows").run()
    at.text_area[1].set_value("SELECT COUNT(*) FROM results").run()
    at.button(key="btn_submit_turn").click().run()
    assert not at.exception
    assert any(strings.NOTICES["LLM_ERROR"] in w.value for w in at.warning)


def test_streamlit_app_submit_without_dataset_does_not_crash(monkeypatch):
    from streamlit.testing.v1 import AppTest

    from ceekwell import strings
    from ceekwell.llm import SelfTestResult

    monkeypatch.setattr(
        "ceekwell.llm.PortkeyLLMFactory.run_startup_self_test",
        lambda self: SelfTestResult(ok=True, structured_method="json_schema"),
    )
    import streamlit as st
    st.cache_resource.clear()

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception

    # Clicking Get feedback before selecting a dataset must show validation error, not ValueError
    at.button(key="btn_submit_turn").click().run()
    assert not at.exception
    assert any(strings.ERR_NO_DATASET in e.value for e in at.error)


def test_render_status_strip_and_filtered_delta_table():
    from ceekwell.ui.feedback import render_status_strip

    prev = _sample_table(focus_step=3)
    curr = StrategyTable(
        focus_step=4,
        rows=[
            prev.rows[0],
            prev.rows[1],
            TableRow(step=3, status="applied", applied="Added WHERE.", feedback="Good row filter."),
            TableRow(step=4, status="partly", applied="Groups by studentno.", feedback="Check grouping columns?"),
            prev.rows[4],
        ],
    )

    strip = render_status_strip(curr, prev)
    assert "3." in strip
    assert "🟡 → ✅" in strip
    assert "👉" in strip

    delta_md = render_table_markdown(curr, steps=[3, 4])
    lines = [ln for ln in delta_md.splitlines() if ln.strip()]
    # Header + separator + 2 impacted rows only
    assert len(lines) == 4
    assert "3. Filter early" in delta_md
    assert "4. Plan the grouping" in delta_md
    assert "1. Define the result" not in delta_md

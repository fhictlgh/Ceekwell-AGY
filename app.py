"""Ceekwell Web Tutor — Streamlit entry point."""

from __future__ import annotations

import logging

import streamlit as st

from ceekwell import strings
from ceekwell.budget import DailyBudget
from ceekwell.config import Settings
from ceekwell.content_loader import AppContent, ContentLoadError, load_content
from ceekwell.graph.build import build_tutor_graph, run_turn
from ceekwell.graph.guard import DeterministicGuard
from ceekwell.llm import PortkeyLLMFactory, SelfTestResult
from ceekwell.models import DebugInfo, Notice, TutorResponse
from ceekwell.session import (
    TutorSession,
    apply_response,
    build_turn_input,
    reset_session,
    validate_submission,
)
from ceekwell.ui.feedback import is_debug_enabled, render_feedback
from ceekwell.ui.inputs import KEY_CLEAR_NOTE_FLAG, KEY_NEXT_SQL, render_inputs
from ceekwell.ui.sidebar import render_sidebar

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("ceekwell.app")

KEY_SESSION = "ceekwell_tutor_session"

_BUTTON_KEYS = (
    "btn_submit_turn",
    "btn_uppercase_keywords",
    "btn_reset_initial",
    "btn_revert_last",
    "btn_new_question",
    "btn_confirm_reset_yes",
    "btn_confirm_reset_cancel",
)


def _render_widget_styles(*, submit_next_version: bool) -> None:
    """Apply SQL editor typography and subtle styling to keyed buttons."""
    button_selectors = ",\n".join(
        f".st-key-{key} button:not(:disabled)" for key in _BUTTON_KEYS
    )
    submit_style = (
        """
.st-key-btn_submit_turn button:not(:disabled) {
    background-color: #15803d !important;
    color: #ffffff !important;
    border-color: #15803d !important;
}
.st-key-btn_submit_turn button:not(:disabled):hover {
    background-color: #166534 !important;
    border-color: #166534 !important;
}
"""
        if submit_next_version
        else ""
    )
    styles = f"""
<style>
.st-key-ceekwell_initial_sql_input textarea,
.st-key-ceekwell_next_sql_input textarea {{
    font-family: Consolas, "Courier New", monospace !important;
    font-size: calc(0.875em - 2pt) !important;
}}
{button_selectors} {{
    background-color: #f1f5f9 !important;
    color: #1f2937 !important;
    border: 1px solid #cbd5e1 !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.12) !important;
}}
{button_selectors}:hover {{
    background-color: #e2e8f0 !important;
}}
{submit_style}
</style>
"""
    if hasattr(st, "html"):
        st.html(styles)
    else:
        st.markdown(styles, unsafe_allow_html=True)


@st.cache_resource
def get_settings() -> Settings:
    return Settings()


@st.cache_resource
def get_content(content_dir: str) -> AppContent:
    return load_content(content_dir)  # type: ignore[arg-type]


@st.cache_resource
def get_budget(daily_call_cap: int) -> DailyBudget:
    return DailyBudget(cap=daily_call_cap)


@st.cache_resource
def get_runtime(content_dir: str, daily_call_cap: int):
    settings = get_settings()
    content = get_content(content_dir)
    budget = get_budget(daily_call_cap)
    llm_factory = PortkeyLLMFactory(settings)
    self_test = llm_factory.run_startup_self_test()
    guard = DeterministicGuard(content.guard_rules)
    graph = build_tutor_graph(llm_factory, content, budget, guard)
    return content, budget, llm_factory, self_test, graph


def _get_session() -> TutorSession:
    if KEY_SESSION not in st.session_state:
        st.session_state[KEY_SESSION] = reset_session()
    return st.session_state[KEY_SESSION]


def _reset_current_session() -> None:
    st.session_state[KEY_SESSION] = reset_session()


def main() -> None:
    st.set_page_config(page_title=strings.APP_TITLE, layout="wide")

    settings = get_settings()
    try:
        content, _budget, _llm_factory, self_test, graph = get_runtime(
            str(settings.content_dir), settings.daily_call_cap
        )
    except ContentLoadError as exc:
        logger.error("Startup failed due to content error: %s", exc)
        st.error(f"Configuration error: {exc}")
        st.stop()
        return

    session = _get_session()
    _render_widget_styles(submit_next_version=session.phase != "SETUP")
    selected_dataset = render_sidebar(session, content, _reset_current_session)

    debug_enabled = is_debug_enabled(st.query_params, settings.debug_token)
    validation_error: str | None = None

    left_col, right_col = st.columns([5, 7], gap="large")

    with left_col:
        question, current_sql, note, submitted = render_inputs(
            session,
            settings,
            validation_error=None,
        )

        if submitted and not session.busy:
            validation_error = validate_submission(
                session=session,
                dataset=selected_dataset,
                question=question,
                current_sql=current_sql,
                note=note,
                settings=settings,
            )
            if validation_error:
                st.error(validation_error)
            else:
                session.busy = True
                try:
                    if not self_test.ok:
                        response = TutorResponse(
                            type="notice",
                            notice=Notice(
                                code="LLM_ERROR",
                                message=strings.NOTICES["LLM_ERROR"],
                            ),
                            debug=DebugInfo(model=settings.llm_model),
                        )
                    else:
                        turn_input = build_turn_input(
                            session=session,
                            dataset=selected_dataset,  # type: ignore[arg-type]
                            question=question,
                            current_sql=current_sql,
                            note=note,
                        )
                        with st.spinner(strings.SPINNER_TEXT):
                            response = run_turn(graph, turn_input)
                except Exception as exc:
                    logger.error(
                        "Unhandled error during submit: error_class=%s",
                        type(exc).__name__,
                    )
                    response = TutorResponse(
                        type="notice",
                        notice=Notice(
                            code="LLM_ERROR",
                            message=strings.NOTICES["LLM_ERROR"],
                        ),
                        debug=DebugInfo(model=settings.llm_model),
                    )
                finally:
                    session.busy = False

                was_setup = session.phase == "SETUP"
                apply_response(
                    session,
                    response,
                    dataset=selected_dataset,  # type: ignore[arg-type]
                    question=question,
                    current_sql=current_sql,
                    max_revisions=settings.max_revisions,
                )
                if response.type == "table":
                    if was_setup:
                        st.session_state[KEY_NEXT_SQL] = session.initial_sql
                    st.session_state[KEY_CLEAR_NOTE_FLAG] = True
                st.rerun()

    with right_col:
        render_feedback(session, session.last_debug, debug_enabled=debug_enabled)


if __name__ == "__main__":
    main()

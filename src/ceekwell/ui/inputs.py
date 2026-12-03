"""SQL editor wrapper, helper callbacks, and left-column input rendering."""

from __future__ import annotations

from typing import MutableMapping

import sqlparse
import streamlit as st

from ceekwell import strings
from ceekwell.config import Settings
from ceekwell.session import TutorSession

KEY_QUESTION = "ceekwell_question_input"
KEY_INITIAL_SQL = "ceekwell_initial_sql_input"
KEY_NEXT_SQL = "ceekwell_next_sql_input"
KEY_NOTE = "ceekwell_note_input"
KEY_CLEAR_NOTE_FLAG = "_ceekwell_clear_note"


def uppercase_sql_keywords(sql: str) -> str:
    """Uppercase SQL keywords only; preserves whitespace, identifiers, strings, and comments."""
    if not sql:
        return sql
    return sqlparse.format(sql, keyword_case="upper")


def apply_uppercase_keywords(state: MutableMapping[str, object], key: str) -> None:
    current = str(state.get(key, ""))
    state[key] = uppercase_sql_keywords(current)


def apply_reset_to_initial(
    state: MutableMapping[str, object], key: str, initial_sql: str
) -> None:
    state[key] = initial_sql


def apply_revert_to_last(
    state: MutableMapping[str, object], key: str, last_submitted_sql: str
) -> None:
    state[key] = last_submitted_sql


def sql_editor(
    key: str,
    label: str,
    value: str = "",
    *,
    disabled: bool = False,
    max_chars: int = 1000,
) -> str:
    """Single SQL input wrapper so the editor can be swapped later without touching callers."""
    if key not in st.session_state:
        st.session_state[key] = value
    return st.text_area(
        label=label,
        key=key,
        max_chars=max_chars,
        height=220,
        disabled=disabled,
    )


def render_inputs(
    session: TutorSession,
    settings: Settings,
    *,
    validation_error: str | None = None,
) -> tuple[str, str, str, bool]:
    """Render the left-column input boxes and submit button.

    Returns (question, current_sql, note, submitted).
    """
    is_setup = session.phase == "SETUP"
    is_capped = session.phase == "CAPPED"

    if KEY_QUESTION not in st.session_state:
        st.session_state[KEY_QUESTION] = session.question
    question = st.text_area(
        label=strings.QUESTION_LABEL,
        key=KEY_QUESTION,
        max_chars=settings.max_question_chars,
        placeholder=strings.QUESTION_PLACEHOLDER,
        height=100,
        disabled=not is_setup,
    )

    initial_label = (
        strings.INITIAL_SQL_LABEL if is_setup else strings.INITIAL_SQL_LOCKED_LABEL
    )
    initial_sql = sql_editor(
        key=KEY_INITIAL_SQL,
        label=initial_label,
        value=session.initial_sql,
        disabled=not is_setup,
        max_chars=settings.max_sql_chars,
    )

    if is_setup:
        current_sql = initial_sql
    else:
        current_sql = sql_editor(
            key=KEY_NEXT_SQL,
            label=strings.NEXT_SQL_LABEL,
            value=session.last_submitted_sql or session.initial_sql,
            disabled=is_capped or session.busy,
            max_chars=settings.max_sql_chars,
        )

        col_up, col_reset, col_revert = st.columns(3)
        with col_up:
            st.button(
                strings.BTN_UPPERCASE_KEYWORDS,
                key="btn_uppercase_keywords",
                disabled=is_capped or session.busy,
                on_click=apply_uppercase_keywords,
                args=(st.session_state, KEY_NEXT_SQL),
                use_container_width=True,
            )
        with col_reset:
            st.button(
                strings.BTN_RESET_INITIAL,
                key="btn_reset_initial",
                disabled=is_capped or session.busy,
                on_click=apply_reset_to_initial,
                args=(st.session_state, KEY_NEXT_SQL, session.initial_sql),
                use_container_width=True,
            )
        with col_revert:
            st.button(
                strings.BTN_REVERT_LAST,
                key="btn_revert_last",
                disabled=is_capped or session.busy,
                on_click=apply_revert_to_last,
                args=(st.session_state, KEY_NEXT_SQL, session.last_submitted_sql),
                use_container_width=True,
            )

    if st.session_state.pop(KEY_CLEAR_NOTE_FLAG, False):
        st.session_state[KEY_NOTE] = ""
    elif KEY_NOTE not in st.session_state:
        st.session_state[KEY_NOTE] = ""
    note = st.text_area(
        label=strings.NOTE_LABEL,
        key=KEY_NOTE,
        max_chars=settings.max_note_chars,
        placeholder=strings.NOTE_PLACEHOLDER,
        height=90,
        disabled=is_capped or session.busy,
    )

    if not is_setup:
        st.caption(
            strings.REVISION_COUNTER_FMT.format(
                used=session.revisions_used, max_revisions=settings.max_revisions
            )
        )

    if validation_error:
        st.error(validation_error)

    btn_label = strings.BTN_GET_FEEDBACK if is_setup else strings.BTN_SUBMIT_NEXT
    submitted = st.button(
        btn_label,
        type="secondary",
        key="btn_submit_turn",
        disabled=is_capped or session.busy,
        use_container_width=True,
    )

    return question, current_sql, note, submitted

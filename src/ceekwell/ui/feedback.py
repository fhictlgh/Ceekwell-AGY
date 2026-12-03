"""Right-column feedback rendering: notices, 5-row strategy table, and debug expander."""

from __future__ import annotations

from collections.abc import Mapping

import streamlit as st

from ceekwell import strings
from ceekwell.models import DebugInfo, Notice, StrategyTable
from ceekwell.sanitize import table_cell
from ceekwell.session import TutorSession


def is_debug_enabled(
    query_params: Mapping[str, str],
    debug_token: str | None,
) -> bool:
    """Enable debug mode only when ?debug=1 (and &token=<DEBUG_TOKEN> if configured)."""
    if str(query_params.get("debug", "")) != "1":
        return False
    if debug_token:
        return str(query_params.get("token", "")) == debug_token
    return True


def render_table_markdown(table: StrategyTable) -> str:
    """Format StrategyTable as a sanitized Markdown table (no raw HTML)."""
    lines = [
        f"| {strings.TABLE_HEADER_STEP} | {strings.TABLE_HEADER_APPLIED} | {strings.TABLE_HEADER_FEEDBACK} |",
        "|---|---|---|",
    ]
    for row in table.rows:
        step_name = strings.STEP_NAMES[row.step]
        status_label = strings.STATUS_LABELS[row.status]
        step_cell = f"**{row.step}. {step_name}** — {status_label}"
        if table.focus_step == row.step:
            step_cell += f" · **{strings.FOCUS_LABEL}**"

        applied_cell = table_cell(row.applied)
        feedback_cell = table_cell(row.feedback)
        lines.append(f"| {step_cell} | {applied_cell} | {feedback_cell} |")

    return "\n".join(lines)


def _render_notice(notice: Notice) -> None:
    if notice.code in strings.WARNING_NOTICE_CODES:
        st.warning(notice.message)
    else:
        st.info(notice.message)


def render_feedback(
    session: TutorSession,
    debug_info: DebugInfo | None,
    *,
    debug_enabled: bool = False,
) -> None:
    """Render notices, strategy table, empty state, and optional debug panel."""
    if session.notice is not None:
        _render_notice(session.notice)

    if session.table is not None:
        if session.notice is not None and session.phase == "TUTORING":
            st.caption(strings.FEEDBACK_PREVIOUS_VERSION_CAPTION)
        st.markdown(render_table_markdown(session.table))
    elif session.notice is None:
        st.info(strings.FEEDBACK_EMPTY_STATE)

    if debug_enabled and debug_info is not None:
        with st.expander(strings.DEBUG_EXPANDER_LABEL, expanded=False):
            st.markdown(
                f"**Model:** `{debug_info.model}` · "
                f"**LLM calls:** `{debug_info.llm_calls}` · "
                f"**Retries:** `{debug_info.retries}` · "
                f"**Latency:** `{debug_info.latency_ms} ms`"
            )
            if debug_info.skills_used:
                chips = " ".join(f"`{skill}`" for skill in debug_info.skills_used)
                st.markdown(f"**Skills invoked:** {chips}")
            else:
                st.markdown("**Skills invoked:** none")

            if debug_info.route is not None:
                st.markdown("**Route decision:**")
                st.json(debug_info.route.model_dump())

            st.markdown("**Guard violations per attempt:**")
            st.json(debug_info.guard_violations)

            if session.previous_table is not None:
                st.markdown("**Previous table (server-side context):**")
                st.json(session.previous_table.model_dump())

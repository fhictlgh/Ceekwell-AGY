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


def render_status_strip(
    table: StrategyTable,
    previous_table: StrategyTable | None = None,
) -> str:
    """Render a compact 1-line 5-step progress strip with status transitions and focus marker."""
    prev_by_step = {r.step: r.status for r in previous_table.rows} if previous_table else {}
    parts: list[str] = []
    for row in table.rows:
        short_name = strings.STEP_SHORT_NAMES[row.step]
        curr_icon = strings.STATUS_ICONS[row.status]
        prev_status = prev_by_step.get(row.step)
        if prev_status is not None and prev_status != row.status:
            prev_icon = strings.STATUS_ICONS[prev_status]
            status_str = f"{prev_icon} → {curr_icon}"
        else:
            status_str = curr_icon

        focus_suffix = f" {strings.FOCUS_SHORT_LABEL}" if table.focus_step == row.step else ""
        label = f"{row.step}. {short_name} {status_str}{focus_suffix}"
        if table.focus_step == row.step:
            label = f"**{label}**"
        parts.append(label)
    return " · ".join(parts)


def render_table_markdown(
    table: StrategyTable,
    *,
    steps: list[int] | None = None,
) -> str:
    """Format StrategyTable (or a filtered subset of steps) as a sanitized Markdown table."""
    allowed = set(steps) if steps is not None else {1, 2, 3, 4, 5}
    lines = [
        f"| {strings.TABLE_HEADER_STEP} | {strings.TABLE_HEADER_APPLIED} | {strings.TABLE_HEADER_FEEDBACK} |",
        "|---|---|---|",
    ]
    for row in table.rows:
        if row.step not in allowed:
            continue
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

        if session.revisions_used >= 1 and session.impacted_steps:
            st.markdown(render_status_strip(session.table, session.previous_table))
            st.markdown(render_table_markdown(session.table, steps=session.impacted_steps))
            if len(session.impacted_steps) < 5:
                with st.expander(strings.SHOW_ALL_STEPS_EXPANDER, expanded=False):
                    st.markdown(render_table_markdown(session.table))
        else:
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

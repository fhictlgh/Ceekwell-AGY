"""Sidebar component: dataset selector, catalog picker, schema, strategy summary, and reset."""

from __future__ import annotations

from typing import Callable

import streamlit as st

from ceekwell import strings
from ceekwell.content_loader import AppContent
from ceekwell.models import DatasetKey
from ceekwell.session import TutorSession
from ceekwell.ui.inputs import KEY_INITIAL_SQL, KEY_NEXT_SQL, KEY_NOTE, KEY_QUESTION

KEY_DATASET = "ceekwell_dataset_select"
KEY_CATALOG = "ceekwell_catalog_select"
KEY_CONFIRM_RESET = "ceekwell_confirm_reset"


def _on_dataset_change() -> None:
    # Reset catalog picker when dataset changes during setup.
    st.session_state[KEY_CATALOG] = strings.SIDEBAR_CATALOG_CUSTOM_OPTION


def _on_catalog_change(label_to_text: dict[str, str]) -> None:
    chosen = st.session_state.get(KEY_CATALOG)
    if chosen in label_to_text:
        st.session_state[KEY_QUESTION] = label_to_text[chosen]


def _request_reset() -> None:
    st.session_state[KEY_CONFIRM_RESET] = True


def _cancel_reset() -> None:
    st.session_state[KEY_CONFIRM_RESET] = False


def _confirm_reset(on_reset: Callable[[], None]) -> None:
    on_reset()
    for key in (
        KEY_QUESTION,
        KEY_INITIAL_SQL,
        KEY_NEXT_SQL,
        KEY_NOTE,
        KEY_CATALOG,
        KEY_DATASET,
    ):
        st.session_state.pop(key, None)
    st.session_state[KEY_CONFIRM_RESET] = False


def render_sidebar(
    session: TutorSession,
    content: AppContent,
    on_reset: Callable[[], None],
) -> DatasetKey | None:
    """Render sidebar controls and return the currently selected DatasetKey (or None)."""
    is_setup = session.phase == "SETUP"
    dataset_names = list(content.datasets.keys())

    with st.sidebar:
        st.title(strings.APP_TITLE)

        if not is_setup and session.dataset is not None:
            st.session_state[KEY_DATASET] = session.dataset

        current_ds = st.session_state.get(KEY_DATASET)
        dataset_index = dataset_names.index(current_ds) if current_ds in dataset_names else None

        selected_dataset = st.selectbox(
            label=strings.SIDEBAR_DATASET_LABEL,
            options=dataset_names,
            index=dataset_index,
            placeholder=strings.SIDEBAR_DATASET_PLACEHOLDER,
            key=KEY_DATASET,
            disabled=not is_setup,
            on_change=_on_dataset_change,
        )

        if selected_dataset is not None:
            catalog_items = content.catalog_for_dataset(selected_dataset)
            label_to_text = {
                f"#{q.id} [{q.category}] {q.text}": q.text for q in catalog_items
            }
            options = [strings.SIDEBAR_CATALOG_CUSTOM_OPTION, *label_to_text.keys()]
            if st.session_state.get(KEY_CATALOG) not in options:
                st.session_state[KEY_CATALOG] = strings.SIDEBAR_CATALOG_CUSTOM_OPTION

            st.selectbox(
                label=strings.SIDEBAR_CATALOG_LABEL,
                options=options,
                key=KEY_CATALOG,
                disabled=not is_setup,
                on_change=_on_catalog_change,
                args=(label_to_text,),
            )

            with st.expander(strings.SIDEBAR_SCHEMA_EXPANDER, expanded=False):
                st.code(content.datasets[selected_dataset].ddl, language="sql")

        with st.expander(strings.SIDEBAR_STRATEGY_EXPANDER, expanded=False):
            st.markdown(strings.STRATEGY_SUMMARY)

        st.divider()

        if st.session_state.get(KEY_CONFIRM_RESET, False):
            st.warning(strings.SIDEBAR_CONFIRM_RESET_TEXT)
            col_yes, col_no = st.columns(2)
            with col_yes:
                st.button(
                    strings.SIDEBAR_CONFIRM_RESET_YES,
                    key="btn_confirm_reset_yes",
                    type="primary",
                    on_click=_confirm_reset,
                    args=(on_reset,),
                    use_container_width=True,
                )
            with col_no:
                st.button(
                    strings.SIDEBAR_CONFIRM_RESET_CANCEL,
                    key="btn_confirm_reset_cancel",
                    on_click=_cancel_reset,
                    use_container_width=True,
                )
        else:
            st.button(
                strings.SIDEBAR_NEW_QUESTION_BTN,
                key="btn_new_question",
                on_click=_request_reset,
                disabled=session.busy,
                use_container_width=True,
            )

    return selected_dataset  # type: ignore[return-value]

"""All user-visible UI strings and static messages (English only; D9)."""

from __future__ import annotations

APP_TITLE = "Ceekwell SQL Tutor"

STEP_NAMES: dict[int, str] = {
    1: "Define the result",
    2: "Identify the tables",
    3: "Filter early",
    4: "Plan the grouping",
    5: "Filter groups",
}

STATUS_LABELS: dict[str, str] = {
    "applied": "✅ Applied",
    "partly": "🟡 Partly",
    "not_applied": "❌ Not applied",
    "not_applicable": "⚪ Not applicable",
}

STATUS_ICONS: dict[str, str] = {
    "applied": "✅",
    "partly": "🟡",
    "not_applied": "❌",
    "not_applicable": "⚪",
}

STEP_SHORT_NAMES: dict[int, str] = {
    1: "Define",
    2: "Tables",
    3: "Filter early",
    4: "Grouping",
    5: "Filter groups",
}

FOCUS_LABEL = "👉 Focus here"
FOCUS_SHORT_LABEL = "👉"
SHOW_ALL_STEPS_EXPANDER = "Show all 5 steps"

STRATEGY_SUMMARY = """\
1. **Define the result** — Which columns, granularity, and roughly how many rows should the output have?
2. **Identify the tables** — Which tables hold that data, and how should they be joined?
3. **Filter early** — Which row-level conditions belong in `WHERE` before grouping?
4. **Plan the grouping** — What defines one group in `GROUP BY`, and which aggregates summarize each group?
5. **Filter groups** — Which group-level conditions belong in `HAVING` after grouping?
"""

NOTICES: dict[str, str] = {
    "OFF_TOPIC": (
        "I can only help with SQL for this course. "
        "Please ask a question about the selected dataset."
    ),
    "QUESTION_UNCLEAR": (
        "I can't tell what result you need. "
        "Please rephrase the question or say which tables it concerns."
    ),
    "NOT_SQL_ATTEMPT": (
        "That doesn't look like an SQL attempt yet. Start with step 1: "
        "which columns and roughly how many rows should the result have? "
        "Then write a first version, however rough."
    ),
    "DEMANDS_ANSWER": (
        "I won't write the answer for you: an attempt plus the strategy is how you learn this. "
        "Change your SQL, even a little, and submit it again."
    ),
    "GUARD_FAILED": (
        "I couldn't produce safe feedback for this version. Please submit it again."
    ),
    "LLM_ERROR": (
        "The tutor is temporarily unavailable. Please try again in a moment."
    ),
    "BUDGET_EXHAUSTED": (
        "The tutor has reached its daily limit. Please try again tomorrow."
    ),
    "TURN_LIMIT": (
        "You've used all 6 revisions for this question. "
        "Take your best version to your lecturer or start a new question."
    ),
}

INFO_NOTICE_CODES = frozenset(
    {"TURN_LIMIT", "OFF_TOPIC", "QUESTION_UNCLEAR", "NOT_SQL_ATTEMPT", "DEMANDS_ANSWER"}
)
WARNING_NOTICE_CODES = frozenset(
    {"GUARD_FAILED", "LLM_ERROR", "BUDGET_EXHAUSTED"}
)

# Sidebar labels
SIDEBAR_DATASET_LABEL = "Dataset"
SIDEBAR_DATASET_PLACEHOLDER = "Select a dataset…"
SIDEBAR_CATALOG_LABEL = "Catalog question (optional)"
SIDEBAR_CATALOG_CUSTOM_OPTION = "— type my own —"
SIDEBAR_SCHEMA_EXPANDER = "Dataset schema"
SIDEBAR_STRATEGY_EXPANDER = "The 5-step strategy"
SIDEBAR_NEW_QUESTION_BTN = "New question"
SIDEBAR_CONFIRM_RESET_TEXT = "Start over with a new question? Your current work will be cleared."
SIDEBAR_CONFIRM_RESET_YES = "Yes, start over"
SIDEBAR_CONFIRM_RESET_CANCEL = "Cancel"

# Input labels & placeholders
QUESTION_LABEL = "Your question"
QUESTION_PLACEHOLDER = "Describe the SQL question you are trying to answer."
INITIAL_SQL_LABEL = "Your initial SQL"
INITIAL_SQL_LOCKED_LABEL = "Your initial SQL (locked)"
NEXT_SQL_LABEL = "Your next version"
NOTE_LABEL = "Note to the tutor (optional)"
NOTE_PLACEHOLDER = (
    "Your reasoning, your reply to the tutor's question, "
    "or what result you got versus expected."
)

BTN_GET_FEEDBACK = "Get feedback"
BTN_SUBMIT_NEXT = "Submit next version"
BTN_UPPERCASE_KEYWORDS = "UPPERCASE keywords"
BTN_RESET_INITIAL = "Reset to initial"
BTN_REVERT_LAST = "Revert to last submitted"

REVISION_COUNTER_FMT = "Revision {used} of {max_revisions}"
SPINNER_TEXT = "Ceekwell is reading your query…"

# Feedback panel
FEEDBACK_EMPTY_STATE = (
    "Choose a dataset, enter your question and initial SQL attempt on the left, "
    "then click **Get feedback**."
)
FEEDBACK_PREVIOUS_VERSION_CAPTION = "Feedback for your previous version"
TABLE_HEADER_STEP = "Step"
TABLE_HEADER_APPLIED = "How you applied it (derived from your solution)"
TABLE_HEADER_FEEDBACK = "Feedback"
DEBUG_EXPANDER_LABEL = "Debug"

# Client-side validation messages
ERR_NO_DATASET = "Please select a dataset first."
ERR_EMPTY_QUESTION = "Please enter your question."
ERR_EMPTY_SQL = "Please enter your SQL attempt."
ERR_QUESTION_TOO_LONG = "Your question exceeds the maximum length of {limit} characters."
ERR_SQL_TOO_LONG = "Your SQL exceeds the maximum length of {limit} characters."
ERR_NOTE_TOO_LONG = "Your note exceeds the maximum length of {limit} characters."
ERR_UNCHANGED_SQL_NO_NOTE = "Change your SQL or add a note before submitting again."

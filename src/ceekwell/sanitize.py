"""Input cleaning, prompt-tag neutralization, SQL diff normalization, and table cell sanitizing."""

from __future__ import annotations

import re

_OWN_TAGS_RE = re.compile(
    r"</?(?:dataset_schema|student_question|initial_sql|previous_sql|current_sql|"
    r"student_note|previous_table|turn_number|focus_history|"
    r"out_of_scope_in_student_sql|skills|skill|guard_report)(?:\s+[^>]*)?>",
    re.IGNORECASE,
)

# Control characters except \n (\x0a) and \t (\x09)
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_MD_AUTOLINK_RE = re.compile(r"<(?:https?://|mailto:)[^<>\s]+>", re.IGNORECASE)
_RAW_HTML_TAG_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9]*(?:\s+[^<>]*)?/?>")
_INLINE_CODE_SPLIT_RE = re.compile(r"(`[^`]+`)")


def clean_student_text(text: str) -> str:
    """Normalize line endings, strip control chars, and neutralize our prompt tags.

    Does NOT escape `<` or `>` in general so SQL comparisons like `result < 5.5` stay intact.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _CONTROL_CHARS_RE.sub("", normalized)
    return _OWN_TAGS_RE.sub("[tag removed]", normalized)


def normalize_sql_for_diff(sql: str) -> str:
    """Normalize SQL whitespace and case for detecting unchanged submissions."""
    return " ".join(sql.strip().lower().split())


def table_cell(text: str) -> str:
    """Sanitize a cell for safe rendering inside a Markdown table without unsafe_allow_html."""
    cleaned = text.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    cleaned = _MD_IMAGE_RE.sub("", cleaned)
    cleaned = _MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = _MD_AUTOLINK_RE.sub("", cleaned)
    # Strip raw HTML tags only outside inline code spans so compact SQL like `a<b AND c>d` is preserved.
    parts = _INLINE_CODE_SPLIT_RE.split(cleaned)
    for idx in range(0, len(parts), 2):
        parts[idx] = _RAW_HTML_TAG_RE.sub("", parts[idx])
    cleaned = "".join(parts)
    cleaned = cleaned.replace("|", r"\|")
    return " ".join(cleaned.split())

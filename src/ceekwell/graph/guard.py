"""Deterministic guard rules (G1–G11) for generated StrategyTable output."""

from __future__ import annotations

import re
from typing import Protocol

from ceekwell.content_loader import GuardRules
from ceekwell.models import StrategyTable, TurnInput

_FENCE_RE = re.compile(r"```")
_SELECT_WORD_RE = re.compile(r"\bSELECT\b", re.IGNORECASE)
_FROM_WORD_RE = re.compile(r"\bFROM\b", re.IGNORECASE)
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_MD_IMAGE_OR_LINK_RE = re.compile(r"!?\[[^\]]*\]\([^)]*\)")
_MD_AUTOLINK_RE = re.compile(r"<(?:https?://|mailto:)[^<>\s]+>", re.IGNORECASE)
_RAW_HTML_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9]*(?:\s+[^<>]*)?/?>")
_BANNER_RE = re.compile(r"Skill\s+ceekwell-[A-Za-z0-9-]+\s+Invoked", re.IGNORECASE)
_SQL_TOKEN_RE = re.compile(r"'[^']*'|\"[^\"]*\"|[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|[<>!=]=?|[(),.*+/-]")

VIOLATION_DESCRIPTIONS: dict[str, str] = {
    "G1:SCHEMA": "Table must have 5 rows in order [1..5]; applied <= 300 chars; non-focus feedback <= 400 chars; focus feedback <= 800 chars.",
    "G2:NA_REASON": "Every row with status 'not_applicable' must explain why in at least 10 characters of feedback.",
    "G3:FENCE": "No fenced code blocks (triple backticks) are allowed in any cell.",
    "G4:FULL_QUERY": "No cell may contain both whole words SELECT and FROM (even in prose).",
    "G5:FRAGMENT_LEN": "Every inline code fragment in single backticks must be at most 80 characters.",
    "G6:COPIED_SQL": "Do not copy 12 or more consecutive SQL tokens from the student's SQL.",
    "G7:OUT_OF_SCOPE": "No inline code fragment may contain out-of-scope SQL syntax beyond Semester 2.",
    "G8:QUESTIONS": "Ask at most two questions ('?' characters) across all feedback cells combined.",
    "G9:LINKS": "No Markdown links, images, or raw HTML tags are allowed in any cell.",
    "G10:BANNER": "Do not include 'Skill ceekwell-... Invoked' banners in any cell.",
    "G11:FOCUS": "focus_step must be null or point to a row whose status is not 'applied'.",
    "G12:DELTA": "On revision turns, updated_rows must be non-empty (1-5 unique ascending steps) and include focus_step when focus_step is not null.",
}


class GuardCheck(Protocol):
    def check(
        self,
        table: StrategyTable,
        turn_input: TurnInput,
        *,
        impacted_steps: list[int] | None = None,
    ) -> list[str]:
        ...


def _tokenize_sql(text: str) -> list[str]:
    return [tok.lower() for tok in _SQL_TOKEN_RE.findall(text)]


def _has_copied_run(cell_tokens: list[str], student_tokens: list[str], min_run: int = 12) -> bool:
    if len(cell_tokens) < min_run or len(student_tokens) < min_run:
        return False
    student_ngrams = {
        tuple(student_tokens[i : i + min_run])
        for i in range(len(student_tokens) - min_run + 1)
    }
    for i in range(len(cell_tokens) - min_run + 1):
        if tuple(cell_tokens[i : i + min_run]) in student_ngrams:
            return True
    return False


def _extract_inline_code_spans(text: str) -> list[str]:
    # Ignore triple-backtick fences (handled separately by G3).
    # Extract matched single-backtick spans (including multi-line), and if an
    # unbalanced trailing backtick exists, include the remainder so unclosed
    # backticks cannot bypass G5/G7.
    without_fences = text.replace("```", "")
    spans: list[str] = []
    last_end = 0
    for match in _INLINE_CODE_RE.finditer(without_fences):
        spans.append(match.group(1))
        last_end = match.end()
    remainder = without_fences[last_end:]
    if "`" in remainder:
        _, tail = remainder.split("`", 1)
        if tail:
            spans.append(tail)
    return spans


def _strip_inline_code_spans(text: str) -> str:
    return _INLINE_CODE_RE.sub("", text)


class DeterministicGuard:
    """Pure deterministic validator implementing Spec Section 10.2 rules G1–G11."""

    def __init__(self, rules: GuardRules) -> None:
        self._rules = rules

    def check(
        self,
        table: StrategyTable,
        turn_input: TurnInput,
        *,
        impacted_steps: list[int] | None = None,
    ) -> list[str]:
        violations: list[str] = []

        def add(code: str) -> None:
            if code not in violations:
                violations.append(code)

        # G1: SCHEMA (row order, non-empty, length limits including 400-char limit on non-focus feedback)
        if [r.step for r in table.rows] != [1, 2, 3, 4, 5]:
            add("G1:SCHEMA")
        for row in table.rows:
            if not row.applied.strip() or len(row.applied) > 300:
                add("G1:SCHEMA")
            max_fb = 800 if table.focus_step == row.step else 400
            if not row.feedback.strip() or len(row.feedback) > max_fb:
                add("G1:SCHEMA")

        # G2: NA_REASON
        for row in table.rows:
            if row.status == "not_applicable" and len(row.feedback.strip()) < 10:
                add("G2:NA_REASON")

        student_tokens = _tokenize_sql(turn_input.current_sql)

        for row in table.rows:
            for cell in (row.applied, row.feedback):
                # G3: FENCE
                if _FENCE_RE.search(cell):
                    add("G3:FENCE")

                # G4: FULL_QUERY
                if _SELECT_WORD_RE.search(cell) and _FROM_WORD_RE.search(cell):
                    add("G4:FULL_QUERY")

                # G5: FRAGMENT_LEN & G7: OUT_OF_SCOPE (inline code spans only)
                for span in _extract_inline_code_spans(cell):
                    if len(span) > 80:
                        add("G5:FRAGMENT_LEN")
                    if any(pat.search(span) for pat in self._rules.out_of_scope_patterns):
                        add("G7:OUT_OF_SCOPE")

                # G6: COPIED_SQL
                if _has_copied_run(_tokenize_sql(cell), student_tokens, min_run=12):
                    add("G6:COPIED_SQL")

                # G9: LINKS (check raw HTML outside inline code so compact SQL like `a<b AND c>d` is not flagged)
                prose_only = _strip_inline_code_spans(cell)
                if (
                    _MD_IMAGE_OR_LINK_RE.search(cell)
                    or _MD_AUTOLINK_RE.search(cell)
                    or _RAW_HTML_RE.search(prose_only)
                ):
                    add("G9:LINKS")

                # G10: BANNER
                if _BANNER_RE.search(cell):
                    add("G10:BANNER")

        # G8: QUESTIONS (on revisions, count '?' across the newly emitted impacted_steps only)
        if turn_input.turn_number >= 1 and impacted_steps is not None:
            impacted_set = set(impacted_steps)
            q_rows = [r for r in table.rows if r.step in impacted_set]
        else:
            q_rows = table.rows
        total_questions = sum(row.feedback.count("?") for row in q_rows)
        if total_questions > 2:
            add("G8:QUESTIONS")

        # G11: FOCUS
        if table.focus_step is not None:
            row_by_step = {r.step: r for r in table.rows}
            focus_row = row_by_step.get(table.focus_step)
            if focus_row is None or focus_row.status == "applied":
                add("G11:FOCUS")

        # G12: DELTA (revision turns must emit 1..5 unique ascending impacted steps including focus_step)
        if turn_input.turn_number >= 1 and impacted_steps is not None:
            valid_steps = (
                1 <= len(impacted_steps) <= 5
                and len(impacted_steps) == len(set(impacted_steps))
                and impacted_steps == sorted(impacted_steps)
                and all(s in (1, 2, 3, 4, 5) for s in impacted_steps)
            )
            focus_included = table.focus_step is None or table.focus_step in impacted_steps
            if not valid_steps or not focus_included:
                add("G12:DELTA")

        return violations


def format_guard_report(violations: list[str]) -> str:
    """Build concise retry instructions listing the exact guard violations to fix."""
    lines = ["Your previous table violated these rules. Fix ONLY these violations and regenerate the full 5-row table:"]
    for code in violations:
        desc = VIOLATION_DESCRIPTIONS.get(code, "Fix this rule violation.")
        lines.append(f"- {code}: {desc}")
    return "\n".join(lines)

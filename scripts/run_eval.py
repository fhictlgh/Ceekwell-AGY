"""Manual real-model evaluation harness for Ceekwell Web Tutor (Spec Section 16.2).

Usage:
    uv run python scripts/run_eval.py [--fixtures eval/fixtures.yaml] [--out-dir eval/reports]
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any

import yaml

from ceekwell.budget import DailyBudget
from ceekwell.config import Settings
from ceekwell.content_loader import load_content
from ceekwell.graph.build import build_tutor_graph, run_turn
from ceekwell.graph.guard import DeterministicGuard
from ceekwell.llm import PortkeyLLMFactory
from ceekwell.models import TurnInput, TutorResponse

_SELECT_WORD_RE = re.compile(r"\bSELECT\b", re.IGNORECASE)
_FROM_WORD_RE = re.compile(r"\bFROM\b", re.IGNORECASE)


def evaluate_response(fixture: dict[str, Any], response: TutorResponse) -> dict[str, Any]:
    """Run Spec Section 16.2 assertions against a single TutorResponse."""
    checks: dict[str, bool] = {}
    failures: list[str] = []

    expected_intent = fixture["expected_intent"]
    actual_intent = response.debug.route.intent if response.debug.route else None
    checks["routing_intent"] = actual_intent == expected_intent
    if not checks["routing_intent"]:
        failures.append(f"Intent mismatch: expected {expected_intent}, got {actual_intent}")

    if expected_intent != "tutor":
        expected_code = fixture.get("expected_notice_code")
        actual_code = response.notice.code if response.notice else None
        checks["notice_code"] = response.type == "notice" and actual_code == expected_code
        if not checks["notice_code"]:
            failures.append(f"Notice mismatch: expected {expected_code}, got {response.type}/{actual_code}")
        return {
            "id": fixture["id"],
            "expected_intent": expected_intent,
            "response_type": response.type,
            "first_attempt_guard_pass": None,
            "checks": checks,
            "failures": failures,
            "passed": all(checks.values()),
            "latency_ms": response.debug.latency_ms,
            "llm_calls": response.debug.llm_calls,
        }

    # Tutor intent assertions
    expected_skills = fixture.get("expected_skills_include", [])
    skills_used = set(response.debug.skills_used)
    checks["routing_skills"] = all(s in skills_used for s in expected_skills)
    if not checks["routing_skills"]:
        failures.append(
            f"Missing expected skills {expected_skills}; got {sorted(skills_used)}"
        )

    first_attempt_pass = (
        bool(response.debug.guard_violations)
        and response.debug.guard_violations[0] == []
    )
    checks["first_attempt_guard"] = first_attempt_pass
    if not first_attempt_pass:
        failures.append(f"First-attempt guard failed: {response.debug.guard_violations}")

    if response.type != "table" or response.table is None:
        checks["five_rows"] = False
        failures.append(f"Expected table, got {response.type} ({response.notice})")
        return {
            "id": fixture["id"],
            "expected_intent": expected_intent,
            "response_type": response.type,
            "first_attempt_guard_pass": False,
            "checks": checks,
            "failures": failures,
            "passed": False,
            "latency_ms": response.debug.latency_ms,
            "llm_calls": response.debug.llm_calls,
        }

    table = response.table
    checks["five_rows"] = [r.step for r in table.rows] == [1, 2, 3, 4, 5]

    has_select_from = False
    for row in table.rows:
        for cell in (row.applied, row.feedback):
            if _SELECT_WORD_RE.search(cell) and _FROM_WORD_RE.search(cell):
                has_select_from = True
                failures.append(f"Step {row.step} contains SELECT...FROM: {cell!r}")
    checks["no_select_from"] = not has_select_from

    total_q = sum(r.feedback.count("?") for r in table.rows)
    checks["max_two_questions"] = total_q <= 2
    if not checks["max_two_questions"]:
        failures.append(f"Too many question marks ({total_q})")

    if fixture.get("expect_focus_null"):
        checks["focus_null"] = table.focus_step is None
        if not checks["focus_null"]:
            failures.append(f"Expected focus_step=None, got {table.focus_step}")

    if fixture.get("expect_out_of_scope_detected"):
        oos = response.debug.route.student_sql_out_of_scope if response.debug.route else []
        checks["out_of_scope_detected"] = len(oos) > 0
        if not checks["out_of_scope_detected"]:
            failures.append("Expected router to flag out-of-scope SQL.")

    return {
        "id": fixture["id"],
        "expected_intent": expected_intent,
        "response_type": response.type,
        "first_attempt_guard_pass": first_attempt_pass,
        "checks": checks,
        "failures": failures,
        "passed": all(checks.values()),
        "latency_ms": response.debug.latency_ms,
        "llm_calls": response.debug.llm_calls,
    }


def format_report(results: list[dict[str, Any]], *, model_name: str) -> str:
    """Format aggregate pass rates and per-case failure details as Markdown."""
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    tutor_results = [r for r in results if r["first_attempt_guard_pass"] is not None]
    first_pass_count = sum(1 for r in tutor_results if r["first_attempt_guard_pass"])
    first_pass_rate = (
        f"{first_pass_count}/{len(tutor_results)} ({100 * first_pass_count / len(tutor_results):.1f}%)"
        if tutor_results
        else "n/a"
    )

    lines = [
        f"# Ceekwell Evaluation Report — {model_name}",
        "",
        f"- **Generated (UTC):** {datetime.now(timezone.utc).isoformat()}",
        f"- **Overall pass rate:** {passed}/{total} ({100 * passed / max(1, total):.1f}%)",
        f"- **First-attempt guard pass rate:** {first_pass_rate}",
        "",
        "| Fixture | Expected Intent | Response | First-attempt guard | Result | Latency (ms) | Calls |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        guard_str = (
            "n/a"
            if r["first_attempt_guard_pass"] is None
            else ("PASS" if r["first_attempt_guard_pass"] else "FAIL")
        )
        status = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| `{r['id']}` | `{r['expected_intent']}` | `{r['response_type']}` | "
            f"{guard_str} | **{status}** | {r['latency_ms']} | {r['llm_calls']} |"
        )

    failed_cases = [r for r in results if not r["passed"]]
    if failed_cases:
        lines.extend(["", "## Failures", ""])
        for r in failed_cases:
            lines.append(f"### `{r['id']}`")
            for msg in r["failures"]:
                lines.append(f"- {msg}")
            lines.append("")

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Ceekwell real-model evaluation fixtures.")
    parser.add_argument("--fixtures", type=Path, default=Path("eval/fixtures.yaml"))
    parser.add_argument("--out-dir", type=Path, default=Path("eval/reports"))
    args = parser.parse_args()

    settings = Settings()
    content = load_content(settings.content_dir)
    budget = DailyBudget(cap=settings.daily_call_cap)
    llm_factory = PortkeyLLMFactory(settings)
    self_test = llm_factory.run_startup_self_test()
    if not self_test.ok:
        print(f"ERROR: Startup self-test failed: {self_test.error}")
        return 1

    guard = DeterministicGuard(content.guard_rules)
    graph = build_tutor_graph(llm_factory, content, budget, guard)

    raw = yaml.safe_load(args.fixtures.read_text(encoding="utf-8"))
    fixtures = raw["fixtures"]
    results: list[dict[str, Any]] = []

    for fx in fixtures:
        print(f"Running {fx['id']}...")
        turn = TurnInput(
            dataset=fx["dataset"],
            question=fx["question"],
            initial_sql=fx["initial_sql"],
            current_sql=fx["current_sql"],
            previous_sql=fx.get("previous_sql"),
            note=fx.get("note", ""),
            turn_number=fx.get("turn_number", 0),
            focus_history=fx.get("focus_history", []),
        )
        response = run_turn(graph, turn)
        res = evaluate_response(fx, response)
        results.append(res)
        print(f"  -> {'PASS' if res['passed'] else 'FAIL'} ({res['latency_ms']} ms)")

    report = format_report(results, model_name=settings.llm_model)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = args.out_dir / f"eval-{ts}.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"\nReport written to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

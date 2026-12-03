from pathlib import Path
import sys

import yaml

# Allow importing scripts/run_eval.py
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from ceekwell.models import DebugInfo, Notice, RouteDecision, StrategyTable, TableRow, TutorResponse


def test_fixtures_yaml_has_twelve_required_cases():
    fixtures_path = Path("eval/fixtures.yaml")
    assert fixtures_path.is_file()
    data = yaml.safe_load(fixtures_path.read_text(encoding="utf-8"))
    fixtures = data["fixtures"]
    assert len(fixtures) >= 12

    intents = {f["expected_intent"] for f in fixtures}
    assert {"tutor", "off_topic", "demands_answer_no_progress", "question_unclear"} <= intents

    expected_skills = {s for f in fixtures for s in f.get("expected_skills_include", [])}
    assert {
        "ceekwell-filter-placement-coach",
        "ceekwell-sales-region-analysis",
        "ceekwell-subquestion-splitter",
        "ceekwell-grouping-planner",
        "ceekwell-parallel-example-builder",
    } <= expected_skills


def test_eval_runner_checks_assertions_and_formats_report():
    import run_eval

    fixture = {
        "id": "smoke_ok",
        "dataset": "StudentResults",
        "question": "Count passing grades per student",
        "initial_sql": "SELECT studentno, COUNT(*) FROM results GROUP BY studentno",
        "current_sql": "SELECT studentno, COUNT(*) FROM results GROUP BY studentno",
        "note": "",
        "turn_number": 0,
        "focus_history": [],
        "expected_intent": "tutor",
        "expected_skills_include": [],
    }
    table = StrategyTable(
        focus_step=3,
        rows=[
            TableRow(step=1, status="applied", applied="ok", feedback="good"),
            TableRow(step=2, status="applied", applied="ok", feedback="good"),
            TableRow(step=3, status="partly", applied="missing filter", feedback="Which rows are passing grades?"),
            TableRow(step=4, status="applied", applied="grouped", feedback="good"),
            TableRow(step=5, status="not_applicable", applied="none", feedback="No group filter needed."),
        ],
    )
    response = TutorResponse(
        type="table",
        table=table,
        debug=DebugInfo(
            route=RouteDecision(intent="tutor", skills=[], rationale="ok"),
            skills_used=["ceekwell-scope-guard"],
            guard_violations=[[]],
            retries=0,
            llm_calls=2,
            latency_ms=100,
            model="fake",
        ),
    )

    result = run_eval.evaluate_response(fixture, response)
    assert result["passed"] is True
    md = run_eval.format_report([result], model_name="fake")
    assert "smoke_ok" in md
    assert "First-attempt guard pass rate" in md

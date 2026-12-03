from ceekwell.graph.route import postprocess_route
from ceekwell.models import RouteDecision


def test_drops_sales_region_skill_for_non_customer_sales():
    decision = RouteDecision(
        intent="tutor",
        skills=["ceekwell-sales-region-analysis", "ceekwell-grouping-planner"],
        rationale="test",
    )
    cleaned, skills_used = postprocess_route(decision, "StudentResults")
    assert "ceekwell-sales-region-analysis" not in cleaned.skills
    assert skills_used == ["ceekwell-scope-guard", "ceekwell-grouping-planner"]


def test_keeps_sales_region_skill_for_customer_sales():
    decision = RouteDecision(
        intent="tutor",
        skills=["ceekwell-sales-region-analysis"],
        rationale="test",
    )
    cleaned, skills_used = postprocess_route(decision, "CustomerSales")
    assert cleaned.skills == ["ceekwell-sales-region-analysis"]
    assert skills_used == ["ceekwell-scope-guard", "ceekwell-sales-region-analysis"]


def test_caps_extra_skills_at_two_and_prepends_scope_guard():
    decision = RouteDecision(
        intent="tutor",
        skills=[
            "ceekwell-scope-guard",
            "ceekwell-grouping-planner",
            "ceekwell-filter-placement-coach",
            "ceekwell-subquestion-splitter",
        ],
        rationale="test",
    )
    cleaned, skills_used = postprocess_route(decision, "StudentResults")
    assert len(cleaned.skills) == 2
    assert skills_used == [
        "ceekwell-scope-guard",
        "ceekwell-grouping-planner",
        "ceekwell-filter-placement-coach",
    ]


def test_non_tutor_intent_has_no_skills_used():
    decision = RouteDecision(
        intent="off_topic",
        skills=["ceekwell-grouping-planner"],
        rationale="not sql",
    )
    cleaned, skills_used = postprocess_route(decision, "StudentResults")
    assert cleaned.skills == []
    assert skills_used == []

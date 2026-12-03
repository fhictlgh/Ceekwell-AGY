from pathlib import Path

import pytest

from ceekwell.content_loader import ContentLoadError, load_content


def test_loads_three_datasets_with_expected_tables():
    content = load_content(Path("content"))
    assert set(content.datasets.keys()) == {
        "StudentResults",
        "CustomerSales",
        "ProjectOrganisation",
    }
    assert content.datasets["StudentResults"].tag == "SR"
    assert set(content.datasets["StudentResults"].tables.keys()) == {"results"}
    assert set(content.datasets["CustomerSales"].tables.keys()) == {
        "employee",
        "salesregion",
        "customer",
        "custorder",
        "product",
        "orderline",
    }
    assert set(content.datasets["ProjectOrganisation"].tables.keys()) == {
        "Customer",
        "Department",
        "Employee",
        "Project",
        "Task",
        "Assignment",
    }
    for ds in content.datasets.values():
        assert "table dataset)" not in ds.ddl
        assert all(len(cols) > 0 for cols in ds.tables.values())


def test_catalog_parses_sequential_ids_and_malformed_item():
    content = load_content(Path("content"))
    assert len(content.catalog) >= 80
    assert [q.id for q in content.catalog] == list(range(1, len(content.catalog) + 1))
    assert all(q.tag in {"SR", "CS", "PO"} for q in content.catalog)
    assert all(0 < len(q.text) <= 300 for q in content.catalog)
    assert all("**" not in q.text for q in content.catalog)
    assert all(bool(q.category) for q in content.catalog)


def test_skills_parse_yaml_fence_and_strip_banners():
    content = load_content(Path("content"))
    expected_skills = {
        "ceekwell-scope-guard",
        "ceekwell-result-mismatch-diagnosis",
        "ceekwell-filter-placement-coach",
        "ceekwell-parallel-example-builder",
        "ceekwell-grouping-planner",
        "ceekwell-subquestion-splitter",
        "ceekwell-sales-region-analysis",
    }
    assert set(content.skills.keys()) == expected_skills
    for name, skill in content.skills.items():
        assert skill.name == name
        assert len(skill.description) > 10
        assert "Invoked" not in skill.body


def test_guard_rules_loaded():
    content = load_content(Path("content"))
    assert len(content.guard_rules.out_of_scope_patterns) >= 10


def test_missing_content_fails_fast(tmp_path: Path):
    with pytest.raises(ContentLoadError):
        load_content(tmp_path)

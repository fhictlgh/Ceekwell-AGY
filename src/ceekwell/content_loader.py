"""Load and validate static tutoring content from content/ at startup."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Literal

import yaml

DatasetTag = Literal["SR", "CS", "PO"]

DATASET_TAGS: dict[str, DatasetTag] = {
    "StudentResults": "SR",
    "CustomerSales": "CS",
    "ProjectOrganisation": "PO",
}

EXPECTED_SKILLS: tuple[str, ...] = (
    "ceekwell-scope-guard",
    "ceekwell-result-mismatch-diagnosis",
    "ceekwell-filter-placement-coach",
    "ceekwell-parallel-example-builder",
    "ceekwell-grouping-planner",
    "ceekwell-subquestion-splitter",
    "ceekwell-sales-region-analysis",
)

_DATASET_HEADING_RE = re.compile(r"^### \d+\. (.+)$", re.MULTILINE)
_TABLE_COUNT_LINE_RE = re.compile(r"^\(\d+\s+table dataset\):?\s*$", re.IGNORECASE | re.MULTILINE)
_CREATE_TABLE_RE = re.compile(
    r"create\s+table\s+([A-Za-z_][A-Za-z0-9_]*)\s*\((.*?)\)\s*;",
    re.IGNORECASE | re.DOTALL,
)
_CATALOG_ITEM_RE = re.compile(r"^\d+\.\s*\[(SR|CS|PO)\]\s*(.+)$")
_SKILL_FENCE_RE = re.compile(r"^\s*```yaml\s*\r?\n(.*?)\r?\n```\s*(?:\r?\n|$)", re.DOTALL)
_SKILL_NAME_RE = re.compile(r"^name:\s*(.+?)\s*$", re.MULTILINE)
_SKILL_DESC_RE = re.compile(r"^description:\s*(.+?)\s*$", re.MULTILINE)
_BANNER_LINE_RE = re.compile(
    r"^\s*[-*]?\s*Always start your response with .*Invoked.*$",
    re.IGNORECASE | re.MULTILINE,
)


class ContentLoadError(RuntimeError):
    """Raised when required content files are missing or malformed."""


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    tag: DatasetTag
    ddl: str
    tables: dict[str, list[str]]


@dataclass(frozen=True)
class CatalogQuestion:
    id: int
    tag: DatasetTag
    category: str
    text: str


@dataclass(frozen=True)
class SkillSpec:
    name: str
    description: str
    body: str


@dataclass(frozen=True)
class GuardRules:
    out_of_scope_patterns: tuple[re.Pattern[str], ...]
    raw_patterns: tuple[str, ...]


@dataclass(frozen=True)
class AppContent:
    instruction: str
    app_addendum: str
    datasets: dict[str, DatasetSpec]
    catalog: tuple[CatalogQuestion, ...]
    skills: dict[str, SkillSpec]
    guard_rules: GuardRules

    @property
    def system_prompt(self) -> str:
        return f"{self.instruction.strip()}\n\n{self.app_addendum.strip()}"

    def catalog_for_dataset(self, dataset_name: str) -> list[CatalogQuestion]:
        spec = self.datasets.get(dataset_name)
        if spec is None:
            return []
        return [q for q in self.catalog if q.tag == spec.tag]


def _read_required_text(path: Path) -> str:
    if not path.is_file():
        raise ContentLoadError(f"Required content file is missing: {path}")
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise ContentLoadError(f"Required content file is empty: {path}")
    return text


def _extract_tables(ddl: str) -> dict[str, list[str]]:
    tables: dict[str, list[str]] = {}
    for match in _CREATE_TABLE_RE.finditer(ddl):
        table_name = match.group(1).strip()
        body = match.group(2)
        columns: list[str] = []
        for raw_line in body.splitlines():
            line = raw_line.strip().rstrip(",")
            if not line:
                continue
            first_token = line.split()[0]
            if first_token.lower() in {"constraint", "primary", "foreign", "unique", "check"}:
                continue
            columns.append(first_token)
        tables[table_name] = columns
    return tables


def _parse_datasets(text: str, path: Path) -> dict[str, DatasetSpec]:
    matches = list(_DATASET_HEADING_RE.finditer(text))
    if not matches:
        raise ContentLoadError(f"No dataset headings found in {path}")

    datasets: dict[str, DatasetSpec] = {}
    for idx, match in enumerate(matches):
        name = match.group(1).strip()
        if name not in DATASET_TAGS:
            raise ContentLoadError(f"Unknown dataset '{name}' in {path}")
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        raw_section = text[start:end]
        cleaned_ddl = _TABLE_COUNT_LINE_RE.sub("", raw_section).strip()
        tables = _extract_tables(cleaned_ddl)
        if not tables:
            raise ContentLoadError(f"No CREATE TABLE statements found for dataset '{name}' in {path}")
        datasets[name] = DatasetSpec(
            name=name,
            tag=DATASET_TAGS[name],
            ddl=cleaned_ddl,
            tables=tables,
        )

    missing = set(DATASET_TAGS.keys()) - set(datasets.keys())
    if missing:
        raise ContentLoadError(f"Missing required datasets in {path}: {sorted(missing)}")
    return datasets


def _parse_catalog(text: str, path: Path) -> tuple[CatalogQuestion, ...]:
    questions: list[CatalogQuestion] = []
    current_category = "General"
    seq_id = 0

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("# "):
            current_category = stripped[2:].strip()
            continue
        cleaned = stripped.replace("**", "")
        match = _CATALOG_ITEM_RE.match(cleaned)
        if not match:
            continue
        tag = match.group(1)
        q_text = match.group(2).strip()
        if not q_text:
            continue
        seq_id += 1
        questions.append(
            CatalogQuestion(
                id=seq_id,
                tag=tag,  # type: ignore[arg-type]
                category=current_category,
                text=q_text,
            )
        )

    if not questions:
        raise ContentLoadError(f"No catalog questions parsed from {path}")
    return tuple(questions)


def _parse_skill(path: Path, expected_name: str) -> SkillSpec:
    text = _read_required_text(path)
    fence_match = _SKILL_FENCE_RE.match(text)
    if not fence_match:
        raise ContentLoadError(f"Skill file missing leading ```yaml block: {path}")

    yaml_block = fence_match.group(1)
    name_match = _SKILL_NAME_RE.search(yaml_block)
    desc_match = _SKILL_DESC_RE.search(yaml_block)
    if not name_match or not desc_match:
        raise ContentLoadError(f"Skill file missing name or description in YAML block: {path}")

    name = name_match.group(1).strip().strip("\"'")
    description = desc_match.group(1).strip().strip("\"'")
    if name != expected_name:
        raise ContentLoadError(
            f"Skill name mismatch in {path}: expected '{expected_name}', found '{name}'"
        )

    body = text[fence_match.end() :]
    body = _BANNER_LINE_RE.sub("", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    if not body:
        raise ContentLoadError(f"Skill body is empty after stripping banners: {path}")

    return SkillSpec(name=name, description=description, body=body)


def _parse_guard_rules(path: Path) -> GuardRules:
    text = _read_required_text(path)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ContentLoadError(f"Malformed YAML in {path}: {exc}") from exc

    if not isinstance(data, dict) or not isinstance(data.get("out_of_scope_patterns"), list):
        raise ContentLoadError(f"guard_rules.yaml must contain a list 'out_of_scope_patterns': {path}")

    raw_patterns: list[str] = []
    compiled: list[re.Pattern[str]] = []
    for item in data["out_of_scope_patterns"]:
        if not isinstance(item, str) or not item.strip():
            raise ContentLoadError(f"Invalid pattern entry in {path}: {item!r}")
        raw_patterns.append(item)
        try:
            compiled.append(re.compile(item, re.IGNORECASE))
        except re.error as exc:
            raise ContentLoadError(f"Invalid regex '{item}' in {path}: {exc}") from exc

    return GuardRules(
        out_of_scope_patterns=tuple(compiled),
        raw_patterns=tuple(raw_patterns),
    )


def load_content(content_dir: Path) -> AppContent:
    """Load and validate all Ceekwell content files from content_dir."""
    root = Path(content_dir)
    if not root.is_dir():
        raise ContentLoadError(f"Content directory does not exist: {root}")

    instruction = _read_required_text(root / "Ceekwell-Instruction.md")
    app_addendum = _read_required_text(root / "app_addendum.md")

    datasets_path = root / "DataSetSpecifications.md"
    datasets = _parse_datasets(_read_required_text(datasets_path), datasets_path)

    catalog_path = root / "NumberedSQLQuestions.md"
    catalog = _parse_catalog(_read_required_text(catalog_path), catalog_path)

    skills_dir = root / "skills"
    if not skills_dir.is_dir():
        raise ContentLoadError(f"Skills directory does not exist: {skills_dir}")

    skills: dict[str, SkillSpec] = {}
    for skill_name in EXPECTED_SKILLS:
        skill_path = skills_dir / skill_name / "SKILL.md"
        skills[skill_name] = _parse_skill(skill_path, skill_name)

    guard_rules = _parse_guard_rules(root / "guard_rules.yaml")

    return AppContent(
        instruction=instruction,
        app_addendum=app_addendum,
        datasets=datasets,
        catalog=catalog,
        skills=skills,
        guard_rules=guard_rules,
    )

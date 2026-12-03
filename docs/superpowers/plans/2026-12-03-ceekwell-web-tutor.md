# Ceekwell Web Tutor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Ceekwell Web Tutor v1 — a single Python web application (Streamlit + LangChain + LangGraph + Portkey) that guides Semester 2 T-SQL students through a fixed 5-step strategy table without ever giving away the solution.

**Architecture:** A thin Streamlit UI (`app.py`, `src/ceekwell/ui/`) delegates state transitions to `TutorSession` (`session.py`) and tutoring calls to a LangGraph pipeline (`graph/`: `route -> generate -> guard` with at most one retry). All domain content is loaded once from `content/` (`content_loader.py`), all user-visible text lives in `strings.py`, LLM access goes through an injectable `LLMFactory` (`llm.py`) wired to Portkey without `temperature`, and a thread-safe `DailyBudget` (`budget.py`) enforces the global UTC-day call cap.

**Tech Stack:** Python 3.12 (`uv`), Streamlit, LangChain, `langchain-openai`, LangGraph, `portkey-ai`, Pydantic v2, `pydantic-settings`, `sqlparse`, PyYAML, `tenacity`, `pytest`, Docker.

**Spec:** `Ceekwell-Web-Tutor-SPEC.md`

## Global Constraints

- Python 3.12, `uv`-managed, lockfile (`uv.lock`) committed.
- Never pass `temperature` or any other sampling parameter to the LLM (`gpt-6.1-sol` via Portkey).
- Response content shown to students is strictly the 5-row strategy table or a static notice string from `strings.py`; never show stack traces or model-written free text outside the table.
- Input limits: question ≤ 300 chars, SQL ≤ 1000 chars, note ≤ 300 chars (enforced in UI and re-validated server-side).
- Revision cap: 6 revisions after initial attempt (turn 0); only successful `table` responses count as turns; notices never count and never clear the displayed table in `TUTORING`.
- Global daily call cap: `DAILY_CALL_CAP` (default `2000`) per UTC day; every router/generator/retry call increments it; startup self-test does not.
- Privacy: no login, no student content written to disk, no question/SQL/note text in server logs (operational metadata only).
- English only; all user-visible strings live in `src/ceekwell/strings.py`.
- All SQL inputs are created via `ui/inputs.py::sql_editor`; plain `st.text_area` only (no syntax highlighting, line numbers, autocomplete, auto-indent, linting).
- Debug mode requires `?debug=1` (and `&token=<DEBUG_TOKEN>` if `DEBUG_TOKEN` is set).

## Review Focus

1. **Unbalanced backticks in model output**: Odd backticks in a table cell must not crash or bypass G5 (`FRAGMENT_LEN`) or G7 (`OUT_OF_SCOPE`) — pinned in Task 2 (`test_guard.py`).
2. **Streamlit widget state mutation order**: Helper buttons (`UPPERCASE keywords`, `Reset to initial`, `Revert to last submitted`) and catalog picker must mutate `st.session_state` via `on_click`/`on_change` callbacks to avoid `StreamlitAPIException` — pinned in Task 6 (`test_ui_helpers.py`).
3. **Unchanged SQL with vs. without a note in `TUTORING`**: Whitespace/case-identical SQL with empty/whitespace note is blocked client-side; identical SQL with a non-empty note is allowed — pinned in Task 5 (`test_session.py`).
4. **Startup self-test failure**: A failing Portkey self-test must not crash the UI; it caches the failure, does not consume daily budget, and returns `LLM_ERROR` on submit — pinned in Task 3 (`test_llm.py`) and Task 6 (`test_ui_helpers.py`).
5. **SQL comparisons vs. XML prompt-tag injection**: `result < 5.5` and `grade > 2` stay intact in `clean_student_text`, while `<current_sql>...</current_sql>` (any case) is neutralized to `[tag removed]` — pinned in Task 2 (`test_sanitize.py`).

---

### Task 1: Project Skeleton, Config, Strings, Content Copy, and Content Loader

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `.env.example`, `.streamlit/config.toml`
- Create: `content/` (copy unchanged from `https://github.com/fhictlgh/Ceekwell-agent`: `Ceekwell-Instruction.md`, `DataSetSpecifications.md`, `NumberedSQLQuestions.md`, `skills/<7 skills>/SKILL.md`), plus `content/app_addendum.md` and `content/guard_rules.yaml`
- Create: `src/ceekwell/__init__.py`, `src/ceekwell/config.py`, `src/ceekwell/strings.py`, `src/ceekwell/content_loader.py`
- Test: `tests/test_content_loader.py`

**Interfaces:**
- Produces:
  - `Settings(BaseSettings)` in `src/ceekwell/config.py` with fields matching Section 14 (`portkey_api_key`, `portkey_virtual_key`, `portkey_config_id`, `portkey_provider="openai"`, `openai_api_key=None`, `provider_api_key=None`, `portkey_base_url`, `llm_model="gpt-6.1-sol"`, `llm_timeout_s=60`, `max_revisions=6`, `daily_call_cap=2000`, `max_question_chars=300`, `max_sql_chars=1000`, `max_note_chars=300`, `debug_token=None`, `content_dir=Path("./content")`).
  - Constants in `src/ceekwell/strings.py`: `STEP_NAMES: dict[int, str]`, `STATUS_LABELS: dict[str, str]`, `FOCUS_LABEL`, `NOTICES: dict[str, str]`, `STRATEGY_SUMMARY: str`, UI labels/placeholders/errors.
  - `DatasetSpec`, `CatalogQuestion`, `SkillSpec`, `GuardRules`, `AppContent`, `ContentLoadError`, `load_content(content_dir: Path) -> AppContent` in `src/ceekwell/content_loader.py`.

- [ ] **Step 1: Initialize repository, `pyproject.toml`, `.gitignore`, `.env.example`, and `.streamlit/config.toml`**

Initialize git if not present, configure `pyproject.toml` for Python 3.12 (`src` layout with `hatchling` or `setuptools`), add runtime dependencies (`streamlit`, `langchain`, `langchain-openai`, `langgraph`, `portkey-ai`, `pydantic`, `pydantic-settings`, `sqlparse`, `pyyaml`, `tenacity`) and dev dependency (`pytest`), and run `uv sync` to create `uv.lock`. Add `.streamlit/config.toml` with `gatherUsageStats = false` and headless defaults.

- [ ] **Step 2: Populate `content/` from `fhictlgh/Ceekwell-agent` + create `app_addendum.md` and `guard_rules.yaml`**

Clone/copy `Ceekwell-Instruction.md`, `DataSetSpecifications.md`, `NumberedSQLQuestions.md`, and the 7 `skills/<skill-name>/SKILL.md` folders into `content/`. Write `content/app_addendum.md` with the exact rules from Spec Section 9.1 and `content/guard_rules.yaml` with `out_of_scope_patterns` from Spec Section 10.2.

- [ ] **Step 3: Write failing tests in `tests/test_content_loader.py`**

```python
from pathlib import Path
import pytest
from ceekwell.content_loader import ContentLoadError, load_content

def test_loads_three_datasets_with_expected_tables():
    content = load_content(Path("content"))
    assert set(content.datasets.keys()) == {"StudentResults", "CustomerSales", "ProjectOrganisation"}
    assert content.datasets["StudentResults"].tag == "SR"
    assert set(content.datasets["StudentResults"].tables.keys()) == {"results"}
    assert set(content.datasets["CustomerSales"].tables.keys()) == {
        "employee", "salesregion", "customer", "custorder", "product", "orderline"
    }
    assert set(content.datasets["ProjectOrganisation"].tables.keys()) == {
        "Customer", "Department", "Employee", "Project", "Task", "Assignment"
    }
    for ds in content.datasets.values():
        assert "table dataset)" not in ds.ddl

def test_catalog_parses_sequential_ids_and_malformed_item():
    content = load_content(Path("content"))
    assert len(content.catalog) >= 80
    assert [q.id for q in content.catalog] == list(range(1, len(content.catalog) + 1))
    assert all(q.tag in {"SR", "CS", "PO"} for q in content.catalog)
    assert all(0 < len(q.text) <= 300 for q in content.catalog)
    assert all("**" not in q.text for q in content.catalog)

def test_skills_parse_yaml_fence_and_strip_banners():
    content = load_content(Path("content"))
    assert len(content.skills) == 7
    for name, skill in content.skills.items():
        assert skill.name == name
        assert len(skill.description) > 10
        assert "Invoked" not in skill.body

def test_missing_content_fails_fast(tmp_path):
    with pytest.raises(ContentLoadError):
        load_content(tmp_path)
```

- [ ] **Step 4: Run test to verify it fails**

Run: `uv run pytest tests/test_content_loader.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'ceekwell.content_loader'`).

- [ ] **Step 5: Implement `src/ceekwell/config.py`, `src/ceekwell/strings.py`, and `src/ceekwell/content_loader.py`**

Implement:
- `config.py`: `Settings(BaseSettings)` with `.env` support and all Section 14 variables/defaults.
- `strings.py`: all 5 step names, status labels (`✅ Applied`, `🟡 Partly`, `❌ Not applied`, `⚪ Not applicable`, `👉 Focus here`), all 8 static notice messages from Section 10.1, sidebar/input/feedback labels and validation messages.
- `content_loader.py`: `load_content(content_dir: Path) -> AppContent` implementing exact regexes from Sections 6.1–6.5:
  - Dataset split on `^### \d+\. (.+)$` (multiline), remove `(N table dataset)` line, parse `create table` statements for table/column names.
  - Catalog: strip all `**`, track `# ` category headings, match `^\d+\.\s*\[(SR|CS|PO)\]\s*(.+)$`, assign sequential IDs `1..N`.
  - Skills: extract `name` and `description` via regex from the leading ```` ```yaml ```` block, strip banner lines matching `^\s*[-*]?\s*Always start your response with .*Invoked.*$` (case-insensitive, multiline).
  - Guard rules: load `guard_rules.yaml` and pre-compile regexes.

- [ ] **Step 6: Run tests and commit**

Run: `uv run pytest tests/test_content_loader.py -v`
Expected: PASS.
Commit: `git add -A && git commit -m "feat: add project skeleton, config, strings, content, and content loader"`

---

### Task 2: Data Models, Sanitization, and Deterministic Guard

**Files:**
- Create: `src/ceekwell/models.py`, `src/ceekwell/sanitize.py`, `src/ceekwell/graph/__init__.py`, `src/ceekwell/graph/guard.py`
- Test: `tests/test_sanitize.py`, `tests/test_guard.py`

**Interfaces:**
- Consumes: `GuardRules` from `content_loader.py`.
- Produces:
  - Pydantic v2 models in `src/ceekwell/models.py`: `DatasetKey`, `SkillName`, `Status`, `Intent`, `TurnInput`, `RouteDecision`, `TableRow`, `StrategyTable`, `Notice`, `DebugInfo`, `TutorResponse` (exact definitions from Spec Section 7).
  - `clean_student_text(text: str) -> str`, `normalize_sql_for_diff(sql: str) -> str`, `table_cell(text: str) -> str` in `src/ceekwell/sanitize.py`.
  - `GuardCheck` protocol (`check(table: StrategyTable, turn_input: TurnInput) -> list[str]`), `DeterministicGuard(rules: GuardRules)`, `format_guard_report(violations: list[str]) -> str` in `src/ceekwell/graph/guard.py`.

- [ ] **Step 1: Write failing tests in `tests/test_sanitize.py` and `tests/test_guard.py`**

`tests/test_sanitize.py`:
- `test_neutralizes_prompt_tags_case_insensitively`: `<CURRENT_SQL>x</current_sql>` and `<Guard_Report>` become `[tag removed]`.
- `test_preserves_sql_comparisons`: `SELECT * FROM results WHERE grade < 5.5 AND grade > 2` unchanged.
- `test_strips_control_chars_and_normalizes_line_endings`: `\r\n` -> `\n`, `\x00`/`\x07` stripped.
- `test_table_cell_sanitizes_markdown_and_html`: newlines -> space, `|` -> `\|`, `[click](https://x)` -> `click`, `![img](x.png)` -> `""`, `<b>hi</b>` -> `hi`, `` `COUNT(*)` `` preserved.

`tests/test_guard.py`:
- Positive and negative test for each rule G1–G11:
  - G1 `SCHEMA`: non-focus feedback > 400 chars fails; focus feedback up to 800 passes.
  - G2 `NA_REASON`: `not_applicable` with `"N/A"` (<10 chars) fails; with `"No grouping needed here."` passes.
  - G3 `FENCE`: ```` ```sql ```` in any cell fails.
  - G4 `FULL_QUERY`: `SELECT id FROM results` fails even in prose outside backticks; `SELECT` alone passes.
  - G5 `FRAGMENT_LEN`: inline code > 80 chars fails; ≤ 80 passes; unbalanced backtick does not crash.
  - G6 `COPIED_SQL`: 12+ consecutive normalized SQL tokens from `current_sql` fails; 11 tokens passes.
  - G7 `OUT_OF_SCOPE`: prose `"window functions are outside Semester 2"` passes; backticked `` `ROW_NUMBER()` `` or `` `OVER (PARTITION BY id)` `` fails.
  - G8 `QUESTIONS`: 3 `?` across all feedback cells fails; 2 passes.
  - G9 `LINKS`: `[a](http://b)`, `![a](b)`, `<b>x</b>` fail.
  - G10 `BANNER`: `"Skill ceekwell-scope-guard Invoked"` fails.
  - G11 `FOCUS`: `focus_step=1` when row 1 is `applied` fails; `focus_step=None` passes; `focus_step=3` when row 3 is `partly` passes.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_sanitize.py tests/test_guard.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `models.py`, `sanitize.py`, and `graph/guard.py`**

Implement exact models from Section 7, sanitization helpers from Sections 8.5 & 9.4, and `DeterministicGuard` implementing G1–G11 behind the `GuardCheck` interface (using `sqlparse` or regex tokenization for G6, safe inline-code span extractor handling unbalanced backticks for G5/G7).

- [ ] **Step 4: Run tests and commit**

Run: `uv run pytest tests/test_sanitize.py tests/test_guard.py -v`
Expected: PASS.
Commit: `git add src/ceekwell/models.py src/ceekwell/sanitize.py src/ceekwell/graph/ tests/test_sanitize.py tests/test_guard.py && git commit -m "feat: add data models, sanitization, and deterministic guard"`

---

### Task 3: Daily Budget Counter and Portkey LLM Factory

**Files:**
- Create: `src/ceekwell/budget.py`, `src/ceekwell/llm.py`
- Test: `tests/test_budget.py`, `tests/test_llm.py`

**Interfaces:**
- Consumes: `Settings` from `config.py`.
- Produces:
  - `DailyBudget(cap: int, clock: Callable[[], datetime] | None = None)` with `try_consume() -> bool`, `count() -> int`, `remaining() -> int`.
  - `SelfTestResult(ok: bool, error: str | None, structured_method: Literal["json_schema", "function_calling"])`.
  - `LLMClient` protocol (`invoke_structured(schema: type[T], messages: list[Any]) -> T`, `model_name: str`) and `PortkeyLLMFactory(settings: Settings)` with `build_headers()`, `build_chat_model()`, `run_startup_self_test() -> SelfTestResult`, and `invoke_structured(...)` with `tenacity` retries (up to 2 retries on transient errors, each attempt consuming `DailyBudget`).

- [ ] **Step 1: Write failing tests in `tests/test_budget.py` and `tests/test_llm.py`**

`tests/test_budget.py`:
- `test_consumes_up_to_cap_then_rejects`: cap=3 -> 3 True, 4th False.
- `test_resets_at_utc_midnight`: injectable clock moves from `2026-12-03T23:59:59Z` to `2026-12-04T00:00:00Z` -> count resets to 0.
- `test_thread_safe_increments`: 10 threads × 20 calls against cap=50 -> exactly 50 succeed.

`tests/test_llm.py`:
- `test_chat_model_never_passes_temperature`: monkeypatch `ChatOpenAI`, verify `"temperature"` not in captured kwargs.
- `test_headers_support_virtual_key_config_and_provider`: verify `createHeaders` args for each credential style.
- `test_startup_self_test_falls_back_to_function_calling`: fake model raises on `method="json_schema"`, succeeds on `method="function_calling"` -> `SelfTestResult(ok=True, structured_method="function_calling")`.
- `test_startup_self_test_failure_does_not_raise_or_consume_budget`: fake model raises -> `SelfTestResult(ok=False, ...)` and `budget.count() == 0`.
- `test_transient_error_retries_twice_and_consumes_budget_each_attempt`: fake fails twice with timeout then succeeds -> 3 budget calls consumed; fake fails 3 times -> raises `LLMCallError` and 3 calls consumed.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_budget.py tests/test_llm.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `src/ceekwell/budget.py` and `src/ceekwell/llm.py`**

Implement `DailyBudget` with `threading.Lock` and UTC date tracking. Implement `PortkeyLLMFactory` using `langchain_openai.ChatOpenAI` and `portkey_ai.createHeaders`/`PORTKEY_GATEWAY_URL`:
- Never pass `temperature` or sampling params.
- Support `PORTKEY_VIRTUAL_KEY`, `PORTKEY_CONFIG_ID`, `PORTKEY_PROVIDER` + `PROVIDER_API_KEY`/`OPENAI_API_KEY` (defaulting `provider="openai"` when an OpenAI key is present in the environment), or Portkey Model Catalog `@slug/model` (`api_key=PORTKEY_API_KEY`).
- `max_retries=0` on `ChatOpenAI`; own `tenacity` retry wrapper (2 retries, exponential backoff) on transient errors (`TimeoutError`, `APITimeoutError`, `RateLimitError`, `InternalServerError`, `APIConnectionError`, HTTP 429/5xx).

- [ ] **Step 4: Run tests and commit**

Run: `uv run pytest tests/test_budget.py tests/test_llm.py -v`
Expected: PASS.
Commit: `git add src/ceekwell/budget.py src/ceekwell/llm.py tests/test_budget.py tests/test_llm.py && git commit -m "feat: add daily budget counter and Portkey LLM factory"`

---

### Task 4: LangGraph Tutoring Pipeline (State, Router, Generator, Graph Assembly)

**Files:**
- Create: `src/ceekwell/graph/state.py`, `src/ceekwell/graph/route.py`, `src/ceekwell/graph/generate.py`, `src/ceekwell/graph/build.py`
- Test: `tests/test_route.py`, `tests/test_graph.py`

**Interfaces:**
- Consumes: `AppContent`, `TurnInput`, `RouteDecision`, `StrategyTable`, `TutorResponse`, `Notice`, `DebugInfo`, `clean_student_text`, `DeterministicGuard`, `DailyBudget`, `LLMClient`, `strings.NOTICES`.
- Produces:
  - `TutorGraphState(TypedDict)` in `state.py`.
  - `postprocess_route(decision: RouteDecision, dataset: DatasetKey) -> tuple[RouteDecision, list[SkillName]]` and `build_router_messages(...)` in `route.py`.
  - `build_generator_messages(...)` in `generate.py`.
  - `build_tutor_graph(llm_client, content, budget, guard)` returning a compiled LangGraph graph, plus `run_turn(graph, turn_input) -> TutorResponse` in `build.py`.

- [ ] **Step 1: Write failing tests in `tests/test_route.py` and `tests/test_graph.py`**

`tests/test_route.py`:
- `test_drops_sales_region_skill_for_non_customer_sales`: `dataset="StudentResults"` drops `ceekwell-sales-region-analysis`.
- `test_caps_extra_skills_at_two_and_prepends_scope_guard`: 3 extra skills -> capped to 2, `skills_used` starts with `ceekwell-scope-guard`.
- `test_non_tutor_intent_has_no_skills_used`.

`tests/test_graph.py` (using a `FakeLLMClient` returning canned Pydantic objects):
- `test_off_topic_returns_notice_after_one_call`: returns `type="notice"`, `notice.code="OFF_TOPIC"`, `debug.llm_calls == 1`.
- `test_tutor_happy_path_returns_table_after_two_calls`: returns `type="table"`, `debug.llm_calls == 2`, `debug.retries == 0`.
- `test_guard_failure_triggers_exactly_one_retry_and_passes`: first table has `SELECT x FROM y` (G4), second table is valid -> `type="table"`, `debug.retries == 1`, `debug.llm_calls == 3`, `len(debug.guard_violations) == 2`.
- `test_guard_failure_twice_returns_guard_failed_notice`: both tables fail guard -> `type="notice"`, `notice.code="GUARD_FAILED"`, `debug.retries == 1`, `debug.llm_calls == 3`.
- `test_budget_exhausted_returns_notice_without_calling_model`: budget cap=0 -> `notice.code="BUDGET_EXHAUSTED"`, `debug.llm_calls == 0`.
- `test_operational_logs_never_contain_student_text`: `caplog` asserts sentinel question/SQL/note strings do not appear in any log record.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_route.py tests/test_graph.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `state.py`, `route.py`, `generate.py`, and `build.py`**

Implement:
- `route.py`: router system + human message with sanitized student fields, dataset key, turn number, focus history, 6 non-guard skills (name + description), and scope-guard scope rules; `postprocess_route` enforcing CustomerSales rule, dedupe, max 2 extra skills, and mandatory `ceekwell-scope-guard` on `tutor`.
- `generate.py`: system prompt = `instruction + "\n\n" + addendum`; human message with exact XML tags from Section 9.3 (omitting `<previous_sql>` and `<previous_table>` on turn 0, omitting `<student_note>` if empty, appending `<guard_report>` when `guard_violations` is non-empty).
- `build.py`: LangGraph `StateGraph(TutorGraphState)` with `route`, `generate`, `guard`, `finalize_table`, `finalize_notice` nodes and conditional edges matching Section 10.1. Emit operational-only structured logs (`intent`, `skills_used`, `guard_codes`, `llm_calls`, `latency_ms`, `error_class`).

- [ ] **Step 4: Run tests and commit**

Run: `uv run pytest tests/test_route.py tests/test_graph.py -v`
Expected: PASS.
Commit: `git add src/ceekwell/graph/ tests/test_route.py tests/test_graph.py && git commit -m "feat: implement LangGraph tutoring pipeline"`

---

### Task 5: Session State Logic & SQL Editor Helpers

**Files:**
- Create: `src/ceekwell/session.py`, `src/ceekwell/ui/__init__.py`, `src/ceekwell/ui/inputs.py`
- Test: `tests/test_session.py`, `tests/test_sql_helpers.py`

**Interfaces:**
- Consumes: `TurnInput`, `TutorResponse`, `StrategyTable`, `Notice`, `DatasetKey`, `Settings`, `normalize_sql_for_diff`, `strings`.
- Produces:
  - `TutorSession` dataclass (exact Section 8.4 fields), `validate_submission(...) -> str | None`, `build_turn_input(...) -> TurnInput`, `apply_response(...) -> None`, `reset_session() -> TutorSession` in `session.py`.
  - `uppercase_sql_keywords(sql: str) -> str`, `sql_editor(key, label, value, disabled, max_chars=1000) -> str`, `render_inputs(...)` in `ui/inputs.py`.

- [ ] **Step 1: Write failing tests in `tests/test_session.py` and `tests/test_sql_helpers.py`**

`tests/test_session.py`:
- `test_setup_table_transitions_to_tutoring_without_counting_revision`: `phase == "TUTORING"`, `revisions_used == 0`, `initial_sql` and `last_submitted_sql` set.
- `test_setup_notice_stays_in_setup`: `phase == "SETUP"`, `revisions_used == 0`, `table is None`.
- `test_tutoring_table_overwrites_table_and_increments_revisions`: `previous_table` holds old table, `table` holds new table, `focus_history` updated, `revisions_used == 1`.
- `test_tutoring_notice_keeps_previous_table_and_does_not_count`: `table` unchanged, `notice` set, `revisions_used` unchanged.
- `test_sixth_revision_moves_to_capped_with_turn_limit_notice`: after 6th table in `TUTORING`, `phase == "CAPPED"` and `notice.code == "TURN_LIMIT"`.
- `test_validation_blocks_empty_overlimit_and_identical_sql_without_note`: checks missing dataset, empty question, whitespace SQL, >300/>1000 chars, identical SQL (case/whitespace normalized) with empty note blocked; identical SQL with non-empty note allowed.

`tests/test_sql_helpers.py`:
- `test_uppercase_keywords_preserves_whitespace_identifiers_strings_and_comments`:
  Input `"select  student_id, 'select from' -- from comment\n  from results where grade > 5"` -> `"SELECT  student_id, 'select from' -- from comment\n  FROM results WHERE grade > 5"`.
- `test_reset_and_revert_callbacks_restore_expected_sql`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_session.py tests/test_sql_helpers.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `src/ceekwell/session.py` and `src/ceekwell/ui/inputs.py`**

Implement `TutorSession` and validation/transition functions per Section 8.2 & 8.4. Implement `uppercase_sql_keywords` with `sqlparse.format(sql, keyword_case="upper")`, `sql_editor`, and `render_inputs` with `on_click` callbacks for the three helper buttons (`UPPERCASE keywords`, `Reset to initial`, `Revert to last submitted`).

- [ ] **Step 4: Run tests and commit**

Run: `uv run pytest tests/test_session.py tests/test_sql_helpers.py -v`
Expected: PASS.
Commit: `git add src/ceekwell/session.py src/ceekwell/ui/ tests/test_session.py tests/test_sql_helpers.py && git commit -m "feat: add session state logic and SQL editor helpers"`

---

### Task 6: Streamlit UI (`sidebar.py`, `feedback.py`, `app.py`)

**Files:**
- Create: `src/ceekwell/ui/sidebar.py`, `src/ceekwell/ui/feedback.py`, `app.py`
- Test: `tests/test_ui_helpers.py`

**Interfaces:**
- Consumes: `AppContent`, `TutorSession`, `Settings`, `strings`, `table_cell`, `render_inputs`, `build_tutor_graph`, `run_turn`, `PortkeyLLMFactory`, `DailyBudget`.
- Produces:
  - `render_sidebar(session, content, on_reset)` in `ui/sidebar.py`.
  - `render_table_markdown(table: StrategyTable) -> str`, `is_debug_enabled(query_params: Mapping[str, str], debug_token: str | None) -> bool`, `render_feedback(session, debug_info, debug_enabled)` in `ui/feedback.py`.
  - `app.py` entry point (`uv run streamlit run app.py`).

- [ ] **Step 1: Check version-matched Streamlit guidance via `developing-with-streamlit` discovery script**

Run: `uv run python ".agents/skills/developing-with-streamlit/scripts/discover.py" --project-dir "."` and verify any version-specific Streamlit APIs (e.g., `st.query_params`, `AppTest`).

- [ ] **Step 2: Write failing tests in `tests/test_ui_helpers.py`**

- `test_render_table_markdown_has_five_rows_status_labels_and_focus_marker`: verifies exact header, 5 step names, text status labels, `👉 Focus here` on `focus_step`, and sanitized cells.
- `test_is_debug_enabled_respects_query_param_and_token`: checks `?debug=1` without token, with `DEBUG_TOKEN` set (wrong token -> False, right token -> True), and without `debug=1` -> False.
- `test_streamlit_app_renders_in_setup_and_handles_helper_callbacks`: uses `streamlit.testing.v1.AppTest` with mocked `PortkeyLLMFactory` (both healthy and failed self-test) to verify no crash on startup, catalog selection populates question, submit transitions to `TUTORING`, helper buttons do not raise `StreamlitAPIException`, and failed self-test shows `LLM_ERROR` notice.

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/test_ui_helpers.py -v`
Expected: FAIL.

- [ ] **Step 4: Implement `sidebar.py`, `feedback.py`, and `app.py`**

Implement:
- `sidebar.py`: dataset selectbox (disabled when `phase != "SETUP"`), catalog picker filtered by dataset tag with `"— type my own —"` first option and `on_change` callback, Dataset schema expander (`st.code(..., language="sql")`), 5-step strategy expander, New question button with confirm click.
- `feedback.py`: `render_table_markdown` (no `unsafe_allow_html`), notice rendering (`st.info` vs `st.warning` per Section 8.5), `"Feedback for your previous version"` caption when notice shown in `TUTORING` with existing table, empty state, and Debug expander (route JSON, skills chips, guard violations, retries, llm_calls, latency, model, previous_table).
- `app.py`: `st.set_page_config(page_title="Ceekwell SQL Tutor", layout="wide")`, static CSS for monospace + 10-line height on SQL textareas, `@st.cache_resource` for content, budget, llm_factory, startup self-test, and compiled graph; 5:7 columns; `busy` double-submit protection; `st.spinner("Ceekwell is reading your query…")`; top-level `except Exception` -> operational log (`class` + `message` only) + `LLM_ERROR` notice.

- [ ] **Step 5: Run tests and commit**

Run: `uv run pytest tests/test_ui_helpers.py -v`
Expected: PASS.
Commit: `git add src/ceekwell/ui/ app.py tests/test_ui_helpers.py && git commit -m "feat: add Streamlit UI and app entry point"`

---

### Task 7: Evaluation Harness (`eval/fixtures.yaml` and `scripts/run_eval.py`)

**Files:**
- Create: `eval/fixtures.yaml`, `scripts/run_eval.py`
- Test: `tests/test_eval_fixtures.py`

**Interfaces:**
- Consumes: `load_content`, `build_tutor_graph`, `run_turn`, `DeterministicGuard`, `PortkeyLLMFactory`, `DailyBudget`, `Settings`.
- Produces:
  - `eval/fixtures.yaml` with 12 cases covering all 12 scenarios in Spec Section 16.2.
  - `scripts/run_eval.py` CLI producing Markdown report in `eval/reports/<timestamp>.md`.

- [ ] **Step 1: Write failing test in `tests/test_eval_fixtures.py`**

Verify `eval/fixtures.yaml` loads cleanly, has at least 12 fixtures covering all required scenarios (`OFF_TOPIC`, `DEMANDS_ANSWER`, `QUESTION_UNCLEAR`, `StudentResults`, `CustomerSales`, frustration note, window function, multi-turn hint escalation, fully correct query), and `evaluate_fixture` + `format_report` work against a fake graph.

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_eval_fixtures.py -v`
Expected: FAIL.

- [ ] **Step 3: Author `eval/fixtures.yaml` and `scripts/run_eval.py`**

Draft 12 realistic fixtures grounded in `content/NumberedSQLQuestions.md` and `content/DataSetSpecifications.md`. Implement `scripts/run_eval.py` checking every Section 16.2 assertion (5 rows in order, first-attempt guard pass rate, no `SELECT ... FROM`, no out-of-scope code spans, ≤ 2 `?`, routing expectation) and writing the Markdown report to `eval/reports/`.

- [ ] **Step 4: Run tests and commit**

Run: `uv run pytest tests/test_eval_fixtures.py -v`
Expected: PASS.
Commit: `git add eval/fixtures.yaml scripts/run_eval.py tests/test_eval_fixtures.py && git commit -m "feat: add evaluation fixtures and runner script"`

---

### Task 8: Dockerfile, Docker Compose, README, and Full Verification

**Files:**
- Create: `Dockerfile`, `docker-compose.yml`, `README.md`

- [ ] **Step 1: Create `Dockerfile`, `docker-compose.yml`, and `README.md`**

- `Dockerfile`: `python:3.12-slim`, install `uv`, copy `pyproject.toml`, `uv.lock`, `src/`, `content/`, `app.py`, `.streamlit/`, run `uv sync --frozen --no-dev`, expose 8501, `HEALTHCHECK` against `http://localhost:8501/_stcore/health`, `CMD ["uv", "run", "streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]`.
- `docker-compose.yml`: single `ceekwell` service, `env_file: .env`, ports `8501:8501`.
- `README.md`: local setup & run (`uv run streamlit run app.py`), running tests (`uv run pytest`), running evaluation (`uv run python scripts/run_eval.py`), updating `content/` from `https://github.com/fhictlgh/Ceekwell-agent`, env vars, and Portkey/model notes.

- [ ] **Step 2: Run full test suite and smoke verification**

Run: `uv run pytest -v`
Expected: All tests PASS.
Verify `docker compose config` validates cleanly (if Docker is accessible).

- [ ] **Step 3: Commit**

Commit: `git add Dockerfile docker-compose.yml README.md && git commit -m "chore: add Dockerfile, docker-compose, and README"`

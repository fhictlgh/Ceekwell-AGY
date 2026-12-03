# Ceekwell Web Tutor

A purpose-built Streamlit + LangChain + LangGraph web tutor for Semester 2 T-SQL students. Students submit a question and an SQL attempt, receive feedback strictly inside a 5-row solution strategy table, and iterate up to 6 revisions without ever being handed the solution.

## Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- A Portkey API key (`PORTKEY_API_KEY`) configured in your environment or `.env` file

## Configuration

Copy `.env.example` to `.env` (or export environment variables directly):

```bash
cp .env.example .env
```

Required / key environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `PORTKEY_API_KEY` | required | Portkey gateway API key |
| `PORTKEY_VIRTUAL_KEY` | none | Optional Portkey virtual key |
| `PORTKEY_CONFIG_ID` | none | Optional Portkey config ID |
| `PORTKEY_PROVIDER` / `PROVIDER_API_KEY` | none | Optional explicit provider routing (ignores `OPENAI_API_KEY`) |
| `PORTKEY_BASE_URL` | `https://api.portkey.ai/v1` | Optional override for a self-hosted Portkey gateway |
| `LLM_MODEL` | `gpt-6.1-sol` | Model used by both router and generator (no `temperature` is ever sent) |
| `LLM_TIMEOUT_S` | `60` | Per-call timeout in seconds |
| `MAX_REVISIONS` | `6` | Maximum revisions after the initial attempt |
| `DAILY_CALL_CAP` | `2000` | Global daily model call cap (UTC day) |
| `MAX_QUESTION_CHARS` / `MAX_SQL_CHARS` / `MAX_NOTE_CHARS` | `300` / `1000` / `300` | Input length limits |
| `DEBUG_TOKEN` | none | If set, debug mode requires `?debug=1&token=<DEBUG_TOKEN>` |
| `CONTENT_DIR` | `./content` | Path to Ceekwell instruction, datasets, catalog, skills, and guard rules |

## Running Locally

```bash
uv sync
uv run streamlit run app.py
```

Open `http://localhost:8501`. Add `?debug=1` (or `?debug=1&token=<DEBUG_TOKEN>` when `DEBUG_TOKEN` is set) to inspect routing, invoked skills, guard violations, and call counts.

## Running Unit Tests

All unit tests run offline with a fake chat model (no network or API calls):

```bash
uv run pytest -v
```

## Running the Real-Model Evaluation

`scripts/run_eval.py` runs the 12 fixtures in `eval/fixtures.yaml` against the configured Portkey model and writes a Markdown report into `eval/reports/`:

```bash
uv run python scripts/run_eval.py
```

## Running with Docker

```bash
docker compose up --build
```

The app is served on port `8501` with a health check at `/_stcore/health`.

## Updating Content from `Ceekwell-agent`

The tutoring instructions, dataset DDLs, question catalog, and 7 skills are copied unchanged from [`fhictlgh/Ceekwell-agent`](https://github.com/fhictlgh/Ceekwell-agent):

1. Clone or pull `https://github.com/fhictlgh/Ceekwell-agent`.
2. Copy:
   - `Ceekwell-Instruction.md` → `content/Ceekwell-Instruction.md`
   - `knowledge/DataSetSpecifications.md` → `content/DataSetSpecifications.md`
   - `knowledge/NumberedSQLQuestions.md` → `content/NumberedSQLQuestions.md`
   - `skills/*` → `content/skills/`
3. Keep `content/app_addendum.md` and `content/guard_rules.yaml` in place.
4. Run `uv run pytest tests/test_content_loader.py -v` to verify parsing.

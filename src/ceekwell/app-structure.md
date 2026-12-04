## Big picture

This is a **Streamlit SQL tutoring app** organized into a thin UI/orchestration layer, a LangGraph tutoring pipeline, and supporting modules for state, model access, content, and validation. It returns feedback in a five-step strategy table and keeps tutoring across revisions in the browser session. See the `README` and `app.py`.

## Where the core loop lives

The main pipeline is assembled and invoked in `graph/build.py`. It’s a bounded **route → generate → guard** flow, not an open-ended tool-using agent loop:

1. **Route** — `graph/route.py` classifies the submission, selects tutoring skills, and applies deterministic skill rules.
2. **Generate** — `graph/generate.py` asks the model for a structured five-row table on the first turn, or a revision delta on later turns.
3. **Guard** — `graph/guard.py` checks the result against deterministic rules. A failed check sends the generator through one retry with a report of what to fix; the graph then returns a table or a notice.

The shared graph state and data contracts are in `graph/state.py` and `models.py`.

## Module map

- **`app.py`** — Streamlit entry point. Loads cached runtime dependencies, renders the page, validates submissions, invokes the graph, and applies its response.
- **`ui/`** — UI components split by responsibility: `inputs.py` for student inputs and controls, `sidebar.py` for dataset/catalog/schema selection and reset, and `feedback.py` for notices, results, and debug details.
- **`session.py`** — Per-browser tutoring state, submission checks, turn-input construction, and phase transitions (`SETUP`, `TUTORING`, `CAPPED`). The app stores this in Streamlit session state.
- **`llm.py`** and **`config.py`** — Portkey-routed model setup, structured calls, retry handling, startup self-test, and environment-based settings.
- **`budget.py`** — Thread-safe, in-process daily model-call cap.
- **`content_loader.py`** — Loads and validates the tutoring instructions, dataset schemas, question catalog, skill files, and guard rules.
- **`sanitize.py`** and **`strings.py`** — Student-input/output cleanup and centralized UI text.

The `content/` directory keeps much of the tutor’s domain knowledge and behavioral guidance outside Python code. Tests live in `tests/`; `scripts/run_eval.py` runs the fixtures against a configured real model.
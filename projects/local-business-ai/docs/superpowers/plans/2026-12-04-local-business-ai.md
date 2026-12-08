# Local Business AI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a sellable local AI operations platform for small businesses with persistent SQLite data, deterministic offline behavior, optional local Ollama, CSV workflows, analytics, and a responsive dashboard.

**Architecture:** `app.py` owns startup, `api.py` owns FastAPI routes and validation, `db.py` owns SQLite schema/queries/import-export, `agent.py` owns FAQ retrieval, review replies, reminders, Ollama boundary, and `ui/` owns the browser workbench. The database uses relational tables plus FTS5 for knowledge and FAQ retrieval. All workflows have deterministic local behavior before any optional Ollama call.

**Tech Stack:** Python 3.11+, FastAPI, Uvicorn, sqlite3/FTS5, vanilla HTML/CSS/JavaScript, pytest, httpx.

**Spec:** `docs/superpowers/specs/2026-12-04-local-business-ai-design.md`

## Global Constraints

- Use Python + FastAPI + SQLite + plain HTML/JavaScript, with modules `agent.py`, `db.py`, `api.py`, and `ui/`.
- Run with `python app.py` from the project directory.
- Ollama is optional, local-only, configurable through environment variables, and never requires a cloud API.
- Only loopback Ollama URLs are accepted; redirects and remote destinations are blocked.
- Persist data in SQLite and support CSV import/export with row-level validation feedback.
- Do not hardcode API keys or secrets, and do not touch `onecof3-site`.
- No UI text may call working functionality a demo, placeholder, or incomplete feature.

## Review Focus

- A valid and invalid row in the same CSV must preserve valid data and report the invalid row; test in CSV task.
- A question with no matching business evidence must not fabricate an answer; test in agent task.
- Ollama must remain optional and remote/redirect URLs must be rejected; test in agent/API task.
- Appointment reminder generation must not send anything externally and must persist reminder status; test in appointments task.
- Data must survive a new database connection and restart; test in persistence/integration task.

### Task 1: Scaffold, schema, and database layer

**Files:**
- Create: `app.py`, `config.py`, `db.py`, `requirements.txt`, `.gitignore`
- Create: `tests/test_db.py`

**Interfaces:**
- `BusinessDB(path: Path)` with `initialize()`, CRUD methods for settings, knowledge, faqs, customers, appointments, reviews, activity events, analytics, and `close()`.
- `import_csv(entity: str, raw: bytes) -> dict` and `export_csv(entity: str) -> str`.

- [ ] Write failing tests for schema creation, persistence across instances, CRUD for core entities, analytics aggregation, and seed settings.
- [ ] Run focused tests and verify failure.
- [ ] Implement schema with foreign keys, indexes, FTS5 tables, timestamps, and safe parameterized queries.
- [ ] Implement CRUD and transactional persistence; seed only a minimal editable business profile/settings row.
- [ ] Implement analytics summary queries and activity event storage.
- [ ] Run focused tests; expected PASS.

### Task 2: CSV validation and import/export

**Files:**
- Modify: `db.py`
- Create: `csv_tools.py`
- Create: `tests/test_csv_tools.py`

**Interfaces:**
- `parse_csv_rows(entity: str, raw: bytes, max_rows: int = 2000) -> tuple[list[dict], list[dict]]`.
- Import result includes `imported`, `rejected`, and per-row error messages.

- [ ] Write failing tests for UTF-8 decoding, required headers, valid/invalid mixed rows, dates/numbers, bounded rows, and round-trip export.
- [ ] Implement entity schemas and aliases for FAQ, customers, appointments, reviews, and knowledge sources.
- [ ] Implement row-level validation and import only valid rows in one transaction.
- [ ] Implement UTF-8 CSV export with stable headers and safe response filenames.
- [ ] Run CSV tests; expected PASS.

### Task 3: Agent logic and local Ollama adapter

**Files:**
- Create: `agent.py`
- Create: `tests/test_agent.py`

**Interfaces:**
- `BusinessAgent(db: BusinessDB, ollama: OllamaClient | None = None)`.
- `answer_faq(question: str) -> dict`, `generate_review_reply(review_id: int, tone: str) -> dict`, `generate_reminder(appointment_id: int) -> dict`, `classify_review_tone(body: str, rating: int) -> str`.
- `OllamaClient.answer(prompt: str, context: list[dict]) -> str | None`.

- [ ] Write failing tests for FAQ matching/citations, no-evidence answer, all three review tones, review classification, personalized reminder text, and Ollama unavailable fallback.
- [ ] Implement normalized keyword scoring across FAQs and knowledge chunks; record FAQ activity events.
- [ ] Implement deterministic review templates for gratitude/apology/neutral, persist generated replies, and never include invented business promises.
- [ ] Implement appointment reminder generation and reminder status persistence without network sends.
- [ ] Implement Ollama loopback URL validation, no redirects, timeout handling, and local fallback.
- [ ] Run agent tests; expected PASS.

### Task 4: FastAPI API surface

**Files:**
- Create: `api.py`, `api_models.py`
- Modify: `app.py`, `db.py`
- Create: `tests/test_api.py`

**Interfaces:**
- Implement the routes in the design spec, including settings, knowledge, FAQs, FAQ ask, reviews/replies, appointments/reminders, CSV endpoints, analytics, and health.
- JSON errors use `{error: str, details?: list}`; imports return `{imported: int, rejected: list}`.

- [ ] Write failing API tests for health, all CRUD surfaces, FAQ ask, review reply, appointment reminder, CSV import/export, analytics, and remote Ollama rejection.
- [ ] Implement app factory/dependency wiring so tests can use a temporary SQLite path.
- [ ] Implement multipart/text and JSON validation, row-level import feedback, safe IDs, and no outbound network behavior except optional loopback Ollama.
- [ ] Implement static UI serving and health status with Ollama reachability.
- [ ] Run API tests; expected PASS.

### Task 5: Product workbench UI

**Files:**
- Create: `ui/index.html`, `ui/styles.css`, `ui/app.js`

**Interfaces:**
- Consumes all Task 4 endpoints.
- Provides Overview, Knowledge Base, FAQ, Reviews, and Reminders tabs; CRUD forms, CSV import/export, search/ask, reply generation, reminder generation, toast/error states, and responsive layouts.

- [ ] Build semantic dashboard shell with top status bar, sidebar navigation, KPI overview, and tab panels.
- [ ] Build Knowledge Base and FAQ workflows with source/FAQ tables, forms, import/export, and ask composer with citations.
- [ ] Build Reviews and Reminders workflows with forms, filters, generated text panels, copy controls, and status updates.
- [ ] Add responsive CSS, keyboard focus states, no external assets, and accessible labels.
- [ ] Add frontend state management and API error handling; verify each tab calls the real backend.

### Task 6: Documentation and end-to-end verification

**Files:**
- Create: `README.md`
- Create: `tests/test_integration.py`
- Modify: `requirements.txt` if needed

- [ ] Write an integration test covering temporary DB setup, FAQ ask, review reply, appointment reminder, CSV round trip, analytics, and persistence after reconnect.
- [ ] Run `python -m pytest -q`; expected all tests pass.
- [ ] Write README with venv setup, `python app.py`, localhost URL, Ollama optional setup, environment variables, CSV formats, storage location, and tests.
- [ ] Start `python app.py`, verify `/api/health`, `/`, static UI assets, and at least one real API workflow over HTTP.
- [ ] Re-run tests and compileall; record exact output in final report.

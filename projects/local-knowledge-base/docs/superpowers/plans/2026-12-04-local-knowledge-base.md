# Local Knowledge Base Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local FastAPI knowledge base that indexes UTF-8 text files in SQLite FTS5 and answers questions from local excerpts, with optional Ollama support and a complete browser workbench.

**Architecture:** A small Python application separates text processing, SQLite persistence/search, answer generation, and HTTP routes. The plain frontend is served by FastAPI and talks only to local JSON endpoints. SQLite stores document metadata, chunks, and an FTS5 index; Ollama is an optional local enhancement with deterministic extractive fallback.

**Tech Stack:** Python 3.11+, FastAPI, Uvicorn, SQLite3/FTS5, vanilla HTML/CSS/JavaScript, pytest, httpx.

**Spec:** `docs/superpowers/specs/2026-12-04-local-knowledge-base-design.md`

## Global Constraints

- Use Python with FastAPI backend and plain HTML/CSS/JavaScript frontend.
- SQLite is the only persistent data store; database lives under the project runtime data directory.
- Run with `python app.py` from the project directory.
- Ollama is optional and local-only; no cloud AI request, analytics, telemetry, or CDN dependency.
- Support UTF-8 text/code uploads up to 5 MB per file.
- Existing `onecof3-site` must remain untouched.
- Do not put user-facing “demo”, “placeholder”, or unavailable-service disclaimers in the product UI.

## Review Focus

- A batch containing valid and invalid files must partially succeed and report each file's result; test in the upload API task.
- Re-importing the same filename must update its document rather than create duplicates; test in the persistence task.
- Empty queries and no-match questions must return structured, usable responses without fabricated claims; test in the search/answer task.
- Files without a final newline and chunk boundaries must use 1-based inclusive line ranges; test in the chunker task.
- Ollama timeout/unavailability must leave deterministic local answers working; test in the Ollama/answer task.

### Task 1: Project scaffold and text processing core

**Files:**
- Create: `app.py`
- Create: `config.py`
- Create: `text_processing.py`
- Create: `tests/test_text_processing.py`
- Create: `requirements.txt`
- Create: `.gitignore`

**Interfaces:**
- Produces `SUPPORTED_EXTENSIONS`, `MAX_FILE_SIZE_BYTES`, `split_into_chunks(text: str, chunk_lines: int = 40, overlap_lines: int = 8) -> list[dict]`, and `normalize_query(query: str) -> str`.

- [ ] **Step 1: Write failing tests** for supported extensions, 5 MB limit constant, 1-based line ranges, no-final-newline handling, overlap, and whitespace-only query normalization.
- [ ] **Step 2: Run `pytest tests/test_text_processing.py -q` and verify failure because the module/functions do not exist.
- [ ] **Step 3: Implement the constants and pure functions in `text_processing.py`; reject oversized/unsupported files at the service boundary, not in the chunker.
- [ ] **Step 4: Add minimal `app.py` entrypoint placeholder and dependency files; keep startup implementation for the API task.
- [ ] **Step 5: Run `pytest tests/test_text_processing.py -q`; expected PASS.

### Task 2: SQLite persistence, FTS5 indexing, and local retrieval

**Files:**
- Create: `database.py`
- Create: `tests/test_database.py`
- Modify: `config.py`

**Interfaces:**
- Produces `KnowledgeStore(db_path: Path)`, `initialize()`, `upsert_document(filename: str, content: str, size_bytes: int) -> dict`, `list_documents() -> list[dict]`, `delete_document(document_id: int) -> bool`, and `search(query: str, limit: int = 8) -> list[dict]`.
- Search result dicts include `chunk_id`, `document_id`, `filename`, `start_line`, `end_line`, `text`, and `score`.

- [ ] **Step 1: Write failing tests** for schema creation, document persistence across store instances, same-filename update, FTS-ranked retrieval, deletion, and empty/no-match results.
- [ ] **Step 2: Run `pytest tests/test_database.py -q`; expected failure due to missing `KnowledgeStore`.
- [ ] **Step 3: Implement SQLite schema with foreign keys, cascade deletion, documents, chunks, and FTS5 virtual table; use one connection per store operation with explicit commits.
- [ ] **Step 4: Implement same-filename upsert semantics: replace old chunks and metadata when the normalized original filename matches; different filenames remain separate even with identical content.
- [ ] **Step 5: Implement FTS query tokenization safely and return source metadata plus 1-based ranges.
- [ ] **Step 6: Run the database tests; expected PASS.

### Task 3: Deterministic answer engine and optional Ollama adapter

**Files:**
- Create: `answer_engine.py`
- Create: `tests/test_answer_engine.py`

**Interfaces:**
- Produces `build_deterministic_answer(question: str, results: list[dict]) -> dict` and `OllamaClient(base_url: str, model: str, timeout_seconds: float = 12.0).answer(question: str, results: list[dict]) -> str | None`.
- Answer dict includes `text`, `mode` (`"local-rules"` or `"ollama"`), and `citations`.

- [ ] **Step 1: Write failing tests** for relevant sentence selection, citation generation, no-result response, empty question rejection, and Ollama failure fallback.
- [ ] **Step 2: Run `pytest tests/test_answer_engine.py -q`; expected failure because the module is missing.
- [ ] **Step 3: Implement deterministic scoring using query terms, preserve source excerpts, and return a clear no-evidence response without invented facts.
- [ ] **Step 4: Implement Ollama using Python's standard library HTTP client or a minimal dependency; send only the question and retrieved excerpts to the local endpoint and return `None` on timeout, connection failure, or malformed response.
- [ ] **Step 5: Run answer-engine tests; expected PASS without Ollama installed.

### Task 4: FastAPI routes and upload validation

**Files:**
- Modify: `app.py`
- Create: `api_models.py`
- Create: `tests/test_api.py`

**Interfaces:**
- Routes: `GET /api/health`, `GET /api/documents`, `POST /api/documents`, `DELETE /api/documents/{document_id}`, `GET /api/search`, `POST /api/ask`, and `GET /`.
- Upload endpoint accepts multipart files, processes each independently, and returns `{uploaded: [...], errors: [...]}`.

- [ ] **Step 1: Write failing API tests** for health, multi-file partial success, unsupported extension, invalid UTF-8, >5 MB rejection, persistence, search, ask, and deletion.
- [ ] **Step 2: Run `pytest tests/test_api.py -q`; expected failure because routes are absent.
- [ ] **Step 3: Implement FastAPI app startup, static frontend serving, store initialization, and dependency wiring.
- [ ] **Step 4: Implement per-file validation and partial-success upload responses; use safe original filenames and never use user filenames as filesystem paths.
- [ ] **Step 5: Implement search and ask routes with normalized validation, retrieved excerpts, deterministic answer first, and optional Ollama only when configured.
- [ ] **Step 6: Run API tests; expected PASS.

### Task 5: Responsive workbench UI

**Files:**
- Create: `static/index.html`
- Create: `static/styles.css`
- Create: `static/app.js`

**Interfaces:**
- Consumes the API routes from Task 4.
- Provides upload, source list, delete, Search/Ask mode switch, result cards, citations, loading states, error states, and responsive layout.

- [ ] **Step 1: Implement semantic HTML layout with header status, sources rail, upload area, query composer, answer panel, and result list.
- [ ] **Step 2: Implement CSS for a clean business workbench: responsive two-column desktop layout, stacked mobile layout, visible focus states, readable code/text excerpts, and no external assets.
- [ ] **Step 3: Implement frontend API calls, rendering, upload progress/result feedback, deletion confirmation, empty state, and Ollama/local mode status.
- [ ] **Step 4: Verify the UI against a running local server at desktop and narrow widths.

### Task 6: README, integration verification, and test cleanup

**Files:**
- Create: `README.md`
- Create: `tests/test_integration.py`
- Modify: `requirements.txt` if needed

- [ ] **Step 1: Write an integration test that starts with a temporary database, uploads a text document through the app client, searches it, asks a question, and verifies persistence after a new store instance.
- [ ] **Step 2: Run the complete suite with `pytest -q`; expected all tests pass.
- [ ] **Step 3: Write README instructions for creating a virtual environment, installing requirements, running `python app.py`, opening the local URL, optional Ollama setup, supported extensions, storage location, and test command.
- [ ] **Step 4: Start the app with `python app.py`, verify the server responds to `/api/health`, upload a real UTF-8 fixture, restart and verify the document remains, and open the UI in a browser.
- [ ] **Step 5: Run a final `pytest -q` and record the exact result in the completion report.

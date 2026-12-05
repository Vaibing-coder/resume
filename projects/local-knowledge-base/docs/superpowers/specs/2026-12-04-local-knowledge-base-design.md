# Local Knowledge Base — Design

## Intent

Build a local-first knowledge workspace for people who keep notes, articles, and technical documentation on their computer and want fast, source-grounded answers without sending documents to a cloud service. The application must be useful with no model installed and must gain richer natural-language answers when Ollama is available.

## Goals

- Import supported text documents through the browser UI and persist their contents and metadata in SQLite.
- Split documents into searchable chunks and index them in SQLite FTS5.
- Search locally and show ranked source excerpts with document names and line context.
- Ask a question and receive a concise answer assembled from relevant local excerpts.
- Optionally call a locally running Ollama model only; never require a cloud AI request.
- Provide a clean responsive workbench rather than a marketing page.
- Offer one-command startup, clear README instructions, and pytest coverage for core indexing/search/answer logic.

## Non-goals

- Audio transcription, user accounts, collaboration, cloud sync, semantic vector infrastructure, or a full desktop installer.
- Supporting binary formats such as PDF, DOCX, images, or scanned documents in this version.
- Claiming model-generated facts that are not backed by retrieved local excerpts.

## Anti-goals

- No external analytics, telemetry, CDN dependency, or cloud AI request.
- No UI language suggesting missing functionality is a demo or placeholder.
- No destructive replacement of source files; re-importing a file updates its own record.

## Constraints

- Python with FastAPI backend and plain HTML/CSS/JavaScript frontend.
- SQLite is the only persistent data store; database lives under the project runtime data directory.
- Run with `python app.py` from the project directory.
- Ollama integration is optional and detected at runtime through its local HTTP endpoint. The built-in deterministic answer mode remains the default fallback.
- The application must accept common UTF-8 text/code extensions, enforce a maximum upload size, and safely assign stored filenames.
- The existing `onecof3-site` remains untouched.

## Approaches considered

### A. SQLite FTS5 + deterministic extractive answers + optional Ollama (selected)

Store documents and chunks in SQLite, use FTS5 for ranked retrieval, and produce a deterministic answer by selecting and combining the strongest matching sentences. If Ollama is configured and reachable, send only the question and retrieved excerpts to the local model and display the result alongside citations. This gives reliable offline behavior, simple deployment, and a visible local-AI enhancement.

### B. Embeddings with a local vector database

Use a local embedding model and vector index for semantic retrieval. This could improve paraphrase search, but adds large model downloads, native dependencies, setup friction, and more failure modes than the requested one-command local app needs.

### C. Streamlit-only application

This would reduce backend code, but makes API boundaries, upload behavior, tests, and a polished multi-pane workbench less explicit. FastAPI plus plain frontend better demonstrates a complete local application while staying lightweight.

**Selected approach:** A. It satisfies local-first behavior without making model installation a prerequisite, while leaving a clean extension point for Ollama.

## Product flow

1. User opens the local workbench.
2. User uploads one or more text/code files.
3. Backend validates size and extension, extracts UTF-8 text, splits into overlapping chunks, stores metadata/chunks, and rebuilds the FTS index for that document.
4. The Sources panel shows indexed documents, chunk counts, and import times.
5. User enters a question or search phrase.
6. Backend retrieves ranked chunks locally and returns excerpts with source names and line ranges.
7. For Q&A, the answer engine first attempts Ollama when enabled and reachable; otherwise it returns a deterministic, source-grounded response. Each answer includes clickable source references.
8. User can remove a source, which removes its chunks and search records.

## UI shape

- Header: product name, local status, Ollama availability indicator.
- Left rail: upload control, indexed source list, source count and storage status.
- Main pane: question/search input, mode toggle (Ask / Search), result answer card, source excerpt cards.
- Empty state explains how to add the first local document in direct product language.
- Responsive layout collapses the rail above the main pane on narrow screens.

## Data model

- `documents`: id, original filename, stored filename, extension, byte size, content hash, imported timestamp, chunk count.
- `chunks`: id, document id, chunk index, start line, end line, text.
- `chunks_fts`: SQLite FTS5 virtual table over chunk text, linked to chunk id for ranked retrieval.

## API surface

- `GET /api/health` — local service and Ollama status.
- `GET /api/documents` — list indexed documents.
- `POST /api/documents` — upload and index one or more files.
- `DELETE /api/documents/{id}` — remove a document and its chunks.
- `GET /api/search?q=...&limit=...` — ranked local excerpts.
- `POST /api/ask` — question, mode/options, answer, and cited excerpts.
- `GET /` — serve the workbench UI.

## Builder decisions left open

The builder may choose exact chunk size/overlap, CSS tokens, JavaScript module structure, SQLite connection handling, Ollama model name/configuration, and the precise deterministic sentence-ranking formula, provided they preserve the goals and constraints above. The builder should add tests for chunk boundaries, duplicate imports, search ranking, deterministic fallback answers, and document deletion.

## Acceptance checks

- `python app.py` starts the service locally without Ollama.
- Uploading a supported text file persists it and it appears after restart.
- Search returns relevant excerpts with source metadata.
- Ask returns a non-empty source-grounded answer without a model.
- If Ollama is unavailable, the UI remains fully usable.
- Pytest passes for core logic and API persistence behavior.
- The interface opens in a browser and works at desktop and narrow viewport widths.

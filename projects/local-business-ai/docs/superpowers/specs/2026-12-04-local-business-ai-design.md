# Local Business AI — Product Design

## Intent

Build a sellable local-first operations platform for a small business owner. A coffee shop, barbershop, or workshop operator imports their own knowledge and customer operations data, then uses one desktop-local dashboard to answer customer questions, draft review replies, manage upcoming appointment reminders, and inspect basic operational analytics. No customer data or business documents leave the computer.

## Goals

- Provide a real FastAPI + SQLite application with clear modules: `agent.py`, `db.py`, `api.py`, and `ui/`.
- Store business knowledge, FAQs, customers, appointments, reviews, generated replies, and activity metrics persistently in SQLite.
- Import and export FAQ, customer, appointment, and review data with CSV workflows and validation feedback.
- Answer FAQ questions from the local knowledge base using ranked keyword search and optional local Ollama generation.
- Generate review replies with gratitude, apology, and neutral tones, grounded in the review text and business context.
- Show upcoming appointments and generate ready-to-send reminders without sending anything externally.
- Offer simple analytics: appointments by status, revenue estimates, FAQ query volume, review sentiment/tone counts.
- Present a polished responsive operational dashboard with four working tabs: Knowledge Base / FAQ / Reviews / Reminders, plus an analytics summary.
- Work fully without Ollama through deterministic rules and templates.

## Non-goals

- Cloud sync, multi-user authentication, external messaging delivery, payment processing, audio transcription, or a full CRM.
- Sending email/SMS/WhatsApp messages automatically; this version generates text and allows copying/exporting it.
- Medical, legal, or financial decision-making.

## Anti-goals

- No hardcoded API keys or secrets.
- No cloud AI, telemetry, CDN dependency, or external analytics.
- No UI copy calling functional paths demos, placeholders, or incomplete features.
- No destructive import that silently deletes records; imports use validated upsert/append semantics and report rejected rows.

## Constraints and defaults

- Python 3.11+, FastAPI, Uvicorn, SQLite, plain HTML/CSS/JavaScript.
- Run with `python app.py` from the project directory.
- Ollama is optional and local-only; default model is configurable through `OLLAMA_MODEL`, default `llama3.2:3b`.
- Only loopback Ollama URLs are accepted; redirects and remote destinations are blocked.
- Date/time values are stored as ISO 8601 local-business times; appointments are displayed in the local browser timezone.
- CSV files are UTF-8 with headers and bounded row counts; invalid rows are reported without discarding valid rows.
- The platform ships with a small built-in starter business profile only for empty-state usability; user data always overrides it and is persisted locally.

## Approaches considered

### A. Modular FastAPI monolith with SQLite and hybrid agent (selected)

One local process exposes JSON APIs and serves the UI. Domain modules keep persistence, agent decisions, and routes separate. SQLite provides relational persistence and FTS5 search. Rule-based behavior is always available; Ollama is an optional adapter for richer wording. This gives the strongest balance of product depth, one-command setup, offline reliability, and future extensibility.

### B. Streamlit application

Streamlit would shorten initial UI work but makes a multi-tab operations product, import feedback, API contracts, and independent testing less explicit. It is less suitable as a product-shaped platform with a clear frontend/backend boundary.

### C. Separate desktop shell (Electron/Tauri)

A desktop shell could improve packaging but adds a second runtime and installer complexity. It is unnecessary while the requirement is a local computer application accessible through localhost.

**Selected:** A, because it meets the requested architecture and delivers serious product behavior without cloud dependencies or fragile setup.

## Core workflows

### Knowledge Base

User adds a business document or FAQ CSV. Text is chunked and indexed in SQLite FTS5. The UI shows source records, import status, and counts. Documents can be removed deliberately.

### FAQ assistant

User asks a customer-style question. The agent normalizes the query, retrieves relevant FAQ/knowledge chunks, and returns a grounded answer with source references. With Ollama enabled, only the question and retrieved local excerpts are sent to loopback Ollama. With no matches, the agent says it needs more business information rather than inventing an answer.

### Reviews

User pastes/imports a review and selects a tone or uses automatic tone classification. The agent generates a concise reply using the review's sentiment and business context. The generated reply is saved with the review, can be regenerated, and can be copied/exported.

### Reminders

User imports or creates customers and appointments. The Reminders tab filters upcoming appointments, identifies overdue/no-contact records, and generates a personalized reminder message from a template. It tracks reminder status and never sends externally.

### Analytics

Dashboard cards and small tables summarize appointments by status, estimated revenue, review tone distribution, knowledge-source count, and FAQ query activity over a selectable date range.

## Data model

- `settings`: business name, category, timezone, address/contact, Ollama preferences.
- `knowledge_sources`: title, source type, content, hash, created/updated timestamps.
- `knowledge_chunks`: source id, chunk index, line range, text; `knowledge_fts` FTS5 virtual table.
- `faqs`: id, question, answer, category, active, timestamps.
- `customers`: id, name, phone, email, notes, consent flag, timestamps.
- `appointments`: id, customer id, service, starts_at, duration, status, price, notes, reminder status.
- `reviews`: id, author, rating, body, detected tone, reply tone, generated reply, timestamps.
- `activity_events`: event type, query/metadata JSON, created timestamp.

## API surface

- `GET /api/health`
- `GET/PATCH /api/settings`
- `GET/POST/DELETE /api/knowledge`, `POST /api/knowledge/import`, `GET /api/knowledge/export`
- `GET/POST/PATCH/DELETE /api/faqs`, `POST /api/faqs/import`, `GET /api/faqs/export`
- `POST /api/faq/ask`
- `GET/POST/PATCH/DELETE /api/reviews`, `POST /api/reviews/import`, `GET /api/reviews/export`, `POST /api/reviews/{id}/reply`
- `GET/POST/PATCH/DELETE /api/appointments`, `POST /api/appointments/{id}/reminder`, `GET /api/appointments/export`
- `GET /api/analytics/summary`
- `GET /` serves the UI.

## UI structure

- Top bar: business identity, local-only indicator, Ollama status, date range.
- Sidebar/tabs: Overview, Knowledge Base, FAQ, Reviews, Reminders.
- Each tab has a real data table/list, primary action, filters, import/export controls, and clear success/error feedback.
- Overview has KPI cards and compact operational lists; it is a dashboard, not a marketing hero.
- Responsive behavior collapses sidebar and tables into stacked cards on narrow screens.

## Builder choices left open

The builder may choose exact CSS tokens, JavaScript organization, chunk sizes, CSV column aliases, seed data presentation, and internal SQL query shapes. The builder must preserve the API behavior, local-only boundary, persistence semantics, and deterministic fallback guarantees above.

## Acceptance checks

- `python app.py` starts without Ollama.
- Fresh SQLite database is created and survives restart.
- FAQ import/search/answer works locally.
- Review creation generates replies for all three requested tones and persists them.
- Upcoming appointments show and reminders generate personalized text.
- CSV import/export works with valid and invalid rows reported separately.
- Analytics returns non-empty structured metrics after fixture data is loaded.
- Ollama remote URLs are rejected and unavailable Ollama never blocks deterministic paths.
- Pytest covers FAQ parsing, answer generation, review tones, reminders, CSV validation, and persistence.
- UI opens from localhost and all four requested tabs are functional.

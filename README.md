# Portfolio Showcase

A clean, publishable GitHub copy of the projects in `portfolio-showcase`. Each project is isolated under `projects/`; local environments, generated caches, SQLite runtime data, logs, temporary files, credentials, and real personal data are excluded.

## Projects

- **local-business-ai** — local-first FastAPI + SQLite operations workbench for knowledge, FAQs, reviews, appointments, reminders, CSV import/export, and optional loopback Ollama.
- **local-knowledge-base** — local knowledge-base application with document ingestion, search, and grounded answers.
- **ai-project** — standalone browser interface for an AI assistant.
- **portfolio-project-1** — standalone portfolio/landing page.
- **portfolio-project-2** — portfolio pages and nested visual project.

> `onecof3-site` is intentionally not copied because the original task explicitly prohibited touching it. It can be added only after that restriction is explicitly lifted.

## Clone from GitHub

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd <REPOSITORY_DIRECTORY>
```

Never commit `.env` files, API keys, OAuth credentials, database files, or customer data.

## Run `local-business-ai`

Windows launcher:

```bat
cd projects\local-business-ai
start_local_business_ai.bat
```

Manual launch:

```bash
cd projects/local-business-ai
python -m venv .venv
# Windows: .venv\Scriptsctivate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:8000>. Ollama is optional and local-only:

```powershell
$env:OLLAMA_URL = "http://127.0.0.1:11434"
$env:OLLAMA_MODEL = "llama3.2:3b"
python app.py
```

The application works without Ollama through deterministic local search and templates.

## Local data

`data/` is intentionally empty in this repository. `local-business-ai` creates `data/business.sqlite3` on first run; runtime SQLite files are ignored and must not be published.

## Tests

```bash
cd projects/local-business-ai
python -m pytest -q
python -m compileall -q .
```

The clean copy was checked for secret-like patterns, personal-data-like values, runtime artifacts, and Python compilation. `example.com` values in tests are synthetic fixtures.

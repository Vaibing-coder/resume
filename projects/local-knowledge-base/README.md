# Local Knowledge Base

A local-first knowledge workbench for UTF-8 text and code files. It stores documents in SQLite, indexes chunks with FTS5, returns source excerpts with line ranges, and answers questions deterministically without requiring a model. Ollama can optionally enhance answers when enabled and reachable on localhost.

## Run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8000.

## Tests

```bash
pytest -q
```

## Supported files and storage

Text/code files with common extensions such as `.txt`, `.md`, `.py`, `.js`, `.ts`, `.html`, `.css`, `.json`, `.yaml`, `.sql`, `.java`, `.go`, `.rs`, and `.vue` are accepted. Each file is limited to 5 MB and must be valid UTF-8. Re-importing a filename updates its existing record. Batch uploads report each successful and rejected file independently. The SQLite database is stored at `data/knowledge.sqlite3` by default; set `KNOWLEDGE_DB_PATH` to use another path.

## Optional Ollama

Install and run Ollama locally, then enable the adapter before starting:

```bash
set OLLAMA_ENABLED=1
set OLLAMA_MODEL=llama3.2:3b
python app.py
```

The application sends only the question and retrieved excerpts to the configured local Ollama endpoint (`OLLAMA_URL`, default `http://127.0.0.1:11434`). If it cannot be reached, deterministic local answers remain available.

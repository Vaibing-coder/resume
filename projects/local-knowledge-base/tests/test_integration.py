from fastapi.testclient import TestClient

import app as app_module
from database import KnowledgeStore


def test_upload_search_ask_and_persistence_across_store_instances(tmp_path, monkeypatch):
    db_path = tmp_path / "integrated.sqlite3"
    monkeypatch.setattr(app_module, "STORE", KnowledgeStore(db_path))
    app_module.STORE.initialize()
    client = TestClient(app_module.app)
    upload = client.post("/api/documents", files=[("files", ("research.md", "Search uses SQLite FTS5 with ranked local excerpts.".encode(), "text/markdown"))])
    assert len(upload.json()["uploaded"]) == 1
    assert client.get("/api/search", params={"q": "ranked excerpts"}).json()["results"]
    answer = client.post("/api/ask", json={"question": "How does search return excerpts?"}).json()
    assert "SQLite FTS5" in answer["answer"]["text"]
    reopened = KnowledgeStore(db_path)
    reopened.initialize()
    assert reopened.list_documents()[0]["filename"] == "research.md"

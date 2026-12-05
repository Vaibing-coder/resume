from fastapi.testclient import TestClient

import app as app_module
from text_processing import MAX_FILE_SIZE_BYTES


def client_for(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "STORE", app_module.KnowledgeStore(tmp_path / "api.sqlite3"))
    app_module.STORE.initialize()
    return TestClient(app_module.app)


def test_health_and_static_workbench_are_served(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["ollama"]["enabled"] is False
    assert "Local Knowledge" in client.get("/").text
    assert client.get("/static/styles.css").status_code == 200


def test_batch_upload_is_partial_and_search_ask_persist_and_delete(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    response = client.post("/api/documents", files=[
        ("files", ("guide.txt", "Local indexing uses SQLite FTS5 for quick search.".encode(), "text/plain")),
        ("files", ("bad.pdf", b"not supported", "application/pdf")),
        ("files", ("invalid.txt", b"\xff", "text/plain")),
    ])
    assert response.status_code == 200
    assert len(response.json()["uploaded"]) == 1
    assert len(response.json()["errors"]) == 2
    doc = response.json()["uploaded"][0]

    search = client.get("/api/search", params={"q": "SQLite FTS5"})
    assert search.status_code == 200 and search.json()["results"]
    asked = client.post("/api/ask", json={"question": "How does SQLite FTS5 help search?"})
    assert asked.status_code == 200
    assert asked.json()["answer"]["text"]
    assert asked.json()["answer"]["citations"]
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert client.get("/api/documents").json()["documents"] == []


def test_upload_rejects_files_over_five_megabytes_and_empty_queries_are_structured(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    response = client.post("/api/documents", files=[("files", ("large.txt", b"x" * (MAX_FILE_SIZE_BYTES + 1), "text/plain"))])
    assert len(response.json()["errors"]) == 1
    empty_search = client.get("/api/search", params={"q": "  "})
    assert empty_search.status_code == 200
    assert empty_search.json()["results"] == []
    empty_ask = client.post("/api/ask", json={"question": "  "})
    assert empty_ask.status_code == 422

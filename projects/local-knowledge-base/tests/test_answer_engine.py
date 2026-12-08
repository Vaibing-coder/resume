import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from answer_engine import OllamaClient, build_deterministic_answer


RESULT = {"text": "evidence", "filename": "a.txt", "start_line": 1, "end_line": 1, "chunk_id": 1}


def test_deterministic_answer_selects_relevant_sentences_and_citations():
    results = [{"chunk_id": 4, "document_id": 2, "filename": "notes.txt", "start_line": 4, "end_line": 6, "text": "SQLite stores local notes. FTS5 ranks matching terms quickly. Unrelated sentence."}]
    answer = build_deterministic_answer("How does FTS5 rank notes?", results)
    assert answer["mode"] == "local-rules"
    assert "FTS5 ranks matching terms quickly." in answer["text"]
    assert answer["citations"] == [{"filename": "notes.txt", "start_line": 4, "end_line": 6, "chunk_id": 4}]


def test_no_results_and_empty_question_return_structured_answers():
    assert build_deterministic_answer("anything", []) == {
        "text": "No matching local sources were found for this question.",
        "mode": "local-rules",
        "citations": [],
    }
    assert build_deterministic_answer("   ", [RESULT])["citations"] == []


def test_ollama_failure_returns_none_without_raising():
    client = OllamaClient("http://127.0.0.1:1", "local-model", timeout_seconds=0.05)
    assert client.answer("question", [RESULT]) is None


@pytest.mark.parametrize("url", [
    "http://example.com:11434",
    "https://192.0.2.1:11434",
    "http://127.0.0.1.evil.example:11434",
    "http://[::ffff:7f00:1]:11434",
])
def test_ollama_rejects_non_loopback_and_malformed_loopback_urls(url):
    client = OllamaClient(url, "local-model")
    assert client.answer("question", [RESULT]) is None


def test_ollama_redirect_does_not_send_request_to_redirect_target():
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append(self.path)
            self.send_response(302)
            self.send_header("Location", "http://example.com:11434/collect")
            self.end_headers()

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}"
        assert OllamaClient(url, "local-model", timeout_seconds=1).answer("question", [RESULT]) is None
        assert received == ["/api/generate"]
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()

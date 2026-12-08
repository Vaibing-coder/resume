from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from api import create_app


def test_full_local_workflow_and_restart(tmp_path):
    path = tmp_path / "integration.sqlite3"
    client = TestClient(create_app(path))
    client.post("/api/knowledge", json={"title": "Policies", "content": "Appointments require 24 hours notice."})
    client.post("/api/faqs", json={"question": "What is your cancellation policy?", "answer": "Appointments require 24 hours notice."})
    customer = client.post("/api/customers", json={"name": "Riley"}).json()
    client.post("/api/appointments", json={"customer_id": customer["id"], "service": "Consult", "starts_at": (datetime.now() + timedelta(days=1)).isoformat(), "duration": 45, "price": 75})
    review = client.post("/api/reviews", json={"author": "Riley", "rating": 5, "body": "Helpful team."}).json()
    assert client.post(f"/api/reviews/{review['id']}/reply", json={"tone": "gratitude"}).status_code == 200
    assert client.post("/api/faq/ask", json={"question": "How much notice to cancel?"}).json()["grounded"]
    assert client.get("/api/analytics/summary").json()["appointments"]["total"] == 1
    export = client.get("/api/faqs/export")
    assert b"cancellation" in export.content
    client.close()

    restarted = TestClient(create_app(path))
    assert restarted.get("/api/faqs").json()[0]["question"].startswith("What is")
    assert restarted.get("/api/reviews").json()[0]["generated_reply"]

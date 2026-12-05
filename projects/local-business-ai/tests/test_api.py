from fastapi.testclient import TestClient

from api import create_app


def test_api_crud_ask_import_and_health(tmp_path):
    client = TestClient(create_app(tmp_path / "api.sqlite3"))
    assert client.get("/api/health").status_code == 200
    faq = client.post("/api/faqs", json={"question": "Do you have parking?", "answer": "Yes, behind the shop."}).json()
    answer = client.post("/api/faq/ask", json={"question": "Where can I park?"})
    assert answer.status_code == 200
    assert answer.json()["grounded"] is True
    imported = client.post("/api/faqs/import", files={"file": ("faqs.csv", b"question,answer\nWhat time?,At six\n,invalid\n", "text/csv")})
    assert imported.status_code == 200
    assert imported.json()["imported"] == 1
    assert imported.json()["rejected"]
    assert client.get("/api/faqs/export").headers["content-type"].startswith("text/csv")
    assert client.delete(f"/api/faqs/{faq['id']}").status_code == 204


def test_api_review_reply_appointment_reminder_and_static(tmp_path):
    client = TestClient(create_app(tmp_path / "api.sqlite3"))
    review = client.post("/api/reviews", json={"author": "A", "rating": 2, "body": "The wait was too long."}).json()
    reply = client.post(f"/api/reviews/{review['id']}/reply", json={"tone": "apology"})
    assert reply.status_code == 200
    assert reply.json()["reply"]
    customer = client.post("/api/customers", json={"name": "Pat", "email": "pat@example.com"}).json()
    appointment = client.post("/api/appointments", json={"customer_id": customer["id"], "service": "Visit", "starts_at": "2099-01-02T10:00", "duration": 30, "price": 20}).json()
    reminder = client.post(f"/api/appointments/{appointment['id']}/reminder").json()
    assert reminder["reminder_status"] == "ready"
    assert "Pat" in reminder["message"]
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200

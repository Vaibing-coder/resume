from datetime import datetime, timedelta

from agent import BusinessAgent, OllamaClient


def test_faq_answer_has_citations_and_no_evidence_is_honest(database):
    faq = database.create_faq({"question": "Do you offer vegan milk?", "answer": "Yes, oat and soy are available.", "category": "Menu"})
    agent = BusinessAgent(database, ollama=None)
    answer = agent.answer_faq("Which vegan milk do you have?")
    assert answer["grounded"] is True
    assert answer["citations"]
    assert "oat" in answer["answer"].lower()

    unknown = agent.answer_faq("Can you repair bicycles?")
    assert unknown["grounded"] is False
    assert "information" in unknown["answer"].lower()


def test_review_tones_and_classification_persist(database):
    review = database.create_review({"author": "Lee", "rating": 5, "body": "The team was kind and the result was excellent."})
    agent = BusinessAgent(database)
    assert agent.classify_review_tone(review["body"], review["rating"]) == "gratitude"
    for tone in ("gratitude", "apology", "neutral"):
        result = agent.generate_review_reply(review["id"], tone)
        assert result["tone"] == tone
        assert result["reply"]
    assert database.get_review(review["id"])["generated_reply"]


def test_reminder_is_personalized_and_marks_ready(database):
    customer = database.create_customer({"name": "Jordan", "phone": "555"})
    appointment = database.create_appointment({
        "customer_id": customer["id"], "service": "Color consultation",
        "starts_at": (datetime.now() + timedelta(days=2)).isoformat(timespec="minutes"),
        "duration": 30, "status": "scheduled", "price": 50,
    })
    result = BusinessAgent(database).generate_reminder(appointment["id"])
    assert "Jordan" in result["message"]
    assert "Color consultation" in result["message"]
    assert result["reminder_status"] == "ready"


def test_ollama_rejects_remote_and_falls_back(database):
    try:
        OllamaClient("https://example.com")
    except ValueError as exc:
        assert "loopback" in str(exc).lower()
    else:
        raise AssertionError("remote Ollama URL should be rejected")
    assert BusinessAgent(database, OllamaClient("http://127.0.0.1:11434", timeout=0.01)).answer_faq("unknown")["grounded"] is False

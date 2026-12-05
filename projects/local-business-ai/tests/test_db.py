from datetime import datetime, timedelta

from db import BusinessDB


def test_database_persists_settings_and_records(tmp_path):
    path = tmp_path / "persist.sqlite3"
    first = BusinessDB(path)
    first.initialize()
    first.update_settings({"business_name": "North Star Cafe", "category": "Cafe"})
    faq = first.create_faq({"question": "When are you open?", "answer": "Daily 8 to 18", "category": "Hours"})
    customer = first.create_customer({"name": "Ana", "phone": "+1 555 0100", "consent": True})
    first.close()

    second = BusinessDB(path)
    second.initialize()
    assert second.get_settings()["business_name"] == "North Star Cafe"
    assert second.list_faqs()[0]["id"] == faq["id"]
    assert second.list_customers()[0]["id"] == customer["id"]
    second.close()


def test_core_crud_and_analytics(database):
    source = database.create_knowledge({"title": "Services", "content": "Espresso tasting is available on weekdays."})
    assert database.list_knowledge()[0]["id"] == source["id"]
    database.delete_knowledge(source["id"])
    assert database.list_knowledge() == []

    review = database.create_review({"author": "Mika", "rating": 5, "body": "Wonderful service"})
    updated = database.update_review(review["id"], {"detected_tone": "gratitude", "generated_reply": "Thank you!"})
    assert updated["generated_reply"] == "Thank you!"
    database.delete_review(review["id"])
    assert database.list_reviews() == []

    customer = database.create_customer({"name": "Sam", "email": "sam@example.com"})
    appointment = database.create_appointment({
        "customer_id": customer["id"],
        "service": "Consultation",
        "starts_at": (datetime.now() + timedelta(days=1)).isoformat(timespec="minutes"),
        "duration": 45,
        "status": "scheduled",
        "price": 80,
    })
    assert database.get_appointment(appointment["id"])["service"] == "Consultation"
    summary = database.analytics_summary()
    assert summary["appointments"]["total"] == 1
    assert summary["appointments"]["estimated_revenue"] == 80

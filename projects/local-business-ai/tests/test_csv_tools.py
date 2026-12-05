from csv_tools import parse_csv_rows


def test_mixed_faq_rows_preserve_valid_row():
    raw = b"question,answer,category\nHow late?,Until 6pm,Hours\n,Missing question,Hours\n"
    valid, rejected = parse_csv_rows("faqs", raw)
    assert len(valid) == 1
    assert valid[0]["question"] == "How late?"
    assert len(rejected) == 1
    assert "question" in rejected[0]["errors"]


def test_csv_rejects_bad_dates_and_numbers():
    raw = b"name,service,starts_at,duration,price\nA,Hair,not-a-date,abc,wat\n"
    valid, rejected = parse_csv_rows("appointments", raw)
    assert valid == []
    assert len(rejected) == 1
    assert len(rejected[0]["errors"]) >= 3


def test_csv_requires_header_and_utf8():
    valid, rejected = parse_csv_rows("reviews", b"author\nA\n")
    assert valid == []
    assert rejected[0]["row"] == 1
    valid, rejected = parse_csv_rows("reviews", b"\xff")
    assert valid == []
    assert rejected[0]["row"] == 0

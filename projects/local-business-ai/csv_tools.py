import csv
import io
from datetime import datetime

ALIASES = {
    "knowledge": {"title": "title", "name": "title", "content": "content", "text": "content", "source_type": "source_type"},
    "faqs": {"question": "question", "q": "question", "answer": "answer", "a": "answer", "category": "category", "active": "active"},
    "customers": {"name": "name", "customer": "name", "phone": "phone", "email": "email", "notes": "notes", "consent": "consent"},
    "appointments": {"customer_id": "customer_id", "customer": "customer_name", "customer_name": "customer_name", "service": "service", "starts_at": "starts_at", "date": "starts_at", "duration": "duration", "price": "price", "status": "status", "notes": "notes"},
    "reviews": {"author": "author", "name": "author", "rating": "rating", "body": "body", "review": "body", "reply_tone": "reply_tone"},
}
REQUIRED = {
    "knowledge": ("title", "content"), "faqs": ("question", "answer"),
    "customers": ("name",), "appointments": ("service", "starts_at"), "reviews": ("body",),
}


def _boolean(value):
    if value is None or value == "":
        return True
    lowered = str(value).strip().lower()
    if lowered in {"1", "true", "yes", "y", "да"}:
        return True
    if lowered in {"0", "false", "no", "n", "нет"}:
        return False
    raise ValueError("must be a boolean")


def parse_csv_rows(entity: str, raw: bytes, max_rows: int = 2000):
    if entity not in ALIASES:
        raise ValueError(f"unsupported CSV entity: {entity}")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return [], [{"row": 0, "errors": ["file must be UTF-8"]}]
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not any(field for field in reader.fieldnames):
        return [], [{"row": 1, "errors": ["CSV header is required"]}]
    normalized_headers = {str(h).strip().lower(): h for h in reader.fieldnames if h}
    mapped = {canonical: normalized_headers[alias] for alias, canonical in ALIASES[entity].items() if alias in normalized_headers}
    missing = [field for field in REQUIRED[entity] if field not in mapped]
    if missing:
        return [], [{"row": 1, "errors": [f"missing required column: {field}" for field in missing]}]

    valid, rejected = [], []
    for row_number, raw_row in enumerate(reader, 2):
        if row_number > max_rows + 1:
            rejected.append({"row": row_number, "errors": [f"maximum of {max_rows} rows exceeded"]})
            continue
        row = {canonical: (raw_row.get(source) or "").strip() for canonical, source in mapped.items()}
        errors = []
        for field in REQUIRED[entity]:
            if not row.get(field, "").strip():
                errors.append(field)
        for field in ("starts_at",):
            if row.get(field):
                try:
                    datetime.fromisoformat(row[field].replace("Z", "+00:00"))
                except ValueError:
                    errors.append(f"{field} must be ISO 8601")
        for field in ("rating", "duration"):
            if row.get(field):
                try:
                    row[field] = int(row[field])
                    if row[field] < 0:
                        raise ValueError
                except ValueError:
                    errors.append(f"{field} must be a non-negative integer")
        if row.get("price"):
            try:
                row["price"] = float(row["price"])
                if row["price"] < 0:
                    raise ValueError
            except ValueError:
                errors.append("price must be a non-negative number")
        for field in ("active", "consent"):
            if field in row and row[field]:
                try:
                    row[field] = _boolean(row[field])
                except ValueError as exc:
                    errors.append(f"{field} {exc}")
        if errors:
            rejected.append({"row": row_number, "data": row, "errors": errors})
        else:
            valid.append(row)
    return valid, rejected


def csv_bytes(rows, headers):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")

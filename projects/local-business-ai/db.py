from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from csv_tools import csv_bytes, parse_csv_rows

NOW = lambda: datetime.now().isoformat(timespec="seconds")


class BusinessDB:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")

    def initialize(self):
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK(id=1), business_name TEXT NOT NULL, category TEXT NOT NULL, timezone TEXT NOT NULL DEFAULT 'local', address TEXT DEFAULT '', contact TEXT DEFAULT '', ollama_url TEXT DEFAULT 'http://127.0.0.1:11434', ollama_model TEXT DEFAULT 'llama3.2:3b', updated_at TEXT NOT NULL);
        INSERT OR IGNORE INTO settings(id,business_name,category,timezone,address,contact,updated_at) VALUES(1,'Your Business','Local business','local','','',datetime('now'));
        CREATE TABLE IF NOT EXISTS knowledge_sources (id INTEGER PRIMARY KEY, title TEXT NOT NULL, source_type TEXT NOT NULL DEFAULT 'text', content TEXT NOT NULL, content_hash TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS knowledge_chunks (id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES knowledge_sources(id) ON DELETE CASCADE, chunk_index INTEGER NOT NULL, text TEXT NOT NULL, UNIQUE(source_id,chunk_index));
        CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(text, content='');
        CREATE TABLE IF NOT EXISTS faqs (id INTEGER PRIMARY KEY, question TEXT NOT NULL, answer TEXT NOT NULL, category TEXT DEFAULT '', active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE VIRTUAL TABLE IF NOT EXISTS faq_fts USING fts5(question, answer, content='');
        CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT DEFAULT '', email TEXT DEFAULT '', notes TEXT DEFAULT '', consent INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS appointments (id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL, customer_name TEXT DEFAULT '', service TEXT NOT NULL, starts_at TEXT NOT NULL, duration INTEGER NOT NULL DEFAULT 30, status TEXT NOT NULL DEFAULT 'scheduled', price REAL NOT NULL DEFAULT 0, notes TEXT DEFAULT '', reminder_status TEXT NOT NULL DEFAULT 'pending', reminder_text TEXT DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS appointments_starts_idx ON appointments(starts_at);
        CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY, author TEXT DEFAULT '', rating INTEGER NOT NULL, body TEXT NOT NULL, detected_tone TEXT DEFAULT '', reply_tone TEXT DEFAULT '', generated_reply TEXT DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS activity_events (id INTEGER PRIMARY KEY, event_type TEXT NOT NULL, metadata TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
        """)
        self.conn.commit()

    def close(self):
        self.conn.close()

    def _row(self, query, params=()):
        row = self.conn.execute(query, params).fetchone()
        return dict(row) if row else None

    def _rows(self, query, params=()):
        return [dict(row) for row in self.conn.execute(query, params).fetchall()]

    def get_settings(self):
        return self._row("SELECT * FROM settings WHERE id=1")

    def update_settings(self, data):
        allowed = {k: data[k] for k in ("business_name", "category", "timezone", "address", "contact", "ollama_url", "ollama_model") if k in data}
        if not allowed:
            return self.get_settings()
        sets = ", ".join(f"{key}=?" for key in allowed)
        self.conn.execute(f"UPDATE settings SET {sets},updated_at=? WHERE id=1", (*allowed.values(), NOW()))
        self.conn.commit()
        return self.get_settings()

    def create_knowledge(self, data):
        title, content = str(data.get("title", "")).strip(), str(data.get("content", "")).strip()
        if not title or not content:
            raise ValueError("title and content are required")
        now, digest = NOW(), hashlib.sha256(content.encode()).hexdigest()
        cur = self.conn.execute("INSERT INTO knowledge_sources(title,source_type,content,content_hash,created_at,updated_at) VALUES(?,?,?,?,?,?)", (title, data.get("source_type", "text"), content, digest, now, now))
        source_id = cur.lastrowid
        chunks = [content[i:i + 900] for i in range(0, len(content), 900)] or [content]
        for index, chunk in enumerate(chunks):
            c = self.conn.execute("INSERT INTO knowledge_chunks(source_id,chunk_index,text) VALUES(?,?,?)", (source_id, index, chunk))
            self.conn.execute("INSERT INTO knowledge_fts(rowid,text) VALUES(?,?)", (c.lastrowid, chunk))
        self.conn.commit()
        return self.get_knowledge(source_id)

    def get_knowledge(self, item_id):
        return self._row("SELECT * FROM knowledge_sources WHERE id=?", (item_id,))

    def list_knowledge(self):
        return self._rows("SELECT * FROM knowledge_sources ORDER BY updated_at DESC")

    def delete_knowledge(self, item_id):
        cur = self.conn.execute("DELETE FROM knowledge_sources WHERE id=?", (item_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def search_knowledge(self, query):
        terms = self._search_terms(query)
        if not terms:
            return []
        candidates = self._rows("SELECT s.id source_id,s.title,c.text FROM knowledge_chunks c JOIN knowledge_sources s ON s.id=c.source_id")
        scored = []
        for item in candidates:
            score = sum(term in item["text"].lower() for term in terms)
            if score: scored.append((score, item))
        scored.sort(key=lambda pair: -pair[0])
        return [item for _, item in scored[:8]]

    def create_faq(self, data):
        question, answer = str(data.get("question", "")).strip(), str(data.get("answer", "")).strip()
        if not question or not answer:
            raise ValueError("question and answer are required")
        now = NOW()
        cur = self.conn.execute("INSERT INTO faqs(question,answer,category,active,created_at,updated_at) VALUES(?,?,?,?,?,?)", (question, answer, data.get("category", ""), int(data.get("active", True)), now, now))
        self.conn.execute("INSERT INTO faq_fts(rowid,question,answer) VALUES(?,?,?)", (cur.lastrowid, question, answer))
        self.conn.commit()
        return self.get_faq(cur.lastrowid)

    def get_faq(self, item_id): return self._row("SELECT * FROM faqs WHERE id=?", (item_id,))
    def list_faqs(self, active_only=False): return self._rows("SELECT * FROM faqs WHERE active=1 ORDER BY updated_at DESC" if active_only else "SELECT * FROM faqs ORDER BY updated_at DESC")

    def update_faq(self, item_id, data):
        allowed = {k: data[k] for k in ("question", "answer", "category", "active") if k in data}
        if not allowed: return self.get_faq(item_id)
        sets = ", ".join(f"{key}=?" for key in allowed)
        self.conn.execute(f"UPDATE faqs SET {sets},updated_at=? WHERE id=?", (*allowed.values(), NOW(), item_id))
        faq = self.get_faq(item_id)
        self.conn.commit()
        return faq

    def delete_faq(self, item_id):
        cur = self.conn.execute("DELETE FROM faqs WHERE id=?", (item_id,)); self.conn.commit(); return cur.rowcount > 0

    @staticmethod
    def _search_terms(query):
        import re
        stop = {"the", "and", "are", "what", "where", "which", "how", "can", "you", "do", "have", "is", "your", "for", "a", "an", "to", "of", "i"}
        return {word[:5] for word in re.findall(r"[\w]+", query.lower()) if len(word) > 2 and word not in stop}

    def search_faqs(self, query):
        terms = self._search_terms(query)
        if not terms: return []
        candidates = self._rows("SELECT * FROM faqs WHERE active=1")
        scored = []
        for item in candidates:
            haystack = f"{item['question']} {item['answer']}".lower()
            score = sum(term in haystack for term in terms)
            if score: scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], pair[1]['updated_at']))
        return [item for _, item in scored[:8]]

    def create_customer(self, data):
        now = NOW(); cur = self.conn.execute("INSERT INTO customers(name,phone,email,notes,consent,created_at,updated_at) VALUES(?,?,?,?,?,?,?)", (str(data.get("name", "")).strip(), data.get("phone", ""), data.get("email", ""), data.get("notes", ""), int(data.get("consent", False)), now, now)); self.conn.commit(); return self.get_customer(cur.lastrowid)
    def get_customer(self, item_id): return self._row("SELECT * FROM customers WHERE id=?", (item_id,))
    def list_customers(self): return self._rows("SELECT * FROM customers ORDER BY name")

    def update_customer(self, item_id, data):
        allowed = {k: data[k] for k in ("name", "phone", "email", "notes", "consent") if k in data};
        if allowed:
            self.conn.execute(f"UPDATE customers SET {', '.join(k+'=?' for k in allowed)},updated_at=? WHERE id=?", (*allowed.values(), NOW(), item_id)); self.conn.commit()
        return self.get_customer(item_id)
    def delete_customer(self, item_id):
        cur = self.conn.execute("DELETE FROM customers WHERE id=?", (item_id,)); self.conn.commit(); return cur.rowcount > 0

    def create_appointment(self, data):
        customer_id = data.get("customer_id")
        customer_name = data.get("customer_name", "")
        if customer_id and not customer_name:
            customer = self.get_customer(customer_id); customer_name = customer["name"] if customer else ""
        now = NOW(); cur = self.conn.execute("INSERT INTO appointments(customer_id,customer_name,service,starts_at,duration,status,price,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)", (customer_id, customer_name, data.get("service", ""), data.get("starts_at", ""), int(data.get("duration", 30)), data.get("status", "scheduled"), float(data.get("price", 0)), data.get("notes", ""), now, now)); self.conn.commit(); return self.get_appointment(cur.lastrowid)
    def get_appointment(self, item_id): return self._row("SELECT * FROM appointments WHERE id=?", (item_id,))
    def list_appointments(self, upcoming=False):
        query = "SELECT a.*,COALESCE(c.name,a.customer_name,'') AS display_customer FROM appointments a LEFT JOIN customers c ON c.id=a.customer_id"
        if upcoming: query += " WHERE datetime(a.starts_at) >= datetime('now') AND a.status NOT IN ('cancelled','completed')"
        return self._rows(query + " ORDER BY datetime(a.starts_at)")
    def update_appointment(self, item_id, data):
        allowed = {k: data[k] for k in ("customer_id", "service", "starts_at", "duration", "status", "price", "notes", "reminder_status", "reminder_text") if k in data}
        if allowed:
            self.conn.execute(f"UPDATE appointments SET {', '.join(k+'=?' for k in allowed)},updated_at=? WHERE id=?", (*allowed.values(), NOW(), item_id)); self.conn.commit()
        return self.get_appointment(item_id)
    def delete_appointment(self, item_id):
        cur = self.conn.execute("DELETE FROM appointments WHERE id=?", (item_id,)); self.conn.commit(); return cur.rowcount > 0

    def create_review(self, data):
        rating = int(data.get("rating", 5));
        if rating < 1 or rating > 5: raise ValueError("rating must be between 1 and 5")
        now = NOW(); cur = self.conn.execute("INSERT INTO reviews(author,rating,body,detected_tone,reply_tone,generated_reply,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)", (data.get("author", ""), rating, data.get("body", ""), data.get("detected_tone", ""), data.get("reply_tone", ""), data.get("generated_reply", ""), now, now)); self.conn.commit(); return self.get_review(cur.lastrowid)
    def get_review(self, item_id): return self._row("SELECT * FROM reviews WHERE id=?", (item_id,))
    def list_reviews(self): return self._rows("SELECT * FROM reviews ORDER BY created_at DESC")
    def update_review(self, item_id, data):
        allowed = {k: data[k] for k in ("author", "rating", "body", "detected_tone", "reply_tone", "generated_reply") if k in data}
        if allowed:
            self.conn.execute(f"UPDATE reviews SET {', '.join(k+'=?' for k in allowed)},updated_at=? WHERE id=?", (*allowed.values(), NOW(), item_id)); self.conn.commit()
        return self.get_review(item_id)
    def delete_review(self, item_id):
        cur = self.conn.execute("DELETE FROM reviews WHERE id=?", (item_id,)); self.conn.commit(); return cur.rowcount > 0

    def log_event(self, event_type, metadata=None):
        self.conn.execute("INSERT INTO activity_events(event_type,metadata,created_at) VALUES(?,?,?)", (event_type, json.dumps(metadata or {}), NOW())); self.conn.commit()

    def analytics_summary(self):
        appointments = self._row("SELECT COUNT(*) total,COALESCE(SUM(price),0) estimated_revenue FROM appointments")
        by_status = self._rows("SELECT status,COUNT(*) count FROM appointments GROUP BY status ORDER BY count DESC")
        tones = self._rows("SELECT COALESCE(detected_tone,'unknown') tone,COUNT(*) count FROM reviews GROUP BY detected_tone")
        faq_queries = self._row("SELECT COUNT(*) count FROM activity_events WHERE event_type='faq_query'")
        return {"appointments": {**appointments, "estimated_revenue": float(appointments["estimated_revenue"])}, "appointments_by_status": by_status, "review_tones": tones, "faq_queries": faq_queries["count"], "knowledge_sources": self._row("SELECT COUNT(*) count FROM knowledge_sources")["count"], "faqs": self._row("SELECT COUNT(*) count FROM faqs WHERE active=1")["count"], "customers": self._row("SELECT COUNT(*) count FROM customers")["count"], "reviews": self._row("SELECT COUNT(*) count FROM reviews")["count"]}

    def import_csv(self, entity, raw):
        valid, rejected = parse_csv_rows(entity, raw)
        imported = 0
        for row in valid:
            try:
                if entity == "knowledge": self.create_knowledge(row)
                elif entity == "faqs": self.create_faq(row)
                elif entity == "customers": self.create_customer(row)
                elif entity == "appointments": self.create_appointment(row)
                elif entity == "reviews": self.create_review(row)
                imported += 1
            except (ValueError, sqlite3.Error) as exc:
                rejected.append({"row": "import", "errors": [str(exc)]})
        return {"imported": imported, "rejected": rejected}

    def export_csv(self, entity):
        configs = {
            "knowledge": (self.list_knowledge(), ["title", "source_type", "content"]),
            "faqs": (self.list_faqs(), ["question", "answer", "category", "active"]),
            "customers": (self.list_customers(), ["name", "phone", "email", "notes", "consent"]),
            "appointments": (self.list_appointments(), ["customer_name", "service", "starts_at", "duration", "status", "price", "notes"]),
            "reviews": (self.list_reviews(), ["author", "rating", "body", "detected_tone", "reply_tone", "generated_reply"]),
        }
        if entity not in configs: raise ValueError(f"unsupported CSV entity: {entity}")
        rows, headers = configs[entity]
        return csv_bytes(rows, headers)

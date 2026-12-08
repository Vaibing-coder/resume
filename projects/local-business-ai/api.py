from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent import BusinessAgent, OllamaClient
from db import BusinessDB


class FAQAsk(BaseModel): question: str = Field(min_length=1)
class ReplyRequest(BaseModel): tone: str | None = None


def create_app(db_path: str | Path | None = None) -> FastAPI:
    app = FastAPI(title="Local Business AI", version="1.0.0")
    path = Path(db_path or os.getenv("BUSINESS_DB", Path(__file__).parent / "data" / "business.sqlite3"))
    db = BusinessDB(path); db.initialize()
    app.state.db = db
    app.state.agent = BusinessAgent(db, _ollama_from_settings(db))

    def list_route(entity, getter):
        return getter()

    @app.get("/api/health")
    def health():
        ollama = app.state.agent.ollama
        return {"status": "ok", "database": "ready", "ollama": bool(ollama), "business_name": db.get_settings()["business_name"]}

    @app.get("/api/settings")
    def settings(): return db.get_settings()
    @app.patch("/api/settings")
    def update_settings(payload: dict[str, Any]):
        try:
            if "ollama_url" in payload: OllamaClient(payload["ollama_url"])
            result = db.update_settings(payload); app.state.agent.ollama = _ollama_from_settings(db); return result
        except ValueError as exc: raise HTTPException(400, str(exc))

    @app.get("/api/knowledge")
    def knowledge(): return db.list_knowledge()
    @app.post("/api/knowledge")
    def add_knowledge(payload: dict[str, Any]): return _create(lambda: db.create_knowledge(payload))
    @app.delete("/api/knowledge/{item_id}", status_code=204)
    def remove_knowledge(item_id: int): return _delete(lambda: db.delete_knowledge(item_id))
    @app.post("/api/knowledge/import")
    async def import_knowledge(file: UploadFile = File(...)): return db.import_csv("knowledge", await file.read())
    @app.get("/api/knowledge/export")
    def export_knowledge(): return _csv_response(db.export_csv("knowledge"), "knowledge.csv")

    @app.get("/api/faqs")
    def faqs(): return db.list_faqs()
    @app.post("/api/faqs")
    def add_faq(payload: dict[str, Any]): return _create(lambda: db.create_faq(payload))
    @app.patch("/api/faqs/{item_id}")
    def edit_faq(item_id: int, payload: dict[str, Any]): return _update(lambda: db.update_faq(item_id, payload))
    @app.delete("/api/faqs/{item_id}", status_code=204)
    def remove_faq(item_id: int): return _delete(lambda: db.delete_faq(item_id))
    @app.post("/api/faqs/import")
    async def import_faqs(file: UploadFile = File(...)): return db.import_csv("faqs", await file.read())
    @app.get("/api/faqs/export")
    def export_faqs(): return _csv_response(db.export_csv("faqs"), "faqs.csv")
    @app.post("/api/faq/ask")
    def ask_faq(payload: FAQAsk): return app.state.agent.answer_faq(payload.question)

    @app.get("/api/reviews")
    def reviews(): return db.list_reviews()
    @app.post("/api/reviews")
    def add_review(payload: dict[str, Any]): return _create(lambda: db.create_review(payload))
    @app.patch("/api/reviews/{item_id}")
    def edit_review(item_id: int, payload: dict[str, Any]): return _update(lambda: db.update_review(item_id, payload))
    @app.delete("/api/reviews/{item_id}", status_code=204)
    def remove_review(item_id: int): return _delete(lambda: db.delete_review(item_id))
    @app.post("/api/reviews/import")
    async def import_reviews(file: UploadFile = File(...)): return db.import_csv("reviews", await file.read())
    @app.get("/api/reviews/export")
    def export_reviews(): return _csv_response(db.export_csv("reviews"), "reviews.csv")
    @app.post("/api/reviews/{item_id}/reply")
    def reply_review(item_id: int, payload: ReplyRequest): return _call(lambda: app.state.agent.generate_review_reply(item_id, payload.tone))

    @app.get("/api/customers")
    def customers(): return db.list_customers()
    @app.post("/api/customers")
    def add_customer(payload: dict[str, Any]): return _create(lambda: db.create_customer(payload))
    @app.patch("/api/customers/{item_id}")
    def edit_customer(item_id: int, payload: dict[str, Any]): return _update(lambda: db.update_customer(item_id, payload))
    @app.delete("/api/customers/{item_id}", status_code=204)
    def remove_customer(item_id: int): return _delete(lambda: db.delete_customer(item_id))
    @app.post("/api/customers/import")
    async def import_customers(file: UploadFile = File(...)): return db.import_csv("customers", await file.read())
    @app.get("/api/customers/export")
    def export_customers(): return _csv_response(db.export_csv("customers"), "customers.csv")

    @app.get("/api/appointments")
    def appointments(upcoming: bool = False): return db.list_appointments(upcoming)
    @app.post("/api/appointments")
    def add_appointment(payload: dict[str, Any]): return _create(lambda: db.create_appointment(payload))
    @app.patch("/api/appointments/{item_id}")
    def edit_appointment(item_id: int, payload: dict[str, Any]): return _update(lambda: db.update_appointment(item_id, payload))
    @app.delete("/api/appointments/{item_id}", status_code=204)
    def remove_appointment(item_id: int): return _delete(lambda: db.delete_appointment(item_id))
    @app.post("/api/appointments/import")
    async def import_appointments(file: UploadFile = File(...)): return db.import_csv("appointments", await file.read())
    @app.get("/api/appointments/export")
    def export_appointments(): return _csv_response(db.export_csv("appointments"), "appointments.csv")
    @app.post("/api/appointments/{item_id}/reminder")
    def reminder(item_id: int): return _call(lambda: app.state.agent.generate_reminder(item_id))

    @app.get("/api/analytics/summary")
    def analytics(): return db.analytics_summary()

    ui_dir = Path(__file__).parent / "ui"
    app.mount("/static", StaticFiles(directory=ui_dir), name="static")
    @app.get("/")
    def index(): return FileResponse(ui_dir / "index.html")
    return app


def _ollama_from_settings(db):
    if os.getenv("DISABLE_OLLAMA", "").lower() in {"1", "true", "yes"}: return None
    try: return OllamaClient(db.get_settings().get("ollama_url"), db.get_settings().get("ollama_model"))
    except ValueError: return None

def _call(fn):
    try: return fn()
    except ValueError as exc: raise HTTPException(404, str(exc))

def _create(fn):
    try: return fn()
    except (ValueError, TypeError) as exc: raise HTTPException(400, str(exc))

def _update(fn):
    result = _call(fn)
    if result is None: raise HTTPException(404, "record not found")
    return result

def _delete(fn):
    if not fn(): raise HTTPException(404, "record not found")
    return Response(status_code=204)

def _csv_response(data, filename):
    return Response(data, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{filename}"'})

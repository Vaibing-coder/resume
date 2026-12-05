import os
import socket
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from answer_engine import OllamaClient, build_deterministic_answer, is_loopback_url
from api_models import AskRequest
from config import DB_PATH, OLLAMA_MODEL, OLLAMA_URL
from database import KnowledgeStore
from text_processing import MAX_FILE_SIZE_BYTES, SUPPORTED_EXTENSIONS, normalize_query

BASE_DIR = Path(__file__).resolve().parent
STORE = KnowledgeStore(DB_PATH)
STORE.initialize()
app = FastAPI(title="Local Knowledge Base")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


def ollama_enabled() -> bool:
    return os.getenv("OLLAMA_ENABLED", "0").lower() in {"1", "true", "yes"}


def ollama_reachable() -> bool:
    if not ollama_enabled() or not is_loopback_url(OLLAMA_URL):
        return False
    try:
        host = OLLAMA_URL.replace("http://", "").replace("https://", "").split("/", 1)[0].split(":")
        with socket.create_connection((host[0], int(host[1]) if len(host) > 1 else 80), timeout=0.15):
            return True
    except (OSError, ValueError):
        return False


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "storage": "sqlite", "ollama": {"enabled": ollama_enabled(), "reachable": ollama_reachable(), "model": OLLAMA_MODEL}}


@app.get("/api/documents")
def documents():
    return {"documents": STORE.list_documents()}


@app.post("/api/documents")
async def upload_documents(files: list[UploadFile] = File(...)):
    uploaded, errors = [], []
    for file in files:
        filename = Path(file.filename or "").name
        extension = Path(filename).suffix.lower()
        try:
            if not filename or extension not in SUPPORTED_EXTENSIONS:
                raise ValueError("Unsupported file type")
            raw = await file.read(MAX_FILE_SIZE_BYTES + 1)
            if len(raw) > MAX_FILE_SIZE_BYTES:
                raise ValueError("File exceeds the 5 MB limit")
            content = raw.decode("utf-8")
            uploaded.append(STORE.upsert_document(filename, content, len(raw)))
        except (UnicodeDecodeError, ValueError) as exc:
            errors.append({"filename": filename or "unnamed", "error": str(exc)})
        finally:
            await file.close()
    return {"uploaded": uploaded, "errors": errors}


@app.delete("/api/documents/{document_id}", status_code=204)
def delete_document(document_id: int):
    if not STORE.delete_document(document_id):
        raise HTTPException(status_code=404, detail="Document not found")


@app.get("/api/search")
def search(q: str = "", limit: int = 8):
    return {"query": normalize_query(q), "results": STORE.search(q, limit)}


@app.post("/api/ask")
def ask(payload: AskRequest):
    question = normalize_query(payload.question)
    if not question:
        raise HTTPException(status_code=422, detail="Question must not be empty")
    results = STORE.search(question, 8)
    if not results:
        terms = [term for term in question.split() if len(term) > 2]
        seen = set()
        for term in terms:
            for result in STORE.search(term, 8):
                if result["chunk_id"] not in seen:
                    results.append(result)
                    seen.add(result["chunk_id"])
                if len(results) >= 8:
                    break
            if len(results) >= 8:
                break
    answer = build_deterministic_answer(question, results)
    if payload.use_ollama and ollama_enabled() and results:
        generated = OllamaClient(OLLAMA_URL, OLLAMA_MODEL).answer(question, results)
        if generated:
            answer = {"text": generated, "mode": "ollama", "citations": answer["citations"]}
    return {"question": question, "answer": answer, "results": results}


if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)

"""FastAPI service for local tiny-model generation."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from generate import generate_text, load_model
from generate import DEFAULT_CHECKPOINT, DEFAULT_TOKENIZER

ROOT = Path(__file__).resolve().parent
INDEX = ROOT / "web" / "index.html"


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    max_new_tokens: int = Field(default=80, ge=1, le=500)
    temperature: float = Field(default=0.8, gt=0.0, le=5.0)
    top_k: Optional[int] = Field(default=20, ge=1, le=512)


app = FastAPI(title="Tiny CPU Language Model")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(INDEX)


@app.post("/generate")
def generate(request: GenerateRequest) -> dict[str, str]:
    try:
        model, tokenizer, _ = load_model(DEFAULT_CHECKPOINT, DEFAULT_TOKENIZER)
        return {"text": generate_text(model, tokenizer, request.prompt, request.max_new_tokens, request.temperature, request.top_k)}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (OSError, KeyError, RuntimeError, TypeError) as exc:
        raise HTTPException(status_code=503, detail=f"Unable to load or run checkpoint: {exc}") from exc

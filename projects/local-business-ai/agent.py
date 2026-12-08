from __future__ import annotations

import ipaddress
import json
import os
import socket
import urllib.error
import urllib.request
from urllib.parse import urlparse

from db import BusinessDB


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirects are disabled", headers, None)


class OllamaClient:
    def __init__(self, base_url: str | None = None, model: str | None = None, timeout: float = 8):
        self.base_url = (base_url or os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3.2:3b")
        self.timeout = timeout
        parsed = urlparse(self.base_url)
        if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password or parsed.path not in {"", "/"}:
            raise ValueError("Ollama URL must be a credential-free HTTP loopback URL")
        host = parsed.hostname
        if not host or host.lower() in {"localhost", "localhost.localdomain"}:
            return
        try:
            addresses = {info[4][0] for info in socket.getaddrinfo(host, parsed.port or 80, type=socket.SOCK_STREAM)}
            if not addresses or any(not ipaddress.ip_address(address).is_loopback for address in addresses):
                raise ValueError("Ollama URL must point to loopback")
        except socket.gaierror as exc:
            raise ValueError("Ollama URL host cannot be resolved") from exc

    def answer(self, prompt: str, context: list[dict]) -> str | None:
        payload = json.dumps({"model": self.model, "stream": False, "prompt": prompt}).encode()
        request = urllib.request.Request(self.base_url + "/api/generate", data=payload, headers={"Content-Type": "application/json"}, method="POST")
        opener = urllib.request.build_opener(_RejectRedirects())
        try:
            with opener.open(request, timeout=self.timeout) as response:
                if response.geturl().rstrip("/") != self.base_url.rstrip("/") and "/api/generate" not in response.geturl():
                    return None
                data = json.loads(response.read().decode("utf-8"))
                text = data.get("response")
                return text.strip() if isinstance(text, str) and text.strip() else None
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError, OSError):
            return None


class BusinessAgent:
    def __init__(self, db: BusinessDB, ollama: OllamaClient | None = None):
        self.db = db
        self.ollama = ollama

    def answer_faq(self, question: str):
        question = question.strip()
        matches = self.db.search_faqs(question)
        citations = [{"type": "faq", "id": item["id"], "title": item["question"]} for item in matches[:3]]
        evidence = [item["answer"] for item in matches[:3]]
        for item in self.db.search_knowledge(question)[:3]:
            citations.append({"type": "knowledge", "id": item["source_id"], "title": item["title"]})
            evidence.append(item["text"])
        self.db.log_event("faq_query", {"question": question, "grounded": bool(evidence)})
        if not evidence:
            return {"answer": "I need more business information to answer that accurately.", "grounded": False, "citations": []}
        deterministic = " ".join(evidence[:2])
        answer = deterministic
        if self.ollama:
            generated = self.ollama.answer(f"Answer only from these business sources:\n{deterministic}\nQuestion: {question}", citations)
            if generated: answer = generated
        return {"answer": answer, "grounded": True, "citations": citations}

    @staticmethod
    def classify_review_tone(body: str, rating: int) -> str:
        lowered = body.lower()
        negative = {"bad", "poor", "late", "slow", "awful", "worst", "disappointed", "проблем", "плохо"}
        if rating <= 2 or any(word in lowered for word in negative): return "apology"
        if rating >= 4 or any(word in lowered for word in {"great", "excellent", "wonderful", "love", "thank", "отлич"}): return "gratitude"
        return "neutral"

    def generate_review_reply(self, review_id: int, tone: str | None = None):
        review = self.db.get_review(review_id)
        if not review: raise ValueError("review not found")
        tone = tone if tone in {"gratitude", "apology", "neutral"} else self.classify_review_tone(review["body"], review["rating"])
        name = review["author"] or "there"
        if tone == "gratitude": reply = f"Thank you, {name}, for sharing your kind feedback. We are glad the experience worked well for you."
        elif tone == "apology": reply = f"We are sorry, {name}, that your experience fell short. Thank you for highlighting this so we can review what happened."
        else: reply = f"Thank you, {name}, for taking the time to share your experience. We appreciate the feedback."
        saved = self.db.update_review(review_id, {"detected_tone": self.classify_review_tone(review["body"], review["rating"]), "reply_tone": tone, "generated_reply": reply})
        return {"reply": reply, "tone": tone, "review": saved}

    def generate_reminder(self, appointment_id: int):
        appointment = self.db.get_appointment(appointment_id)
        if not appointment: raise ValueError("appointment not found")
        customer = self.db.get_customer(appointment["customer_id"]) if appointment["customer_id"] else None
        name = (customer or {}).get("name") or appointment.get("customer_name") or "there"
        message = f"Hi {name}, this is a reminder for your {appointment['service']} appointment on {appointment['starts_at']}. Please reply to the business if you need to make a change."
        saved = self.db.update_appointment(appointment_id, {"reminder_status": "ready", "reminder_text": message})
        return {"message": message, "reminder_status": saved["reminder_status"], "appointment": saved}

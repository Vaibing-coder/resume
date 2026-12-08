import ipaddress
import json
import re
from urllib import error, parse, request

from text_processing import normalize_query


def _citation(result):
    return {"filename": result["filename"], "start_line": result["start_line"], "end_line": result["end_line"], "chunk_id": result.get("chunk_id")}


def build_deterministic_answer(question: str, results: list[dict]) -> dict:
    if not normalize_query(question) or not results:
        return {"text": "No matching local sources were found for this question.", "mode": "local-rules", "citations": []}
    terms = {word.lower() for word in re.findall(r"[\w-]+", question) if len(word) > 2}
    candidates = []
    for result in results:
        sentences = re.split(r"(?<=[.!?])\s+", result["text"].strip())
        scored = sorted(enumerate(sentences), key=lambda item: (-sum(term in item[1].lower() for term in terms), item[0]))
        selected = [sentence for _, sentence in scored if sentence][:2]
        if selected:
            candidates.append(" ".join(selected))
    text = " ".join(candidates[:3]) or results[0]["text"]
    return {"text": text, "mode": "local-rules", "citations": [_citation(result) for result in results[:3]]}


def is_loopback_url(base_url: str) -> bool:
    try:
        parsed = parse.urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password or not parsed.hostname:
            return False
        if parsed.hostname.lower() == "localhost":
            return True
        return ipaddress.ip_address(parsed.hostname).is_loopback
    except (ValueError, UnicodeError):
        return False


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise error.HTTPError(req.full_url, code, "Redirects are disabled", headers, fp)


class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout_seconds: float = 12.0):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._opener = request.build_opener(_NoRedirect)

    def answer(self, question: str, results: list[dict]) -> str | None:
        if not results or not is_loopback_url(self.base_url):
            return None
        excerpts = "\n\n".join(f"[{r['filename']}:{r['start_line']}-{r['end_line']}] {r['text']}" for r in results[:6])
        payload = json.dumps({"model": self.model, "stream": False, "prompt": f"Answer only from the sources below. If they do not contain the answer, say so.\nQuestion: {question}\nSources:\n{excerpts}"}).encode()
        try:
            req = request.Request(f"{self.base_url}/api/generate", data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with self._opener.open(req, timeout=self.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
            value = data.get("response")
            return value.strip() if isinstance(value, str) and value.strip() else None
        except Exception:
            return None

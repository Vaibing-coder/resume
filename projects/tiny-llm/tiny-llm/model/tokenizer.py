"""A deterministic, JSON-serializable character-level tokenizer."""
import json
from pathlib import Path
from typing import Dict, Iterable, List


class CharTokenizer:
    def __init__(self, chars: Iterable[str]):
        alphabet = list(dict.fromkeys(chars))
        if len(alphabet) < 2:
            raise ValueError("The corpus must contain at least two distinct characters")
        if any(not isinstance(ch, str) or len(ch) != 1 for ch in alphabet):
            raise ValueError("Vocabulary entries must be single characters")
        self.itos: List[str] = alphabet
        self.stoi: Dict[str, int] = {ch: i for i, ch in enumerate(alphabet)}

    @classmethod
    def from_text(cls, text: str) -> "CharTokenizer":
        if not text:
            raise ValueError("The corpus must not be empty")
        return cls(text)

    @property
    def vocab_size(self) -> int:
        return len(self.itos)

    def encode(self, text: str) -> List[int]:
        unknown = sorted(set(text) - self.stoi.keys())
        if unknown:
            shown = ", ".join(repr(ch) for ch in unknown[:5])
            raise ValueError(f"Text contains characters absent from vocabulary: {shown}")
        return [self.stoi[ch] for ch in text]

    def decode(self, ids: Iterable[int]) -> str:
        ids = list(ids)
        if any(i < 0 or i >= self.vocab_size for i in ids):
            raise ValueError("Token id outside vocabulary")
        return "".join(self.itos[i] for i in ids)

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({"itos": self.itos}, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "CharTokenizer":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("itos"), list):
            raise ValueError("Invalid tokenizer file")
        return cls(payload["itos"])

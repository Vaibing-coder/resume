from pathlib import Path

import pytest

from model.tokenizer import CharTokenizer


def test_tokenizer_round_trips_and_persists(tmp_path: Path):
    tokenizer = CharTokenizer.from_text("cab cab") if hasattr(CharTokenizer, "from_text") else CharTokenizer("cab ")
    assert tokenizer.decode(tokenizer.encode("cab")) == "cab"
    path = tmp_path / "tokenizer.json"
    tokenizer.save(path)
    loaded = CharTokenizer.load(path)
    assert loaded.decode(loaded.encode("cab")) == "cab"


def test_unknown_character_has_actionable_error():
    tokenizer = CharTokenizer("ab")
    with pytest.raises(ValueError, match="absent from vocabulary"):
        tokenizer.encode("z")


def test_empty_and_invalid_ids_are_rejected():
    with pytest.raises(ValueError, match="at least two"):
        CharTokenizer("")
    tokenizer = CharTokenizer("ab")
    with pytest.raises(ValueError, match="outside vocabulary"):
        tokenizer.decode([2])

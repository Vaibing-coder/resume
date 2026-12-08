from pathlib import Path

from model.config import ModelConfig
from model.tokenizer import CharTokenizer
from model.transformer import TinyTransformer
from train import parse_args

ROOT = Path(__file__).resolve().parents[1]


def test_default_10m_preset_has_expected_parameter_count(monkeypatch):
    monkeypatch.setattr("sys.argv", ["train.py"])
    args = parse_args()
    tokenizer = CharTokenizer.from_text(args.corpus.read_text(encoding="utf-8"))
    config = ModelConfig(vocab_size=tokenizer.vocab_size, block_size=args.block_size, **{
        key: value for key, value in {"d_model": 320, "n_head": 8, "n_layer": 8}.items()
    })
    assert TinyTransformer(config).parameter_count == 9_999_040


def test_default_corpus_contains_russian_and_python_material():
    text = (ROOT / "data" / "corpus.txt").read_text(encoding="utf-8")
    tokenizer = CharTokenizer.from_text(text)
    assert "Русский алфавит" in text
    assert "def " in text
    assert any("а" <= character.lower() <= "я" for character in tokenizer.itos)
    assert tokenizer.vocab_size == 165

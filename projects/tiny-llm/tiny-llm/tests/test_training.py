from pathlib import Path

import pytest
import torch

from model.config import ModelConfig
from model.transformer import TinyTransformer
from train import build_batch, load_checkpoint, parse_args, save_checkpoint


def tiny_model():
    config = ModelConfig(vocab_size=8, block_size=4, d_model=16, n_head=4, n_layer=1, dropout=0.0)
    return config, TinyTransformer(config)


def test_10m_preset_has_requested_shape_and_separate_artifacts(monkeypatch):
    monkeypatch.setattr("sys.argv", ["train.py"])
    args = parse_args()
    assert args.preset == "10m"
    assert args.block_size == 256
    assert args.checkpoint.name == "russian_python_10m.pt"
    assert args.tokenizer.name == "tokenizer_10m.json"


def test_legacy_preset_keeps_old_artifacts(monkeypatch):
    monkeypatch.setattr("sys.argv", ["train.py", "--preset", "legacy"])
    args = parse_args()
    assert args.preset == "legacy"
    assert args.checkpoint.name == "latest.pt"
    assert args.tokenizer.name == "tokenizer.json"


def test_parse_args_accepts_separate_train_and_validation_corpora(monkeypatch, tmp_path: Path):
    train_corpus = tmp_path / "train.txt"
    val_corpus = tmp_path / "val.txt"
    monkeypatch.setattr(
        "sys.argv",
        ["train.py", "--train-corpus", str(train_corpus), "--val-corpus", str(val_corpus)],
    )
    args = parse_args()
    assert args.train_corpus == train_corpus
    assert args.val_corpus == val_corpus


def test_build_batch_aligns_next_character():
    x, y = build_batch(torch.arange(20), batch_size=3, block_size=4)
    assert x.shape == (3, 4)
    assert y.shape == (3, 4)
    assert torch.equal(y[:, :-1], x[:, 1:]) or torch.all((y - x) == 1)


def test_checkpoint_round_trip_restores_step(tmp_path: Path):
    config, model = tiny_model()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    path = tmp_path / "checkpoint.pt"
    vocabulary = list("abcdefgh")
    save_checkpoint(path, model, optimizer, 7, config, tmp_path / "tokenizer.json", vocabulary, 1.25, "sample")
    _, loaded = tiny_model()
    loaded_optimizer = torch.optim.AdamW(loaded.parameters(), lr=1e-3)
    step, payload = load_checkpoint(path, loaded, loaded_optimizer, expected_vocabulary=vocabulary)
    assert step == 7
    assert payload["vocabulary"] == vocabulary
    assert payload["training_loss"] == 1.25
    assert payload["sample"] == "sample"


def test_missing_checkpoint_is_actionable(tmp_path: Path):
    _, model = tiny_model()
    with pytest.raises(FileNotFoundError, match="Run train.py first"):
        load_checkpoint(tmp_path / "missing.pt", model)

"""CPU training entry point for the tiny character language model."""
from __future__ import annotations

import argparse
import json
import math
import random
import time
from pathlib import Path
from typing import Optional

import torch

from model.config import ModelConfig
from model.tokenizer import CharTokenizer
from model.transformer import TinyTransformer

ROOT = Path(__file__).resolve().parent
DEFAULT_CORPUS = ROOT / "data" / "corpus.txt"
DEFAULT_TOKENIZER = ROOT / "checkpoints" / "tokenizer.json"
DEFAULT_CHECKPOINT = ROOT / "checkpoints" / "latest.pt"
TEN_M_TOKENIZER = ROOT / "checkpoints" / "tokenizer_10m.json"
TEN_M_CHECKPOINT = ROOT / "checkpoints" / "russian_python_10m.pt"
PRESETS = {
    "10m": {"block_size": 256, "d_model": 320, "n_head": 8, "n_layer": 8},
    "legacy": {"block_size": 128, "d_model": 128, "n_head": 4, "n_layer": 4},
}


def build_batch(data: torch.Tensor, batch_size: int, block_size: int, device: str | torch.device = "cpu") -> tuple[torch.Tensor, torch.Tensor]:
    if data.ndim != 1 or data.numel() <= block_size:
        raise ValueError("training data must be one-dimensional and longer than block_size")
    starts = torch.randint(0, data.numel() - block_size, (batch_size,))
    x = torch.stack([data[i : i + block_size] for i in starts])
    y = torch.stack([data[i + 1 : i + block_size + 1] for i in starts])
    return x.to(device), y.to(device)


def save_checkpoint(
    path: Path,
    model: TinyTransformer,
    optimizer: torch.optim.Optimizer,
    step: int,
    config: ModelConfig,
    tokenizer_path: Path,
    vocabulary: list[str],
    training_loss: float,
    sample: str,
    validation_loss: float = 0.0,
) -> None:
    training_loss = float(training_loss)
    validation_loss = float(validation_loss)
    if not math.isfinite(training_loss) or not math.isfinite(validation_loss):
        raise ValueError("checkpoint losses must be finite")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    payload = {
        "step": step,
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "config": config.to_dict(),
        "tokenizer_path": str(tokenizer_path),
        "vocabulary": list(vocabulary),
        "training_loss": training_loss,
        "validation_loss": validation_loss,
        "sample": sample,
    }
    torch.save(payload, temporary)
    temporary.replace(path)


def load_checkpoint(
    path: Path,
    model: TinyTransformer,
    optimizer: Optional[torch.optim.Optimizer] = None,
    map_location: str = "cpu",
    expected_vocabulary: Optional[list[str]] = None,
) -> tuple[int, dict]:
    if not path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {path}. Run train.py first.")
    try:
        payload = torch.load(path, map_location=map_location, weights_only=True)
        vocabulary = payload.get("vocabulary")
        if expected_vocabulary is not None and vocabulary != expected_vocabulary:
            raise ValueError("checkpoint vocabulary differs from corpus; use a matching corpus or start a new checkpoint")
        model.load_state_dict(payload["model"])
        if optimizer is not None and payload.get("optimizer") is not None:
            optimizer.load_state_dict(payload["optimizer"])
        return int(payload.get("step", 0)), payload
    except (OSError, KeyError, RuntimeError, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid checkpoint {path}: {exc}") from exc


def evaluate(model: TinyTransformer, data: torch.Tensor, batch_size: int, block_size: int, batches: int, device: str | torch.device = "cpu") -> float:
    if batches < 1:
        raise ValueError("evaluation requires at least one batch")
    was_training = model.training
    model.eval()
    losses = []
    try:
        with torch.no_grad():
            for _ in range(batches):
                x, y = build_batch(data, batch_size, block_size, device)
                _, loss = model(x, y)
                losses.append(float(loss.item()))
    finally:
        model.train(was_training)
    return sum(losses) / len(losses)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preset", choices=tuple(PRESETS), default="10m")
    parser.add_argument("--max-steps", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--block-size", type=int)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--grad-clip", type=float, default=1.0)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--checkpoint-interval", type=int, default=100)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--train-corpus", type=Path)
    parser.add_argument("--val-corpus", type=Path)
    parser.add_argument("--tokenizer", type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--seed", type=int, default=1337)
    args = parser.parse_args()
    preset = PRESETS[args.preset]
    if args.block_size is None:
        args.block_size = preset["block_size"]
    if args.checkpoint is None:
        args.checkpoint = TEN_M_CHECKPOINT if args.preset == "10m" else DEFAULT_CHECKPOINT
    if args.tokenizer is None:
        args.tokenizer = TEN_M_TOKENIZER if args.preset == "10m" else DEFAULT_TOKENIZER
    return args


def main() -> None:
    args = parse_args()
    if min(args.max_steps, args.batch_size, args.block_size, args.eval_interval, args.checkpoint_interval) < 1:
        raise SystemExit("step counts, batch size, block size, and intervals must be positive")
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")
    if (args.train_corpus is None) != (args.val_corpus is None):
        raise SystemExit("--train-corpus and --val-corpus must be provided together")
    if args.train_corpus is None:
        corpus_paths = (args.corpus,)
    else:
        corpus_paths = (args.train_corpus, args.val_corpus)
    try:
        corpus_texts = [path.read_text(encoding="utf-8") for path in corpus_paths]
    except OSError as exc:
        raise SystemExit(f"Cannot read corpus: {exc}") from exc
    if args.train_corpus is None:
        text = corpus_texts[0]
        tokenizer = CharTokenizer.from_text(text)
        encoded = torch.tensor(tokenizer.encode(text), dtype=torch.long)
        split = max(args.block_size + 1, int(encoded.numel() * 0.9))
        split = min(split, encoded.numel() - 1)
        train_data, val_data = encoded[:split], encoded[split:]
        if val_data.numel() <= args.block_size:
            train_data, val_data = encoded, encoded
    else:
        train_text, val_text = corpus_texts
        text = train_text + val_text
        tokenizer = CharTokenizer.from_text(text)
        train_data = torch.tensor(tokenizer.encode(train_text), dtype=torch.long)
        val_data = torch.tensor(tokenizer.encode(val_text), dtype=torch.long)
    if args.resume:
        if not args.checkpoint.exists():
            raise SystemExit(f"Cannot resume: checkpoint not found at {args.checkpoint}")
        try:
            saved_payload = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
        except (OSError, EOFError, RuntimeError, TypeError) as exc:
            raise SystemExit(f"Cannot resume from invalid checkpoint: {exc}") from exc
        if saved_payload.get("vocabulary") != tokenizer.itos:
            raise SystemExit("Cannot resume: checkpoint vocabulary differs from corpus vocabulary; use matching corpus or a new checkpoint")
        if args.tokenizer.exists():
            try:
                existing_tokenizer = CharTokenizer.load(args.tokenizer)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                raise SystemExit(f"Cannot resume: existing tokenizer is invalid: {exc}") from exc
            if existing_tokenizer.itos != tokenizer.itos:
                raise SystemExit("Cannot resume: external tokenizer vocabulary differs from corpus; tokenizer file was not changed")
    if args.resume:
        config = ModelConfig.from_dict(saved_payload["config"])
        if config.vocab_size != tokenizer.vocab_size:
            raise SystemExit("Cannot resume: checkpoint model vocabulary size differs from corpus")
    else:
        config = ModelConfig(vocab_size=tokenizer.vocab_size, **PRESETS[args.preset])
        if args.block_size != config.block_size:
            config = ModelConfig(vocab_size=tokenizer.vocab_size, **{**PRESETS[args.preset], "block_size": args.block_size})
    args.block_size = config.block_size
    model = TinyTransformer(config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    start_step = load_checkpoint(args.checkpoint, model, optimizer, map_location=device, expected_vocabulary=tokenizer.itos)[0] if args.resume else 0
    args.tokenizer.parent.mkdir(parents=True, exist_ok=True)
    tokenizer.save(args.tokenizer)
    started = time.perf_counter()
    model.train()
    last_loss = float("nan")
    sample = ""
    last_val_loss = 0.0
    for step in range(start_step, args.max_steps):
        x, y = build_batch(train_data, args.batch_size, args.block_size, device)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), args.grad_clip)
        optimizer.step()
        last_loss = float(loss.item())
        completed = step + 1
        if completed % args.eval_interval == 0 or completed == args.max_steps:
            val_loss = evaluate(model, val_data, args.batch_size, args.block_size, batches=1, device=device)
            last_val_loss = val_loss
            print(f"step {completed:>6} | train loss {loss.item():.4f} | val loss {val_loss:.4f}")
        if completed % args.checkpoint_interval == 0 or completed == args.max_steps:
            model.eval()
            with torch.no_grad():
                sample_ids = model.generate(torch.tensor([tokenizer.encode("Hello")], dtype=torch.long, device=device), 80, 0.8, 20)
            sample = tokenizer.decode(sample_ids[0].tolist())
            model.train()
            save_checkpoint(args.checkpoint, model, optimizer, completed, config, args.tokenizer, tokenizer.itos, last_loss, sample, last_val_loss)
    elapsed = time.perf_counter() - started
    print(json.dumps({"steps": args.max_steps - start_step, "elapsed_seconds": round(elapsed, 3), "checkpoint": str(args.checkpoint), "parameters": model.parameter_count, "training_loss": last_loss, "sample": sample}))


if __name__ == "__main__":
    main()

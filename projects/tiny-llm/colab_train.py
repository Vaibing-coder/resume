"""Small Colab launcher for training and chatting with tiny-llm.

Run from the project root after installing requirements. Training itself selects
CUDA when available and otherwise keeps the existing CPU behavior.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import torch


ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint-dir", type=Path, default=ROOT / "checkpoints")
    parser.add_argument("--max-steps", type=int, default=10000)
    parser.add_argument("--chat", action="store_true", help="start terminal chat after training")
    args = parser.parse_args()
    args.checkpoint_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = args.checkpoint_dir / "russian_python_10m.pt"
    tokenizer = args.checkpoint_dir / "tokenizer_10m.json"
    print(f"CUDA available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"GPU: {torch.cuda.get_device_name(0)}")
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "train.py"),
            "--preset",
            "10m",
            "--train-corpus",
            str(ROOT / "data" / "python_train.txt"),
            "--val-corpus",
            str(ROOT / "data" / "python_val.txt"),
            "--checkpoint",
            str(checkpoint),
            "--tokenizer",
            str(tokenizer),
            "--max-steps",
            str(args.max_steps),
        ],
        check=True,
    )
    command = [
        sys.executable,
        str(ROOT / "generate.py"),
        "--checkpoint",
        str(checkpoint),
        "--tokenizer",
        str(tokenizer),
        "--chat",
    ]
    if args.chat:
        subprocess.run(command, check=True)
    else:
        print("Training finished. Start chat with:")
        print(" ".join(command))


if __name__ == "__main__":
    main()

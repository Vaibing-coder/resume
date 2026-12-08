"""Continue a prompt using a locally trained checkpoint."""

import argparse
import math
import pickle
from pathlib import Path

import torch

from model import CharTokenizer, ModelConfig, TinyTransformer

CHECKPOINT_DIR = Path(__file__).resolve().parent / "checkpoints"
DEFAULT_CHECKPOINT = CHECKPOINT_DIR / "russian_python_10m.pt"
DEFAULT_TOKENIZER = CHECKPOINT_DIR / "tokenizer_10m.json"
LEGACY_CHECKPOINT = CHECKPOINT_DIR / "latest.pt"
LEGACY_TOKENIZER = CHECKPOINT_DIR / "tokenizer.json"


def load_model(checkpoint_path: Path, tokenizer_path: Path) -> tuple[TinyTransformer, CharTokenizer, dict]:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    try:
        payload = torch.load(checkpoint_path, map_location=device, weights_only=True)
        tokenizer = CharTokenizer.load(tokenizer_path)
        config = ModelConfig.from_dict(payload["config"])
        vocabulary = payload.get("vocabulary")
        if config.vocab_size != tokenizer.vocab_size or (vocabulary is not None and vocabulary != tokenizer.itos):
            raise ValueError("checkpoint and tokenizer vocabularies differ; retrain or use the matching files")
        model = TinyTransformer(config).to(device)
        model.load_state_dict(payload["model"])
    except FileNotFoundError as exc:
        raise FileNotFoundError("Missing checkpoint or vocabulary. Run `python train.py --max-steps 100` first.") from exc
    except (OSError, EOFError, KeyError, TypeError, RuntimeError, pickle.UnpicklingError, ValueError) as exc:
        raise ValueError(f"Invalid model artifacts: {exc}") from exc
    return model.eval(), tokenizer, payload


def generate_text(model: TinyTransformer, tokenizer: CharTokenizer, prompt: str,
                  tokens: int, temperature: float, top_k: int | None) -> str:
    if not prompt or tokens < 1 or not math.isfinite(temperature) or not 0.01 <= temperature <= 5:
        raise ValueError("Provide a nonempty prompt, positive token count, and temperature between 0.01 and 5")
    if top_k is not None and top_k < 1:
        raise ValueError("top-k must be positive")
    context = prompt[-model.config.block_size:]
    ids = torch.tensor([tokenizer.encode(context)], dtype=torch.long, device=next(model.parameters()).device)
    result = model.generate(ids, tokens, temperature, top_k)
    return prompt + tokenizer.decode(result[0, ids.size(1):].tolist())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", help="prompt for one-shot generation")
    parser.add_argument("--chat", action="store_true", help="read prompts interactively from the terminal")
    parser.add_argument("--tokens", type=int, default=200)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument("--tokenizer", type=Path, default=DEFAULT_TOKENIZER)
    parser.add_argument("--legacy", action="store_true", help="use the original latest.pt and tokenizer.json artifacts")
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.legacy:
        args.checkpoint = LEGACY_CHECKPOINT
        args.tokenizer = LEGACY_TOKENIZER
    torch.set_num_threads(1)
    if args.seed is not None:
        torch.manual_seed(args.seed)
    try:
        model, tokenizer, _ = load_model(args.checkpoint, args.tokenizer)
        if args.chat:
            print("Tiny LLM terminal chat. Enter /quit to exit.")
            while True:
                try:
                    prompt = input("you> ")
                except EOFError:
                    break
                if prompt.strip().lower() in {"/quit", "/exit"}:
                    break
                if not prompt:
                    continue
                print("model>", generate_text(model, tokenizer, prompt, args.tokens, args.temperature, args.top_k))
        elif args.prompt:
            print(generate_text(model, tokenizer, args.prompt, args.tokens, args.temperature, args.top_k))
        else:
            parser.error("provide --prompt or use --chat")
    except (FileNotFoundError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

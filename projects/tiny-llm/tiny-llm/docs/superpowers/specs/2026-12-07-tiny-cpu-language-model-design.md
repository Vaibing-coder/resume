# Tiny CPU Language Model Design

## Intent

Build a self-contained, genuinely runnable character-level decoder-only Transformer that can be trained on CPU, resumed from checkpoints, sampled from the command line, and used through a small FastAPI browser UI. The project is for learning and local experimentation, not production language modeling.

## Goals

- Keep the implementation pure PyTorch with approximately one million trainable parameters.
- Include a small but meaningful corpus and a JSON-persisted character tokenizer.
- Support deterministic setup, train/validation loss reporting, AdamW, gradient clipping, configurable maximum steps, periodic checkpoints, and resumability.
- Make `python train.py --max-steps 100` and `python generate.py --prompt Hello` usable from the project root.
- Expose generation through FastAPI and provide a finished, usable browser page.
- Document exact commands, limitations, measured smoke-test timing, and missing-checkpoint behavior.

## Non-goals and anti-goals

- No GPU, distributed training, subword tokenizer, external model download, or third-party training framework.
- No claim that the tiny model is capable of general intelligence or high-quality open-domain text.
- No fake sample output, fake timing, placeholder UI copy, or silently invented checkpoint.
- No modification of unrelated Desktop projects.

## Constraints

- Workspace: `C:\Users\v0vap\Desktop\tiny-llm`.
- Required deliverables: `data/corpus.txt`, `model/tokenizer.py`, `model/transformer.py`, `model/config.py`, `train.py`, `generate.py`, `server.py`, `web/index.html`, `requirements.txt`, `README.md`, and package initializers as needed.
- CPU-only operation; pin dependencies.
- Character tokenizer vocabulary must be saved as JSON and loaded for inference.
- Missing checkpoints must produce clear actionable errors.
- The coordinator owns correctness-sensitive `model/config.py`, `model/transformer.py`, and `generate.py`; other contributors must not edit them once present.
- Run the requested smoke checks, measure and record the 100-step timing, and run code and security review plus dead-code cleanup before delivery.

## Approaches considered

### A. Pure PyTorch custom decoder-only Transformer (selected)

Implement token/position embeddings, pre-layer-norm causal self-attention, feed-forward blocks, residual connections, and a tied or untied language-model head directly with PyTorch modules. This keeps the educational path visible, has no framework magic, and makes parameter sizing and causal behavior testable.

### B. PyTorch `nn.TransformerEncoder`

This would reduce code, but causal masking, batch-first details, and padding/mask semantics become less transparent. It also makes the intended decoder-only structure less explicit for a from-scratch project.

### C. Character-level recurrent model

An LSTM/GRU would be cheaper on CPU, but it would not satisfy the requested decoder-only Transformer architecture and would provide a weaker demonstration of attention.

The selected custom Transformer is the only approach that meets all stated requirements without adding unnecessary dependencies.

## Architecture and interfaces

- `model/config.py`: immutable configuration dataclass containing vocabulary/context dimensions, layer count, heads, dropout, batch size, learning rate, training intervals, seed, and checkpoint paths. It also provides the chosen default model configuration and parameter-count helper.
- `model/tokenizer.py`: `CharTokenizer` with `from_text`, `encode`, `decode`, `save`, and `load`; vocabulary includes every corpus character in stable order and rejects unknown characters clearly.
- `model/transformer.py`: decoder-only `TinyTransformer` with `forward(input_ids, targets=None) -> (logits, loss)` and `generate(input_ids, max_new_tokens, temperature, top_k) -> ids`; causal masking prevents future-token access.
- `train.py`: corpus loading, tokenizer creation/loading, train/validation split, random context batches, optimizer/scaler-free CPU loop, clipping, periodic checkpoint writing, resume support, and measured run summary.
- `generate.py`: load tokenizer/config/checkpoint, validate prompt and sampling arguments, generate, print decoded text; leave implementation to the coordinator.
- `server.py`: FastAPI app serving `web/index.html` and a `/generate` endpoint with request validation and clear missing-checkpoint responses.
- `web/index.html`: single-page local UI with prompt textarea, generation controls, output/error states, and accessible styling without forbidden gradients or emoji headings.

## Verification

- Unit tests cover tokenizer round-tripping, JSON persistence, empty/unknown input errors, model output shape and causal behavior, checkpoint round-trip, and API validation.
- Smoke command: `python train.py --max-steps 100`; capture wall-clock duration and actual output.
- Sampling command: `python generate.py --prompt Hello`; capture output or an explicit actionable checkpoint error.
- Start Uvicorn if feasible and request the UI and `/generate` endpoint; record status and any environment limitation.
- Run `ecc:code-reviewer` and `ecc:security-reviewer` over all Python files, fix all findings, then run `ecc:refactor-cleaner` and re-run verification.

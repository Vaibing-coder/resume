# Tiny CPU Language Model Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and verify a roughly one-million-parameter character-level decoder-only Transformer that trains on CPU, samples from the CLI, and serves a local FastAPI UI.

**Architecture:** A pure-PyTorch custom pre-layer-norm causal Transformer consumes fixed-length character ID sequences and predicts the next character. A JSON character tokenizer, checkpointed training loop, CLI generator, FastAPI endpoint, and static browser UI surround the model.

**Tech Stack:** Python 3.12, PyTorch 2.5.1, FastAPI 0.115.6, Uvicorn 0.34.0, pytest.

**Spec:** `docs/superpowers/specs/2026-12-07-tiny-cpu-language-model-design.md`

## Global Constraints

- Use workspace `C:\Users\v0vap\Desktop\tiny-llm` only; do not modify unrelated projects.
- Keep operation CPU-only and use pure PyTorch for the model.
- Persist the character vocabulary as JSON.
- Use AdamW, gradient clipping, periodic checkpoints, resume support, and a configurable `--max-steps`.
- Target approximately one million trainable parameters.
- Make missing checkpoints produce clear actionable errors.
- Leave `model/config.py`, `model/transformer.py`, and `generate.py` to the coordinator once they are written; do not overwrite or alter them.
- No fake sample output, timings, placeholder copy, or unsupported capability claims.

## Review Focus

- Empty corpus, one-character corpus, and unknown tokenizer characters should fail clearly rather than produce obscure indexing errors; pin in tokenizer tests.
- Context lengths at the minimum and maximum configured values must preserve tensor shapes and causal masking; pin in model tests.
- A missing or malformed checkpoint must produce an actionable CLI/API error without traceback leakage; pin in checkpoint/API tests.
- Prompts containing characters outside the saved vocabulary must be rejected before model execution; pin in generator/API validation tests.
- A resumed checkpoint must restore model and optimizer state and continue from the saved step; pin in training/checkpoint tests.

---

### Task 1: Project scaffold, corpus, tokenizer, and dependency pinning

**Files:**
- Create: `data/corpus.txt`
- Create: `model/__init__.py`
- Create: `model/tokenizer.py`
- Create: `requirements.txt`
- Create: `tests/test_tokenizer.py`

**Interfaces:**
- Produces `CharTokenizer.from_text(text)`, `.encode(text) -> list[int]`, `.decode(ids) -> str`, `.save(path)`, and `CharTokenizer.load(path)`.
- The tokenizer JSON stores a version marker and ordered vocabulary.

- [ ] **Step 1: Write failing tokenizer tests** for round-trip encoding, JSON persistence, unknown characters, empty corpus, and empty decode.
- [ ] **Step 2: Run `pytest tests/test_tokenizer.py -q` and confirm failure because the tokenizer is absent.
- [ ] **Step 3: Implement the minimal character tokenizer** with stable first-seen vocabulary ordering and explicit `ValueError` messages.
- [ ] **Step 4: Run the tokenizer tests and the full test suite; confirm they pass.
- [ ] **Step 5: Add a substantial plain-text educational corpus** containing the characters needed by the requested `Hello` prompt and enough repeated prose for train/validation splitting.
- [ ] **Step 6: Pin `torch==2.5.1`, `fastapi==0.115.6`, `uvicorn==0.34.0`, and `pytest==8.3.4` in `requirements.txt`.

### Task 2: Coordinator-owned model/config and model behavior contract

**Files:**
- Create or modify only if absent: `model/config.py`
- Create or modify only if absent: `model/transformer.py`
- Create: `tests/test_transformer.py`

**Interfaces:**
- `ModelConfig` exposes model and training defaults plus `to_dict`/`from_dict` or equivalent checkpoint serialization.
- `TinyTransformer.forward(input_ids, targets=None) -> (logits, loss)`.
- `TinyTransformer.generate(input_ids, max_new_tokens, temperature=1.0, top_k=None) -> Tensor`.

- [ ] **Step 1: Write failing tests** for output shape, scalar loss with targets, causal mask behavior, and parameter count within the agreed approximate-million range.
- [ ] **Step 2: Run the focused tests and confirm expected failures.
- [ ] **Step 3: Coordinator implements the custom causal Transformer and configuration, leaving a documented public interface for other files.
- [ ] **Step 4: Run focused and full tests, including a CPU forward/generation smoke test.

### Task 3: Training data flow, optimizer loop, and checkpoints

**Files:**
- Create: `train.py`
- Create: `tests/test_training.py`
- Use: `data/corpus.txt`, `model/tokenizer.py`, coordinator-owned model/config modules

**Interfaces:**
- `build_batch(data: Tensor, batch_size: int, block_size: int, device: str) -> tuple[Tensor, Tensor]`.
- `save_checkpoint(path, model, optimizer, step, config, tokenizer_path) -> None`.
- `load_checkpoint(path, model, optimizer=None, map_location="cpu") -> int`.
- CLI flags include `--max-steps`, `--batch-size`, `--block-size`, `--checkpoint`, `--resume`, `--seed`, and logging/checkpoint intervals.

- [ ] **Step 1: Write failing tests** for batch shapes/next-token alignment, checkpoint save/load state restoration, and missing checkpoint errors.
- [ ] **Step 2: Run focused tests and confirm failure.
- [ ] **Step 3: Implement deterministic corpus loading/splitting, random contiguous batches, AdamW, `clip_grad_norm_`, periodic atomic checkpoint writes, resume handling, and a CPU training loop.
- [ ] **Step 4: Run training tests and full suite.
- [ ] **Step 5: Run `python train.py --max-steps 100`, measure wall-clock time with the shell timer, and preserve the actual result for README documentation.

### Task 4: Coordinator-owned CLI generation

**Files:**
- Create or modify only if absent: `generate.py`
- Create: `tests/test_generate.py`

**Interfaces:**
- CLI accepts `--prompt`, `--checkpoint`, `--tokenizer`, `--max-new-tokens`, `--temperature`, and optional `--top-k`.
- Missing checkpoint, unknown prompt characters, and invalid sampling values emit clear nonzero-exit errors.

- [ ] **Step 1: Write failing CLI tests** for missing checkpoint and successful prompt handling against a tiny fixture checkpoint.
- [ ] **Step 2: Run tests and confirm failure.
- [ ] **Step 3: Coordinator implements the CLI, loading persisted tokenizer/config/checkpoint and printing real decoded output.
- [ ] **Step 4: Run `python generate.py --prompt Hello` and record actual output/error, without fabricating a sample.

### Task 5: FastAPI server and browser UI

**Files:**
- Create: `server.py`
- Create: `web/index.html`
- Create: `tests/test_server.py`

**Interfaces:**
- `POST /generate` accepts JSON `{prompt: str, max_new_tokens: int, temperature: float, top_k: int | null}` and returns `{text: str}`.
- Invalid input returns HTTP 422; missing checkpoint returns HTTP 503 with an actionable detail string.
- `GET /` serves `web/index.html`.

- [ ] **Step 1: Write failing API tests** for root page, validation, missing checkpoint, and successful fixture generation.
- [ ] **Step 2: Run tests and confirm failure.
- [ ] **Step 3: Implement FastAPI lifespan/model loading, strict Pydantic request validation, safe path resolution, and endpoint error translation.
- [ ] **Step 4: Build the UI with prompt input, controls, output/error states, accessible labels, restrained project palette, and no forbidden placeholder or emoji copy.
- [ ] **Step 5: Run API tests and start Uvicorn if feasible; request `/` and `/generate`, recording status results.

### Task 6: README, cleanup, and mandatory reviews

**Files:**
- Create: `README.md`
- Modify: any project Python files required by review findings only
- Tests: all existing tests

- [ ] **Step 1: Document setup, exact commands, architecture, parameter count, CPU limitations, checkpoint paths, missing-checkpoint behavior, actual 100-step timing, generation output/error, and server launch instructions.
- [ ] **Step 2: Run `ecc:code-reviewer` on all Python files; fix every finding and rerun affected tests.
- [ ] **Step 3: Run `ecc:security-reviewer` on all Python files; immediately fix every finding and rerun affected tests.
- [ ] **Step 4: Run `ecc:refactor-cleaner` for dead code/AI garbage; retain only behavior-preserving cleanup and rerun the full suite.
- [ ] **Step 5: Verify `python -m pytest -q`, the 100-step training command, CLI generation, and server/UI smoke checks; report exact outputs and measured timing.

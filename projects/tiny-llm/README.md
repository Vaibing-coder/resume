# Tiny CPU Language Model

A small, educational character-level decoder-only Transformer implemented with PyTorch. It trains locally on CPU and exposes the same checkpoint through a command-line generator and a FastAPI page. It is an experiment for learning embeddings, causal attention, residual blocks, and next-character prediction—not a general assistant.

## Setup

Use Python 3.12 or newer, then from this directory run:

```bash
python -m pip install -r requirements.txt
```

The pinned runtime is CPU-friendly: PyTorch 2.5.1, FastAPI 0.115.6, Uvicorn 0.34.0, and pytest 8.3.4.

## Train

The default preset is the approximately 10M-parameter model. It uses the bundled mixed Russian+Python corpus and writes separate artifacts:

```powershell
Set-Location C:\Users\v0vap\Desktop\tiny-llm
python train.py --preset 10m --max-steps 1000
```

The default 10M artifacts are `checkpoints/russian_python_10m.pt` and `checkpoints/tokenizer_10m.json`. Training uses AdamW and clips gradients. Resume from that checkpoint with:

```powershell
python train.py --preset 10m --resume --max-steps 10000
```

To start from scratch explicitly, remove only the new 10M artifacts first (the original checkpoint is preserved):

```powershell
Remove-Item .\checkpoints\russian_python_10m.pt, .\checkpoints\tokenizer_10m.json -ErrorAction SilentlyContinue
python train.py --preset 10m --max-steps 1000
```

The bundled corpus contains 165 distinct characters, including Russian Cyrillic and Python syntax. Custom corpora are supported with `--corpus path/to/corpus.txt`; the tokenizer vocabulary is rebuilt dynamically from the corpus and saved with the run. On `--resume`, the checkpoint vocabulary and any existing tokenizer are compared before the tokenizer file can be rewritten. The existing `checkpoints/latest.pt` and `checkpoints/tokenizer.json` are the legacy ~1M artifacts and are not overwritten by the 10M preset.

The exact 100-step smoke run used `--max-steps 100 --batch-size 4 --block-size 64` and completed in **7.892 seconds**, reporting train loss `2.5042`, validation loss `5.2595`, and **814,336 trainable parameters**. Its checkpoint sample was `Hello che siconengeraitih li f re at rel a ans tlornit p, l ctuanha. wtite a tdemenio`. This is a smoke-test timing, not a full-training estimate. The default 1,000-step run completed in **153.764 seconds**, with train loss `0.2099`, validation loss `0.0945`, **822,528 parameters**, and checkpoint sample `Hello, world! Hello, friend! The quiet machine watches the words and writes a little `.

## Use from a terminal or VS Code

The primary interface is a local terminal chat. After training (or with the bundled checkpoint), run:

```bash
python generate.py --chat
```

Enter a prompt at `you>`. The model prints its generated continuation at `model>`. Type `/quit` (or `/exit`) to leave. Each prompt is generated independently; chat does not save or replay conversation history, and it does not require a web server or browser. The command loads `checkpoints/latest.pt` and `checkpoints/tokenizer.json` by default.

For one-shot generation instead:

```bash
python generate.py --prompt Hello
```

Generation loads the saved tokenizer and checkpoint. If no checkpoint exists, the command tells you to run training first rather than pretending to generate output.

## Optional Web UI

The FastAPI page remains available, but is not required for terminal use. Start the local server only if you want the browser interface:

```bash
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/>. The `POST /generate` endpoint accepts a prompt, maximum new-character count, temperature, and optional top-k value. Requests are validated, unknown prompt characters are rejected, and a missing checkpoint returns HTTP 503 with an actionable message.

## Verification

```bash
python -m pytest -q
```

The project includes tokenizer, model-shape, checkpoint, and API validation tests. The CPU smoke run above is the recorded benchmark; full training time is not measured because it depends on the requested number of steps and local hardware.

# STATUS

## What was built

`pvp` — a local-first Prompt Version CLI (`pvp.py`) that saves prompt versions as local JSON files, runs them against a configurable OpenAI-compatible endpoint (default Ollama at `http://localhost:11434`, model `llama3.2`), and compares outputs side by side with a line-by-line difference. Runs are saved locally under `prompt_runs/`. No API keys, no accounts, no network calls to external services.

Files:
- `pvp.py` — the CLI (commands: save, list, run, compare)
- `test_pvp.py` — offline unit tests with a mocked endpoint (no network, no keys)
- `README.md` — usage with copy-paste commands, credit to Asdale Dynamics, LLC
- `LICENSE` — MIT License, copyright line: Copyright (c) 2026 Asdale Dynamics, LLC
- `idea.md` — idea record with VERDICT: BUILD
- `STATUS.md` — this file

## How to run it

```bash
chmod +x pvp.py

# Save a prompt version
./pvp.py save explain-ai "Explain how a large language model works, like I'm ten."

# List saved versions
./pvp.py list

# Run a prompt against the default Ollama endpoint
./pvp.py run explain-ai

# Run against a different endpoint/model
./pvp.py run explain-ai --endpoint http://localhost:11434 --model llama3.2

# Compare two versions side by side
./pvp.py compare explain-ai summary
```

## Verification results

- `python3 -m unittest test_pvp.py` → **Ran 9 tests, OK** (offline, mocked endpoint, no API keys)
- CLI is executable and imports cleanly under Python 3.13.5
- Standard library only; no external dependencies to install

## Known gaps

- Requires a running OpenAI-compatible endpoint (Ollama) to actually generate text; tests mock it.
- Side-by-side wrapping uses a fixed column width (58 chars); very long lines are hard-wrapped.
- No configuration file; endpoint/model are passed via flags or defaults.
- No authentication support (intentional — local-first, no keys).
- Only tested with Python 3.13.5; targets Python 3.8+.

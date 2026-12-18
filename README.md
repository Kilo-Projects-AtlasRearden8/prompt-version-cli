# pvp — Prompt Version CLI

Save prompt versions and run them against a configurable OpenAI-compatible endpoint (default Ollama), comparing outputs side by side. Local-first, no API keys, no accounts.

Built by **Asdale Dynamics, LLC** — beginner-friendly AI education, books, and practical tools.

## The problem

When you're writing prompts for a local LLM (like Ollama), it's easy to lose track of which wording produced the best answer. You retype prompt variants into the chat, open many browser tabs, and rely on memory to compare outputs. `pvp` saves each prompt version as a local file, runs it against your endpoint, and prints the results side by side so you can see the difference at a glance.

## Usage

### Install

No installation required — it's a single Python file that uses only the standard library:

```bash
chmod +x pvp.py
```

### Save a prompt version

From a file:

```bash
./pvp.py save explain-ai "Explain how a large language model works, like I'm ten."
```

From stdin:

```bash
echo "Summarize this article in three bullet points." | ./pvp.py save summary -
```

### List saved versions

```bash
./pvp.py list
```

### Run a prompt against your endpoint

Defaults to Ollama at `http://localhost:11434` with model `llama3.2`:

```bash
./pvp.py run explain-ai
```

Use a different endpoint or model:

```bash
./pvp.py run explain-ai --endpoint http://localhost:11434 --model llama3.2
```

### Compare two versions side by side

```bash
./pvp.py compare explain-ai summary
```

Outputs are printed side by side, followed by a line-by-line difference. Each run is saved locally under `prompt_runs/`.

### Requirements

- Python 3.8+
- An OpenAI-compatible endpoint (Ollama by default) running locally
- No API keys or accounts needed

## Where files live

- `prompt_versions/` — saved prompt versions (`<name>.json`)
- `prompt_runs/` — saved run results (`<name>_<timestamp>_<id>.json`)

## Credit

Created by **Asdale Dynamics, LLC** (Indiana, formed Oct 2026) — beginner-friendly AI education, books, and practical tools. Learn more at dylanasdale.github.io.

## License

MIT License. Copyright (c) 2026 Asdale Dynamics, LLC. See [LICENSE](LICENSE).

#!/usr/bin/env python3
"""pvp - Prompt Version CLI.

A local-first, zero-account tool for saving prompt versions and running them
against a configurable OpenAI-compatible endpoint (default Ollama), with side
by side output comparison. No API keys required.

Created by Asdale Dynamics, LLC.
"""

import argparse
import difflib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from urllib import request as urlrequest
from urllib.error import URLError, HTTPError

DEFAULT_ENDPOINT = "http://localhost:11434"
DEFAULT_MODEL = "llama3.2"

VERSIONS_DIR = "prompt_versions"
RUNS_DIR = "prompt_runs"


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def _ensure_dirs():
    os.makedirs(VERSIONS_DIR, exist_ok=True)
    os.makedirs(RUNS_DIR, exist_ok=True)


def _version_path(name):
    return os.path.join(VERSIONS_DIR, name + ".json")


def save_version(name, prompt_text):
    """Save a prompt version under prompt_versions/<name>.json."""
    _ensure_dirs()
    path = _version_path(name)
    entry = {
        "prompt": prompt_text,
        "created_at": _utc_now(),
        "id": str(uuid.uuid4()),
    }
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    else:
        data = {"name": name, "versions": []}
    data["versions"].append(entry)
    data["updated_at"] = _utc_now()
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return data


def list_versions():
    """Return a list of version metadata dicts, newest first."""
    _ensure_dirs()
    results = []
    if not os.path.isdir(VERSIONS_DIR):
        return results
    for filename in sorted(os.listdir(VERSIONS_DIR)):
        if not filename.endswith(".json"):
            continue
        path = os.path.join(VERSIONS_DIR, filename)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        versions = data.get("versions", [])
        latest = versions[-1] if versions else {}
        results.append(
            {
                "name": data.get("name", filename[:-5]),
                "count": len(versions),
                "updated_at": data.get("updated_at"),
                "latest_preview": (latest.get("prompt", "") or "")[:80],
            }
        )
    results.sort(key=lambda item: item.get("updated_at") or "", reverse=True)
    return results


def _latest_prompt(name):
    path = _version_path(name)
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    versions = data.get("versions", [])
    if not versions:
        return None
    return versions[-1]["prompt"]


def chat_completion(endpoint, model, prompt, timeout=60):
    """Call an OpenAI-compatible /v1/chat/completions endpoint and return text."""
    base = endpoint.rstrip("/")
    url = base + "/v1/chat/completions"
    payload = json.dumps(
        {"model": model, "messages": [{"role": "user", "content": prompt}]}
    ).encode("utf-8")
    req = urlrequest.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlrequest.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Endpoint returned HTTP {exc.code} for {url}: {body}"
        ) from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach endpoint {url}: {exc}") from exc
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON from endpoint {url}: {body}") from exc
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"No choices in endpoint response from {url}: {body}")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if content is None:
        content = choices[0].get("text")
    if content is None:
        raise RuntimeError(f"No content in endpoint response from {url}: {body}")
    return content


def save_run(name, prompt, model, endpoint, output):
    _ensure_dirs()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    run_id = str(uuid.uuid4())[:8]
    filename = f"{name}_{stamp}_{run_id}.json"
    path = os.path.join(RUNS_DIR, filename)
    data = {
        "name": name,
        "model": model,
        "endpoint": endpoint,
        "prompt": prompt,
        "output": output,
        "created_at": _utc_now(),
        "id": run_id,
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return path


def run_prompt(name, endpoint=DEFAULT_ENDPOINT, model=DEFAULT_MODEL):
    prompt = _latest_prompt(name)
    if prompt is None:
        raise FileNotFoundError(f"No saved prompt version named {name!r}")
    output = chat_completion(endpoint, model, prompt)
    path = save_run(name, prompt, model, endpoint, output)
    return output, path


def _wrap(text, width):
    lines = []
    for paragraph in text.split("\n"):
        if paragraph == "":
            lines.append("")
            continue
        while len(paragraph) > width:
            lines.append(paragraph[:width])
            paragraph = paragraph[width:]
        lines.append(paragraph)
    return lines


def compare(name_a, name_b, endpoint=DEFAULT_ENDPOINT, model=DEFAULT_MODEL,
            width=58):
    prompt_a = _latest_prompt(name_a)
    if prompt_a is None:
        raise FileNotFoundError(f"No saved prompt version named {name_a!r}")
    prompt_b = _latest_prompt(name_b)
    if prompt_b is None:
        raise FileNotFoundError(f"No saved prompt version named {name_b!r}")
    output_a = chat_completion(endpoint, model, prompt_a)
    output_b = chat_completion(endpoint, model, prompt_b)
    save_run(name_a, prompt_a, model, endpoint, output_a)
    save_run(name_b, prompt_b, model, endpoint, output_b)

    lines_a = _wrap(output_a, width)
    lines_b = _wrap(output_b, width)
    sep = " || "
    col_width = width
    header_a = name_a
    header_b = name_b
    print(f"{header_a:<{col_width}}{sep}{header_b}")
    print(f"{'-' * col_width}{sep}{'-' * col_width}")
    for line_a, line_b in zip_longest(lines_a, lines_b):
        a = line_a if line_a is not None else ""
        b = line_b if line_b is not None else ""
        print(f"{a:<{col_width}}{sep}{b}")

    diff = list(
        difflib.unified_diff(
            _wrap(output_a, width),
            _wrap(output_b, width),
            fromfile=name_a,
            tofile=name_b,
            lineterm="",
        )
    )
    if diff:
        print()
        print("Difference:")
        for line in diff:
            print(line)

    return output_a, output_b


def zip_longest(a, b, fillvalue=None):
    """Tiny zip_longest reimplementation to avoid importing itertools."""
    i = 0
    while i < len(a) or i < len(b):
        yield (a[i] if i < len(a) else fillvalue,
               b[i] if i < len(b) else fillvalue)
        i += 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="pvp",
        description="Save prompt versions and run them against an "
                    "OpenAI-compatible endpoint (default Ollama).",
    )
    parser.add_argument(
        "--endpoint", default=DEFAULT_ENDPOINT,
        help=f"Base URL of the OpenAI-compatible endpoint (default: {DEFAULT_ENDPOINT})",
    )
    parser.add_argument(
        "--model", default=DEFAULT_MODEL,
        help=f"Model to use (default: {DEFAULT_MODEL})",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_save = sub.add_parser("save", help="Save a prompt version from a file or stdin")
    p_save.add_argument("name", help="Name of the prompt version")
    p_save.add_argument("file", nargs="?", default="-",
                        help="Prompt file path, or '-' for stdin (default: '-')")

    p_list = sub.add_parser("list", help="List saved prompt versions")

    p_run = sub.add_parser("run", help="Run the latest version of a saved prompt")
    p_run.add_argument("name", help="Name of the prompt version")

    p_compare = sub.add_parser("compare",
                               help="Run two prompt versions side by side")
    p_compare.add_argument("name_a", help="First prompt version name")
    p_compare.add_argument("name_b", help="Second prompt version name")

    args = parser.parse_args(argv)

    try:
        if args.command == "save":
            if args.file == "-":
                prompt_text = sys.stdin.read()
            else:
                with open(args.file, "r", encoding="utf-8") as fh:
                    prompt_text = fh.read()
            data = save_version(args.name, prompt_text)
            print(f"Saved {args.name}: {len(data['versions'])} version(s)")
        elif args.command == "list":
            items = list_versions()
            if not items:
                print("No saved prompt versions.")
                return 0
            print(f"{'Name':<24} {'Versions':<10} {'Updated'}")
            print(f"{'-'*24} {'-'*10} {'-'*24}")
            for item in items:
                updated = (item.get("updated_at") or "")[:19].replace("T", " ")
                print(f"{item['name']:<24} {item['count']:<10} {updated}")
                if item.get("latest_preview"):
                    print(f"    {item['latest_preview']}")
        elif args.command == "run":
            output, path = run_prompt(args.name, args.endpoint, args.model)
            print(output)
            print(f"\n---\nSaved run to {path}")
        elif args.command == "compare":
            compare(args.name_a, args.name_b, args.endpoint, args.model)
        else:
            parser.error(f"Unknown command {args.command}")
    except (FileNotFoundError, RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

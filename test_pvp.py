#!/usr/bin/env python3
"""Offline tests for pvp.py using a mocked OpenAI-compatible endpoint.

No network, no API keys. Run with: python3 -m unittest test_pvp.py -v
"""

import io
import json
import os
import shutil
import sys
import unittest
from unittest import mock
from urllib.error import HTTPError

# Make pvp importable from the current directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pvp  # noqa: E402


class FakeResponse:
    def __init__(self, body, status=200):
        self._body = body.encode("utf-8")
        self.status = status

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_json_response(content):
    return FakeResponse(json.dumps({"choices": [{"message": {"content": content}}]}))


class SaveListTests(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".test_pvp_data")
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.makedirs(self.tmp, exist_ok=True)
        self.old_versions = pvp.VERSIONS_DIR
        self.old_runs = pvp.RUNS_DIR
        pvp.VERSIONS_DIR = os.path.join(self.tmp, "prompt_versions")
        pvp.RUNS_DIR = os.path.join(self.tmp, "prompt_runs")
        pvp._ensure_dirs()

    def tearDown(self):
        pvp.VERSIONS_DIR = self.old_versions
        pvp.RUNS_DIR = self.old_runs

    def test_save_and_list(self):
        data = pvp.save_version("greet", "Hello, world!")
        self.assertEqual(data["name"], "greet")
        self.assertEqual(len(data["versions"]), 1)
        self.assertEqual(data["versions"][0]["prompt"], "Hello, world!")

        data = pvp.save_version("greet", "Hello again, world!")
        self.assertEqual(len(data["versions"]), 2)

        items = pvp.list_versions()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["name"], "greet")
        self.assertEqual(items[0]["count"], 2)

    def test_list_empty(self):
        self.assertEqual(pvp.list_versions(), [])


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".test_pvp_data")
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.makedirs(self.tmp, exist_ok=True)
        self.old_versions = pvp.VERSIONS_DIR
        self.old_runs = pvp.RUNS_DIR
        pvp.VERSIONS_DIR = os.path.join(self.tmp, "prompt_versions")
        pvp.RUNS_DIR = os.path.join(self.tmp, "prompt_runs")
        pvp._ensure_dirs()

    def tearDown(self):
        pvp.VERSIONS_DIR = self.old_versions
        pvp.RUNS_DIR = self.old_runs

    def test_run_posts_to_endpoint(self):
        pvp.save_version("greet", "Say hi")

        captured = {}

        def fake_open(req, timeout=60):
            captured["url"] = req.full_url
            captured["method"] = req.method
            captured["body"] = json.loads(req.data.decode("utf-8"))
            captured["headers"] = {k.lower(): v for k, v in req.header_items()}
            return fake_json_response("Hello back!")

        with mock.patch.object(pvp.urlrequest, "urlopen", side_effect=fake_open):
            output, path = pvp.run_prompt("greet", endpoint="http://localhost:11434", model="llama3.2")

        self.assertEqual(output, "Hello back!")
        self.assertEqual(captured["url"], "http://localhost:11434/v1/chat/completions")
        self.assertEqual(captured["method"], "POST")
        self.assertEqual(captured["body"]["model"], "llama3.2")
        self.assertEqual(captured["body"]["messages"][0]["role"], "user")
        self.assertEqual(captured["body"]["messages"][0]["content"], "Say hi")
        self.assertEqual(captured["headers"]["content-type"], "application/json")
        self.assertTrue(os.path.exists(path))

    def test_run_missing_version(self):
        with self.assertRaises(FileNotFoundError):
            pvp.run_prompt("does_not_exist")

    def test_run_http_error(self):
        pvp.save_version("greet", "Say hi")

        def fake_open(req, timeout=60):
            raise HTTPError("http://localhost:11434/v1/chat/completions", 502,
                            "Bad Gateway", {}, io.BytesIO(b"boom"))

        with mock.patch.object(pvp.urlrequest, "urlopen", side_effect=fake_open):
            with self.assertRaises(RuntimeError) as ctx:
                pvp.run_prompt("greet")
        self.assertIn("502", str(ctx.exception))


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".test_pvp_data")
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.makedirs(self.tmp, exist_ok=True)
        self.old_versions = pvp.VERSIONS_DIR
        self.old_runs = pvp.RUNS_DIR
        pvp.VERSIONS_DIR = os.path.join(self.tmp, "prompt_versions")
        pvp.RUNS_DIR = os.path.join(self.tmp, "prompt_runs")
        pvp._ensure_dirs()

    def tearDown(self):
        pvp.VERSIONS_DIR = self.old_versions
        pvp.RUNS_DIR = self.old_runs

    def test_compare_side_by_side(self):
        pvp.save_version("v1", "Answer in one word: yes")
        pvp.save_version("v2", "Answer in one word: no")

        responses = iter([fake_json_response("yes"), fake_json_response("no")])

        def fake_open(req, timeout=60):
            return next(responses)

        with mock.patch.object(pvp.urlrequest, "urlopen", side_effect=fake_open):
            out_a, out_b = pvp.compare("v1", "v2")

        self.assertEqual(out_a, "yes")
        self.assertEqual(out_b, "no")
        runs = os.listdir(pvp.RUNS_DIR)
        self.assertEqual(len(runs), 2)


class CLIOutputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".test_pvp_data")
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.makedirs(self.tmp, exist_ok=True)
        self.old_versions = pvp.VERSIONS_DIR
        self.old_runs = pvp.RUNS_DIR
        pvp.VERSIONS_DIR = os.path.join(self.tmp, "prompt_versions")
        pvp.RUNS_DIR = os.path.join(self.tmp, "prompt_runs")
        pvp._ensure_dirs()

    def tearDown(self):
        pvp.VERSIONS_DIR = self.old_versions
        pvp.RUNS_DIR = self.old_runs

    def run_cli(self, args, monkeypatch_urlopen=None):
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        sys.stdout = io.StringIO()
        sys.stderr = io.StringIO()
        try:
            if monkeypatch_urlopen is not None:
                mock_ctx = mock.patch.object(pvp.urlrequest, "urlopen",
                                             side_effect=monkeypatch_urlopen)
                mock_ctx.start()
            try:
                code = pvp.main(args)
            finally:
                if monkeypatch_urlopen is not None:
                    mock_ctx.stop()
            return code, sys.stdout.getvalue(), sys.stderr.getvalue()
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

    def test_cli_list_empty(self):
        code, out, err = self.run_cli(["list"])
        self.assertEqual(code, 0)
        self.assertIn("No saved prompt versions.", out)

    def test_cli_save_from_stdin(self):
        old_stdin = sys.stdin
        sys.stdin = io.StringIO("Explain quantum computing like I'm five\n")
        try:
            code, out, err = self.run_cli(["save", "greet", "-"])
        finally:
            sys.stdin = old_stdin
        self.assertEqual(code, 0)
        self.assertIn("1 version(s)", out)
        saved = pvp.list_versions()
        self.assertEqual(saved[0]["name"], "greet")
        self.assertIn("quantum computing", saved[0]["latest_preview"])

    def test_cli_run_endpoint_error(self):
        pvp.save_version("greet", "Say hi")

        def boom(req, timeout=60):
            raise RuntimeError("connection refused")

        code, out, err = self.run_cli(["run", "greet"], boom)
        self.assertNotEqual(code, 0)
        self.assertIn("connection refused", err)


if __name__ == "__main__":
    unittest.main()

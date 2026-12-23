import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from codex_subs.backends import make_engine
from codex_subs.claude import Claude, SONNET_MODEL
from codex_subs.connection import configured_engine, probe
from codex_subs.subtitles import SubtitleError


class ClaudeTests(unittest.TestCase):
    def setUp(self):
        self.config = {"backend": "codex", "model": "gpt-test", "claude": sys.executable,
                       "service_tier": "fast"}
        self.schema = {"type": "object", "properties": {"ok": {"type": "boolean"}},
                       "required": ["ok"], "additionalProperties": False}
        self.result = {"type": "result", "subtype": "success", "is_error": False,
                       "structured_output": {"ok": True}}

    def test_selecting_claude_routes_without_changing_codex_default(self):
        engine, label = configured_engine(self.config, SONNET_MODEL, mode="careful")
        self.assertIsInstance(engine, Claude)
        self.assertEqual(label, f"Claude Code / {SONNET_MODEL}")
        self.assertEqual(engine.reasoning, "medium")
        self.assertEqual(engine.service_tier, "")
        self.assertEqual(make_engine(self.config).backend, "codex")
        self.assertEqual(make_engine({**self.config, "backend": "claude", "model": ""}).model, SONNET_MODEL)

    def test_connection_uses_structured_json_and_no_tools(self):
        engine = make_engine(self.config, SONNET_MODEL)
        with patch("codex_subs.claude.run", return_value=json.dumps(self.result)) as run:
            probe(engine)
        argv = run.call_args.args[0]
        for option, expected in (("--model", SONNET_MODEL), ("--tools", ""), ("--output-format", "json")):
            self.assertEqual(argv[argv.index(option) + 1], expected)
        self.assertIn("--no-session-persistence", argv)
        self.assertIn("Connection check", run.call_args.kwargs["stdin"])
        self.assertEqual(json.loads(argv[argv.index("--json-schema") + 1]), self.schema)

    def test_images_are_inline_and_failed_output_not_published(self):
        engine = make_engine(self.config, SONNET_MODEL)
        with tempfile.TemporaryDirectory() as d:
            image = Path(d) / "test.png"
            image.write_bytes(b"abc")
            with patch("codex_subs.claude.run", return_value=json.dumps(self.result)) as run:
                self.assertEqual(engine.request("Image text", self.schema, [image]), {"ok": True})
            content = json.loads(run.call_args.kwargs["stdin"])["message"]["content"]
            self.assertEqual(content[1]["source"]["data"], "YWJj")
            self.assertIn("stream-json", run.call_args.args[0])
        with patch("codex_subs.claude.run", return_value=json.dumps({**self.result, "is_error": True})):
            with self.assertRaises(SubtitleError):
                engine.request("Text", self.schema)

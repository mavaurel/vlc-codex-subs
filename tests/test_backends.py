import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from codex_subs.backends import make_engine
from codex_subs.cli import worker
from codex_subs.subtitles import SubtitleError

PROJECT = Path(__file__).resolve().parents[1]


class CommandBackendTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="vlc adapter with spaces ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "sample.srt"
        self.source.write_text("1\n00:00:01,000 --> 00:00:02,000\n<i>Hello.</i>\n",
                               encoding="utf-8")
        self.fake = self.root / "fake adapter.py"
        self.fake.write_text("""
import json
import sys

request = json.load(sys.stdin)
assert request["version"] == 1
assert request["model"] == "model-test"
assert request["reasoning"] == "low"
required = request["schema"]["required"]
if "lines" in required:
    assert len(request["images"]) == 1
    print(json.dumps({"lines": ["I..."], "uncertain": False, "note": ""}))
    sys.exit()

assert not request["images"]
data = json.loads(request["prompt"].split("\\nDATA:\\n", 1)[1])
ids = [c["id"] for c in data["targets"]]
if "reviewed_ids" in required:
    assert data["draft"][0]["text"] == "⟦KEEP_0⟧" + sys.argv[1] + "⟦KEEP_1⟧"
    result = {"reviewed_ids": ids, "changes": []}
else:
    result = {"cues": [{"id": i, "text": "⟦KEEP_0⟧" + sys.argv[1] + "⟦KEEP_1⟧",
                        "uncertain": False, "note": ""} for i in ids]}
print(json.dumps(result))
""", encoding="utf-8")

    def config(self, word="Привет."):
        return {"backend": "command",
                "backend_command": [sys.executable, str(self.fake), word],
                "model": "model-test", "service_tier": "fast"}

    def test_worker_reviewed_checkpoints_are_separate_for_different_adapters(self):
        for i, word in enumerate(("Привет.", "Здравствуй."), 1):
            job = self.root / "jobs" / f"1-{i}"
            job.mkdir(parents=True)
            (job / "request.json").write_text(json.dumps({
                "action": "translate", "primary": {"kind": "file", "value": str(self.source)}
            }))
            worker(job, self.config(word))
            self.assertEqual((job / "status.txt").read_text().splitlines()[1], "done")
            report = json.loads((job / "review.json").read_text())
            self.assertEqual(report["backend"], "command")
            self.assertEqual(report["service_tier"], "standard")
            self.assertEqual(report["reviews"][0]["reviewed_ids"], [1])
            expected = self.source.read_text().replace("Hello.", word)
            self.assertEqual((job / "Russian.srt").read_text(), expected)

    def test_command_line_translates_and_reviews_using_custom_backend(self):
        output = self.root / "sample.ru.srt"
        argv = [sys.executable, "-m", "codex_subs", "translate", "--source", str(self.source),
                "--output", str(output), "--backend", "command", "--model", "model-test",
                "--backend-command", json.dumps(self.config()["backend_command"])]
        result = subprocess.run(argv, cwd=PROJECT, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("<i>Привет.</i>", output.read_text())
        self.assertIn("reviewing:", result.stdout)

    def test_image_capability_controls_image_requests(self):
        image = self.root / "crop.png"
        image.touch()
        with self.assertRaisesRegex(ValueError, "does not support image"):
            make_engine(self.config()).read_image(image)
        engine = make_engine({**self.config(), "backend_images": True})
        self.assertEqual(engine.read_image(image)["lines"], ["I..."])

    def test_invalid_command_or_stdout_is_reported(self):
        for value in ("echo hello", [], [sys.executable, 1], ["/missing-adapter"]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                make_engine({**self.config(), "backend_command": value})
        bad = {**self.config(), "backend_command": [sys.executable, "-c", "print('not JSON')"]}
        with self.assertRaisesRegex(SubtitleError, "invalid JSON"):
            make_engine(bad).request("Translate.", {})

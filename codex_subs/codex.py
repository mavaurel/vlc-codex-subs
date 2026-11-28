from __future__ import annotations

import json
import os
from pathlib import Path
import re
import tempfile
import time

from .engine import StructuredEngine, apply_review, review_schema, schema
from .process import run, RateLimited
from .subtitles import SubtitleError


def check_throttling(stderr):
    # Only diagnostic log lines, not the echoed subtitle JSON, trigger this.
    for line in reversed(stderr.splitlines()):
        if (re.match(r'^\d{4}-\d\d-\d\dT\S+\s+(?:WARN|ERROR)\s+codex_[\w:]+:', line)
                and re.search(r'\b429\b|Too Many Requests', line, re.I)):
            wait = re.search(r'\bin (\d+(?:\.\d+)?)s', line)
            raise RateLimited(float(wait[1]) if wait else 30)


class Codex(StructuredEngine):
    backend = "codex"
    request_attempts = 3

    def __init__(self, executable="codex", model="", timeout=600, cancel=None, reasoning="low", service_tier=""):
        model = model or configured_model()
        if not model:
            raise ValueError("Set a Codex model in the extension or use --model. No configured model was found.")
        if service_tier not in ("", "fast"):
            raise ValueError("Service tier must be empty (standard) or fast.")
        super().__init__(model, timeout, cancel, reasoning, service_tier)
        self.executable = executable

    def request(self, prompt, output_schema, images=()):
        with tempfile.TemporaryDirectory(prefix="vlc-subs-codex-") as directory:
            root = Path(directory)
            spec, answer = root / "schema.json", root / "answer.json"
            spec.write_text(json.dumps(output_schema), encoding="utf-8")
            argv = [self.executable, "--ask-for-approval", "never", "exec",
                    "--ignore-user-config", "--skip-git-repo-check", "--ephemeral",
                    "--sandbox", "read-only", "--color", "never",
                    "--output-schema", str(spec), "--output-last-message", str(answer),
                    "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0"]
            for feature in ("shell_tool", "hooks", "plugins", "apps", "multi_agent",
                            "computer_use", "browser_use", "image_generation", "memories"):
                argv += ["--disable", feature]
            if self.model:
                argv += ["--model", self.model]
            if self.reasoning:
                argv += ['-c', 'model_reasoning_effort=' + json.dumps(self.reasoning)]
            if self.service_tier:
                argv += ['--enable', 'fast_mode', '-c', 'service_tier=' + json.dumps(self.service_tier)]
            for path in images:
                argv += ['--image',str(path)]
            argv += ["-"]
            for attempt in range(self.request_attempts):
                try:
                    with self.gate.slot(self.cancel):
                        answer.unlink(missing_ok=True)
                        run(argv, stdin=prompt, cwd=root, timeout=self.timeout, cancel=self.cancel,
                            stderr_callback=check_throttling)
                    break
                except RateLimited as exc:
                    self.gate.penalize(exc.retry_after)
                    if attempt + 1 == self.request_attempts:raise
                except RuntimeError as exc:
                    if re.search(r'\b429\b|Too Many Requests', str(exc), re.I):
                        self.gate.penalize(30)
                        if attempt + 1 == self.request_attempts:raise RateLimited(30) from exc
                        continue
                    transient=re.search(r'502|503|temporarily|connection reset|stream disconnected',str(exc),re.I)
                    if attempt + 1 == self.request_attempts or not transient:raise
                    time.sleep(2**(attempt+1))
            if not answer.is_file():
                raise SubtitleError("Codex produced no structured answer.")
            try:
                return json.loads(answer.read_text(encoding="utf-8"))
            except (ValueError, UnicodeError) as exc:
                raise SubtitleError("Codex returned invalid JSON; retry with a smaller request.") from exc


def configured_model() -> str:
    """Read only the model preference; do not inherit tools, hooks or instructions."""
    path = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"
    try:
        text = path.read_text(encoding="utf-8")
        try:
            import tomllib
        except ImportError:  # Python 3.10: a deliberately narrow top-level fallback.
            match = re.search(r'''(?m)^model\s*=\s*["']([^"'\r\n]+)["']''', text.split("\n[", 1)[0])
            return match[1] if match else ""
        config = tomllib.loads(text)
        profile = config.get("profile")
        model = config.get("profiles", {}).get(profile, {}).get("model") or config.get("model", "")
        return model if isinstance(model, str) else ""
    except (OSError, ValueError):
        return ""

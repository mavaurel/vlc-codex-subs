"""Choose a model backend and run third-party CLI adapters."""
from __future__ import annotations

import hashlib
import json
from os.path import expanduser
from pathlib import Path
import shutil
import tempfile

from .codex import Codex
from .engine import StructuredEngine
from .process import run
from .subtitles import SubtitleError

DEFAULT_CODEX_MODEL = "gpt-6.1-sol"
PROTOCOL_VERSION = 1


class CommandEngine(StructuredEngine):
    backend = "command"

    def __init__(self, command, model, timeout, cancel, reasoning, supports_images=False):
        if not isinstance(command, list) or not command or any(
            not isinstance(arg, str) or "\0" in arg for arg in command
        ) or not command[0].strip():
            raise ValueError("backend_command must be a JSON array starting with an executable.")
        if not isinstance(supports_images, bool):
            raise ValueError("backend_images must be true or false.")
        executable = shutil.which(expanduser(command[0]))
        if executable is None:
            raise ValueError("Adapter executable not found. Check backend_command and its PATH.")
        self.command = (str(Path(executable).absolute()), *command[1:])
        self.supports_images = supports_images
        # Keep adapter drafts and approvals separate from Codex and other
        # commands without putting executable arguments in review reports.
        identity = json.dumps([PROTOCOL_VERSION, self.command, supports_images])
        self.cache_identity = hashlib.sha256(identity.encode()).hexdigest()
        super().__init__(model, timeout, cancel, reasoning)

    def request(self, prompt, output_schema, images=()):
        if images and not self.supports_images:
            raise ValueError("This CLI adapter does not support image attachments.")
        request = {
            "version": PROTOCOL_VERSION,
            "model": self.model,
            "reasoning": self.reasoning,
            "prompt": prompt,
            "schema": output_schema,
            "images": [str(Path(path).absolute()) for path in images],
        }
        with tempfile.TemporaryDirectory(prefix="vlc-subs-adapter-") as directory:
            with self.gate.slot(self.cancel):
                output = run(list(self.command), stdin=json.dumps(request, ensure_ascii=False),
                             cwd=Path(directory), timeout=self.timeout, cancel=self.cancel)
        try:
            return json.loads(output)
        except ValueError as exc:
            raise SubtitleError("CLI adapter returned invalid JSON on stdout.") from exc


def make_engine(config, model_override=None, cancel=None, *, mode="light"):
    backend = config.get("backend", "codex")
    model = model_override if model_override is not None else config.get("model")
    timeout = config.get("timeout", 600)
    reasoning = "low" if mode == "light" else "medium"
    tier = config.get("service_tier", "") if mode == "light" else ""
    if backend == "codex":
        return Codex(config.get("codex", "codex"),
                     DEFAULT_CODEX_MODEL if model is None else model,
                     timeout, cancel, reasoning=reasoning, service_tier=tier)
    if backend == "command":
        return CommandEngine(config.get("backend_command"), model or "", timeout,
                             cancel, reasoning, config.get("backend_images", False))
    raise ValueError(f"Unknown backend {backend!r}. Choose codex or command.")

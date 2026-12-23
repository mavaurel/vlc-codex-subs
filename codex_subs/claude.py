"""Claude Code backend with tool-free, structured subtitle requests."""
from __future__ import annotations

import base64
import json
from pathlib import Path
import shutil
import tempfile

from .engine import StructuredEngine
from .process import run
from .subtitles import SubtitleError

SONNET_MODEL = "claude-sonnet-5-6"


class Claude(StructuredEngine):
    backend = "claude"

    def __init__(self, executable="claude", model=SONNET_MODEL, timeout=600, cancel=None, reasoning="low"):
        resolved = shutil.which(str(Path(executable).expanduser()))
        if not resolved:
            raise FileNotFoundError("Claude Code CLI is not installed or is outside the configured PATH.")
        super().__init__(model or SONNET_MODEL, timeout, cancel, reasoning)
        self.executable = resolved
        self.cache_identity = "claude-code-structured-v1"

    def request(self, prompt, output_schema, images=()):
        argv = [self.executable, "-p", "--model", self.model, "--effort", self.reasoning,
                "--output-format", "json", "--json-schema", json.dumps(output_schema),
                "--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
                "--setting-sources", "", "--settings", '{"disableAllHooks":true}',
                "--disable-slash-commands", "--no-session-persistence"]
        if images:
            content = [{"type": "text", "text": prompt}]
            for path in map(Path, images):
                media_type = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                              ".webp": "image/webp", ".gif": "image/gif"}.get(path.suffix.lower())
                if not media_type:
                    raise ValueError(f"Unsupported Claude image format: {path.suffix}")
                content.append({"type": "image", "source": {"type": "base64", "media_type": media_type,
                                "data": base64.b64encode(path.read_bytes()).decode("ascii")}})
            argv[argv.index("--output-format") + 1] = "stream-json"
            argv += ["--input-format", "stream-json", "--verbose"]
            prompt = json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"
        with tempfile.TemporaryDirectory(prefix="vlc-subs-claude-") as directory:
            with self.gate.slot(self.cancel):
                output = run(argv, stdin=prompt, cwd=Path(directory), timeout=self.timeout, cancel=self.cancel)
        try:
            if images:
                results = [json.loads(line) for line in output.splitlines() if line.strip()]
                result = next((value for value in reversed(results)
                               if isinstance(value, dict) and value.get("type") == "result"), None)
            else:
                result = json.loads(output)
        except (ValueError, UnicodeError) as exc:
            raise SubtitleError("Claude Code returned invalid JSON.") from exc
        if (not isinstance(result, dict) or result.get("type") != "result" or
                result.get("subtype") != "success" or result.get("is_error") or
                not isinstance(result.get("structured_output"), dict)):
            raise SubtitleError("Claude Code returned no successful structured answer.")
        return result["structured_output"]

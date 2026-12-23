"""A small structured request to verify the selected CLI without subtitle data."""
from pathlib import Path
import re
import shutil

from .backends import make_engine
from .process import Cancelled, RateLimited
from .subtitles import SubtitleError


def configured_engine(config, model_override="", mode=None, cancel=None):
    engine = make_engine(config, model_override or config.get("model", ""),
                         cancel, mode=mode or config.get("profile", "light"))
    if engine.backend == "codex":
        if not shutil.which(engine.executable):
            raise FileNotFoundError("Codex CLI is not installed or is outside the configured PATH.")
        name = "Codex CLI"
    elif engine.backend == "claude":
        name = "Claude Code"
    else:
        name = config.get("backend_name") or f"CLI adapter ({Path(engine.command[0]).name})"
    label = f"{name} / {engine.model or 'adapter default model'}"
    return engine, label


def probe(engine):
    engine.timeout = min(engine.timeout, 20)
    if engine.backend == "codex":
        engine.request_attempts = 1
    schema = {
        "type": "object", "properties": {"ok": {"type": "boolean"}},
        "required": ["ok"], "additionalProperties": False,
    }
    response = engine.request('Connection check. Return exactly the JSON object {"ok":true}.', schema)
    if not isinstance(response, dict) or set(response) != {"ok"} or response["ok"] is not True:
        raise SubtitleError("Unexpected connection check response.")


def failure_message(exc, backend):
    """Translate diagnostics without copying provider output or credentials to VLC."""
    hint = ("Run codex login in Terminal." if backend == "codex"
            else "Run claude auth login in Terminal." if backend == "claude"
            else "Sign in or configure credentials in the selected CLI.")
    if isinstance(exc, Cancelled):
        return "Connection check cancelled."
    if isinstance(exc, FileNotFoundError) or str(exc).startswith("Adapter executable not found."):
        return "CLI or adapter executable not found. Check the installation and config.json."
    if isinstance(exc, TimeoutError):
        return "The CLI did not respond before the timeout. Check the service and try again."
    if isinstance(exc, RateLimited):
        return "Rate limited or quota exhausted. Check the provider limits and try again."
    if isinstance(exc, SubtitleError):
        return "The CLI responded without the required JSON. Check the adapter and model."
    diagnostic = str(exc).lower()
    if re.search(r"\b401\b|unauthori[sz]ed|unauthenticated|authentication[_ ](?:error|required|failed)|"
                 r"invalid[_ ]api[_ ]key|invalid credentials|not logged in|login required|"
                 r"no api key|no key found|api[_ ]key.*(?:missing|not set|required)", diagnostic):
        return f"Authorization failed. {hint}"
    if re.search(r"model[_ ]not[_ ]found|model.*(?:does not exist|not available|not supported)", diagnostic):
        return "The configured model is unavailable. Check the model ID and account access."
    if re.search(r"\b403\b|forbidden|permission denied", diagnostic):
        return "Access denied. Check the account permissions for this model."
    if re.search(r"\b429\b|rate limit|insufficient[_ ]quota", diagnostic):
        return "Rate limited or quota exhausted. Check the provider limits and try again."
    if re.search(r"\b50[0234]\b|unable to connect|connection (?:refused|reset)|"
                 r"network (?:error|unreachable)|stream disconnected", diagnostic):
        return "Could not reach the provider. Check the network or service."
    if isinstance(exc, (ValueError, TypeError)):
        return "Invalid CLI configuration. Check the backend, executable and model in config.json."
    return f"The CLI command failed. Check its setup in Terminal. {hint}"

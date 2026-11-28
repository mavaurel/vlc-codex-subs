# Connect a different model CLI

Codex is the built-in backend. For a different CLI, supply a small adapter that
translates the request below into the CLI's flags and returns its structured
response. The same engine is used for VLC jobs and terminal commands.

## VLC configuration

Merge these fields into the installed `config.json`. See the main README for
its location. Use absolute paths for scripts because the adapter runs in a
temporary working directory.

```json
{
  "backend": "command",
  "backend_name": "My CLI",
  "backend_command": ["python3", "/absolute/path/to/adapter.py"],
  "model": "your-model-id",
  "backend_images": false
}
```

The configuration is read when a job starts. The **Model for new translations** field in VLC
still works. An empty model lets the adapter choose its own default.
`backend_name` is an optional display name for VLC. Set
`"backend": "codex"` and restore a Codex model ID to switch back. An existing
Codex installation and account configuration are optional for command mode.

```sh
python3 -m codex_subs translate \
  --source film.en.srt --output film.ru.srt \
  --backend command \
  --backend-command '["python3", "/absolute/path/to/adapter.py"]' \
  --model your-model-id
```

Batch size, timeout, cancellation, review and checkpoint reuse apply to
adapter jobs. Codex Fast mode is specific to the built-in backend. The
`reasoning` field is a hint the adapter may map to its own CLI settings.
Choose a fresh cache if you change a model alias or other settings outside the
plugin's configuration without changing the command or model ID.

## Sign-in and connection check

Sign in under the same OS user that runs VLC. Codex uses the credentials from
`codex login`. A custom adapter uses its own CLI's login, credential store or
environment, or a local model without login. VLC does not provide a credential
form. Keep API keys in the CLI's credential store. Variables exported only in
Terminal may be missing from VLC when it starts from Finder or the Dock.

Open **Model settings → Check connection**. **Default model** reflects the
configuration file. If you enter another model, the check shows that model
immediately and sends a tiny structured request using it. Use
**Check result** if the request is still running. **Connected** confirms that the
CLI returned the expected JSON for that model. This is a text check and does
not test image support. It sends no subtitle or video data and may consume a
small amount of model usage.

## JSON protocol version 1

The adapter receives one UTF-8 JSON object on stdin. For example, an image
transcription request can have this shape:

```json
{
  "version": 1,
  "model": "your-model-id",
  "reasoning": "low",
  "prompt": "Transcribe only the visible subtitle glyphs.",
  "schema": {
    "type": "object",
    "properties": {
      "lines": {"type": "array", "items": {"type": "string"}},
      "uncertain": {"type": "boolean"},
      "note": {"type": "string"}
    },
    "required": ["lines", "uncertain", "note"],
    "additionalProperties": false
  },
  "images": ["/absolute/path/to/crop.png"]
}
```

- Pass the prompt as data to a non-interactive model invocation. Submit the
  provided JSON Schema when supported. Use a model with sufficient context and
  JSON output capability. Disable tool calls and approval prompts.
- Return exactly one JSON object matching `schema` on stdout and exit 0. Send
  diagnostics to stderr and return a nonzero exit code on command failure. If the
  CLI wraps its answer in an event envelope or Markdown, unwrap it in the adapter.
- Keep subprocesses in the adapter's process group so Cancel can stop them.
  The plugin launches the configured executable directly, with no shell parsing.
  Choose a trusted adapter. The adapter and its CLI determine where subtitle data
  is processed and which tools or logs are enabled.
- Set `backend_images` (terminal: `--backend-images`) only if the selected model
  and adapter both accept image attachments. Paths are local and ordered. Without
  vision, local OCR can still supply readable text, and uncertain source images
  are retained when the original-caption fallback is enabled.

Translation and review use different response schemas. Reuse the prompt and
schema supplied in each request. The plugin checks cue IDs, review coverage,
protected formatting, final timestamps and original-caption fallback centrally.

## Example using llm

The bundled [llm_adapter.py](codex_subs/llm_adapter.py) maps the schema to
`llm prompt --schema` and attaches images with `--attachment`. It disables
local LLM prompt logging for these invocations. Install and configure the
`llm` command separately with a model that supports JSON Schema. The adapter
runs as follows:

```json
{
  "backend": "command",
  "backend_name": "llm",
  "backend_command": [
    "python3",
    "/absolute/path/to/vlc-codex-subs/codex_subs/llm_adapter.py",
    "--llm",
    "/absolute/path/to/llm"
  ],
  "model": "your-llm-model-id",
  "backend_images": false
}
```

You can also use the copy of `llm_adapter.py` under the plugin's installed
`app/codex_subs/` directory. For CLI options and model configuration, see the
[llm CLI reference](https://llm.datasette.io/en/stable/help.html).

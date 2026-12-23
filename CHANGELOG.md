# Changelog

## 1.7.9

- Show model settings directly and remove the inactive settings button.
- Avoid displaying long absolute file paths in the completion label.

## 1.7.8

- Add Claude Code and a native model selector with Sonnet 5.6, the configured default, and custom model IDs.
- Keep translation and review structured and tool-free, including image evidence.
- Align the model settings controls with the rest of the dialog.

## 1.7.2

- Label the configured default separately from the entered model and show the
  actual model being checked immediately, before the CLI responds.

## 1.7.1

- Show the configured CLI and model in VLC Model settings.
- Check connection with a short structured request separate from any translation.
- Surface actionable authentication, access, timeout and adapter errors.

## 1.7.0

- Select the built-in Codex backend or a custom CLI adapter for VLC and terminal jobs.
- Versioned JSON protocol for translation, review, and optional image attachments.
- Isolated adapter checkpoints and a bundled example for the `llm` CLI.

## 1.6.3

- Cancel shows immediate feedback and waits for the worker's subprocess cleanup.
- Refresh and retry reconcile a pending cancellation. A new translation cannot
  start from the same dialog until the previous helper has stopped.

## 1.6.2

- Make the preprocessing cancellation test independent of the developer’s local
  Codex model configuration, so the full suite also runs on clean CI machines.

## 1.6.1

First public installation release.

- Source-only installation ZIP with SHA-256 checksum; optional DVD reader is
  built locally and never bundled as an architecture-specific binary.
- macOS `Install.command`, English and Russian installation guides, MIT license
  and third-party dependency notices.
- Fresh install, upgrade, uninstall and release-content regression checks.
- Automated Python/Lua tests on macOS and Linux.

## 1.6.0

- Local DVD folder discovery and bitmap subtitle extraction for a selected title.
- DVD OCR reuses image verification, translation, review and original-image fallback.
- Preserve title identity and chapter timings, including DVD discontinuities.

## 1.5.1

- Cancel stops preprocessing children and clears an abandoned OCR job's stale status.
- Preserve OCR evidence and reviewed checkpoints after cancellation.

## 1.5

- Per-video job history and recovery after switching videos.
- Save completed subtitles beside the video while preserving existing files.
- Up to 15 parallel translation/review batches, shared rate-limit backoff,
  reusable drafts and reviewed checkpoints.
- Conservative repair of uncertain captions; retain the original text or image
  when supplied evidence cannot establish a faithful Russian translation.

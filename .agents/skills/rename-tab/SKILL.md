---
name: rename-tab
description: >-
  Rename the current Antigravity conversation tab to a concise summary of the
  conversation. Use when the user invokes /rename-tab or asks to rename or
  title the current tab or conversation.
compatibility: >-
  Google Antigravity with ConversationService environment variables
  (ANTIGRAVITY_LS_ADDRESS, ANTIGRAVITY_CSRF_TOKEN, ANTIGRAVITY_CONVERSATION_ID)
  and BAML CLI (`baml`, tested with `baml-cli 0.27.0`)
---

# Rename Tab

Rename the active Antigravity conversation to a concise summary of what it covers.

## Prerequisites (BAML CLI)

The helper script [`scripts/rename_tab/baml_src/rename_tab.baml`](./scripts/rename_tab/baml_src/rename_tab.baml) requires the BAML CLI (`baml`, tested with `baml-cli 0.27.0`).

1. **Confirm `baml` is installed**:
   ```bash
   baml --version
   ```
   If `baml --version` fails with a sandbox or `~/.baml` permission error (or `command not found` due to a sandboxed `$HOME` path), retry with `BypassSandbox: true` before concluding `baml` is missing.
2. **If `baml` is missing**, guide the user to install it per the [BAML Quickstart](https://boundaryml.com/quickstart) using the command for their OS, then re-run `baml --version`:
   - **macOS / Linux (Homebrew)**: `brew install baml`
   - **macOS / Linux (install script)**: `curl -fsSL https://pkg.boundaryml.com/install.sh | sh -s`
   - **Arch Linux**: `yay -S baml-bin`
   - **Windows (PowerShell)**: `irm https://pkg.boundaryml.com/install.ps1 | iex`
3. **Sandbox & first-run note**: The first `baml` invocation downloads the toolchain into `~/.baml/` (requiring network access), and every run reads `~/.baml/state.toml`. If a sandboxed terminal blocks `~/.baml` or `localhost` (`failed to connect`, `HTTP 403`, or `Port ... not allowed for HTTP`), re-run the same command with `BypassSandbox: true`.

## Steps

1. **Draft the title**: Summarize the conversation's main topic or outcome in 3–7 words (under 60 characters, title case, no surrounding quotes or trailing punctuation). If the user supplied an explicit title, use it verbatim instead. If the conversation has too little context yet to summarize, ask the user for a title rather than inventing a generic one.
2. **Update the conversation title**: After confirming `baml` is available, run the BAML helper from this skill's directory (for example `.agents/skills/rename-tab/scripts/rename_tab` in a workspace install):
   ```bash
   baml run --project-dir <skill-dir>/scripts/rename_tab -- -- '<title>'
   ```
   Single-quote the title to avoid shell expansion of `$` or backticks in user-supplied titles (escaping any literal single quote as `'\''`). Run sandboxed first, retrying with `BypassSandbox: true` if the sandbox blocks `~/.baml` or `localhost`.
3. **Verify and report**: Confirm the command exits `0` and prints `Renamed <conversation-id> -> <title>`, then report the new title concisely.

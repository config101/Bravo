## Agent skills

### Issue tracker

Issues and specs are tracked as GitHub Issues on `domesticmouse/Bravo` via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five canonical roles (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context repo (`GLOSSARY.md` and `docs/adr/` at the repo root). See `docs/agents/domain.md`.

## Python linting & formatting

- Run `ruff check` and `ruff format --check` on any Python file you create or modify (and `ruff check . && ruff format --check .` before finishing) using the repo-root `ruff.toml`.
- Fix all reported lint and formatting issues before proceeding; do not edit excluded paths (`Bravo-V1.0/`, `.agents/skills/`, `**/*_sklib.py`).
- A `PostToolUse` hook in `.agents/hooks.json` (`.agents/hooks/ruff-on-change.py`) automatically runs `ruff` after `edit_file`/`write_file` on `.py`/`.pyi` files.

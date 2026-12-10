#!/usr/bin/env python3
"""PostToolUse hook: run ruff check and format --check on changed Python files."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def _emit(obj: dict[str, str]) -> int:
    print(json.dumps(obj))
    return 0


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        return _emit({})
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return _emit({})

    if payload.get("error"):
        return _emit({})

    tool_call = payload.get("toolCall") or {}
    args = tool_call.get("args") or {}
    path_str = args.get("Path") or args.get("path")
    if not isinstance(path_str, str) or not path_str:
        return _emit({})

    target = Path(path_str)
    if target.suffix not in {".py", ".pyi"} or not target.is_file():
        return _emit({})

    repo_root = Path(__file__).resolve().parents[2]
    if not (repo_root / "ruff.toml").is_file() and isinstance(payload.get("cwd"), str):
        repo_root = Path(payload["cwd"])

    issues: list[str] = []
    for cmd in (
        ["ruff", "check", "--force-exclude", str(target)],
        ["ruff", "format", "--check", "--force-exclude", str(target)],
    ):
        try:
            res = subprocess.run(
                cmd,
                cwd=repo_root,
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            return _emit({})
        if res.returncode != 0:
            detail = "\n".join(
                part for part in (res.stdout.strip(), res.stderr.strip()) if part
            )
            if detail:
                issues.append(detail)

    if not issues:
        return _emit({})

    combined = "\n\n".join(issues)
    return _emit(
        {
            "overwriteResult": (
                f"Updated {target}, but ruff reported issues — fix before continuing:\n\n{combined}"
            )
        }
    )


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""PostToolUse hook: enforce OKF on every Markdown file Claude writes.

Reads the hook payload on stdin. When the tool touched a `.md` file that is part of an
OKF bundle, it runs okf_validate.py on that file. On violations it exits 2 with the
findings on stderr, which feeds them back to Claude to fix (see the `okf` skill).

Exit codes: 0 = clean / not applicable, 2 = violations reported.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0

    tool = payload.get("tool_name", "")
    if tool not in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        return 0

    tool_input = payload.get("tool_input") or {}
    raw_path = tool_input.get("file_path") or tool_input.get("path")
    if not raw_path:
        return 0
    path = Path(raw_path)
    if path.suffix.lower() != ".md" or not path.is_file():
        return 0

    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "okf_validate.py"), str(path), "--quiet"],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        return 0
    if result.returncode != 1:  # validator itself failed — don't block the session
        return 0

    findings = (result.stdout or "").strip()
    errors = [ln for ln in findings.splitlines() if ": ERROR:" in ln]
    if not errors:
        return 0

    print(
        "This repository uses the Open Knowledge Format (OKF v0.2) for documentation, "
        f"and {path} is not conformant:\n\n" + "\n".join(errors) +
        "\n\nUse the `okf` skill and fix the file before continuing: every non-reserved "
        ".md file needs YAML frontmatter with a non-empty `type` (plus `title` and "
        "`description`); index.md and log.md must carry no frontmatter (the bundle-root "
        'index.md carries only okf_version: "0.2").',
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())

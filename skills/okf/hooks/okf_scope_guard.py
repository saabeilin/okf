#!/usr/bin/env python3
"""PreToolUse hook: keep OKF out of files that are not part of the OKF bundle.

Skills, plugin trees, agent memory and anything under a dot-directory keep their own
Markdown format. This hook blocks a Write/Edit/MultiEdit on such a file when the edit
would turn it into an OKF document: writing a reserved `index.md`/`log.md`, adding
`okf_version`, or adding a top-level `type` together with `title`/`description` to a
file that had no `type` before. Every other edit passes.

Exit codes: 0 = allow, 2 = block (reason on stderr, fed back to the agent).
Fails open: any error allows the tool call.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep installed skill trees free of __pycache__

HOOK = Path(__file__).resolve()
SKILL_ID = "okf"
TOOLS = ("Write", "Edit", "MultiEdit")


def find_scripts() -> Path | None:
    """Locate the skill's scripts/ directory.

    Copied from okf_md_hook.py on purpose: ACR installs each hook alone in
    .<agent>/hooks/acr__<owner>__<repo>__<hook-id>/, so hooks cannot share a module.
    In the source tree (and tessl or copied installs) the hook sits in <skill>/hooks/.
    """
    candidates = [HOOK.parent.parent / "scripts"]
    prefix, sep, _ = HOOK.parent.name.rpartition("__")
    if sep and prefix.startswith("acr__"):
        candidates.append(HOOK.parents[2] / "skills" / f"{prefix}__{SKILL_ID}" / "scripts")
    return next((c for c in candidates if (c / "okf_common.py").is_file()), None)


def apply_edit(text: str, old: str, new: str, replace_all: bool) -> str | None:
    if old == "":  # creating a file: the new text is the whole content
        return new if text == "" else None
    if old not in text:
        return None
    return text.replace(old, new) if replace_all else text.replace(old, new, 1)


def text_after(tool: str, tool_input: dict, before: str | None) -> str | None:
    """Content the file would have after the tool call, or None when unknown."""
    if tool == "Write":
        content = tool_input.get("content")
        return content if isinstance(content, str) else None
    edits = tool_input.get("edits") if tool == "MultiEdit" else [tool_input]
    if not isinstance(edits, list):
        return None
    text = before if before is not None else ""  # a missing file starts empty
    for edit in edits:
        if not isinstance(edit, dict):
            return None
        text = apply_edit(text, edit.get("old_string", ""), edit.get("new_string", ""),
                          bool(edit.get("replace_all")))
        if text is None:
            return None  # the tool will fail on its own
    return text


def decide(payload: dict) -> str | None:
    """Return the block message, or None to allow."""
    tool = payload.get("tool_name", "")
    if tool not in TOOLS:
        return None
    tool_input = payload.get("tool_input") or {}
    raw_path = tool_input.get("file_path") or tool_input.get("path")
    if not raw_path:
        return None
    path = Path(raw_path)
    if not path.is_absolute():
        path = Path(payload.get("cwd") or ".") / path
    if path.suffix.lower() != ".md":
        return None

    scripts = find_scripts()
    if scripts is None:
        return None
    sys.path.insert(0, str(scripts))
    from okf_common import (  # noqa: E402
        RESERVED, Scope, find_root, normalize, okf_markers, top_level_keys,
    )

    path = normalize(path)
    root = find_root(path)
    scope = Scope(root)
    exclusion = scope.file_exclusion(path)
    if exclusion is None:
        return None

    try:
        before = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
    except OSError:
        before = None
    after = text_after(tool, tool_input, before)
    if after is None and path.name not in RESERVED:
        return None
    markers = okf_markers(path.name, top_level_keys(before), top_level_keys(after))
    if not markers:
        return None
    rel = scope.show(path)
    return (
        f"OKF guard: {rel} is outside the OKF bundle ({exclusion}), and this edit would "
        f"add {', '.join(markers)}. Files outside the bundle keep their own format: do "
        "not add OKF frontmatter or create index.md/log.md there. Make the edit without "
        "the OKF parts. Check a path with `okf_validate.py --in-scope <path>`."
    )


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        message = decide(payload) if isinstance(payload, dict) else None
    except Exception:  # fail open: a broken guard must never wedge a session
        return 0
    if message is None:
        return 0
    print(message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())

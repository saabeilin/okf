"""Shared helpers for the OKF scripts: ignore handling and frontmatter parsing.

Stdlib-only. Uses PyYAML when importable, and falls back to a tolerant line parser
that recovers top-level scalar keys, inline flow mappings and simple block lists.
"""
from __future__ import annotations

import fnmatch
import os
import re
from pathlib import Path

try:  # optional
    import yaml  # type: ignore
except Exception:  # pragma: no cover - yaml is optional
    yaml = None

RESERVED = {"index.md", "log.md"}

DEFAULT_IGNORES = [
    "README.md", "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE.md",
    "CODE_OF_CONDUCT.md", "SECURITY.md", "AGENTS.md", "CLAUDE.md",
    ".github/**", ".claude/**", ".agents/**", ".tessl/**", ".idea/**", ".vscode/**",
    ".copilot/**", ".cursor/**", ".gemini/**", ".windsurf/**", "graphify-out/**",
    "node_modules/**", "vendor/**", ".venv/**", "venv/**", "target/**",
    "build/**", "dist/**", "site-packages/**", ".git/**",
]

# Any ISO 8601 date, with or without a time part.
ISO_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2}))?$"
)
# Datetime-valued keys (`generated.at`, `verified[].at`, `sources[].last_modified`,
# `usage_window`) MUST carry a time and an explicit UTC offset.
ISO_INSTANT_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})$"
)
ACTOR_RE = re.compile(r"^(human:[\w.@-]+|process:[\w.@-]+|[\w.-]+/[\w.:-]+)$")
DATE_HEADING_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s*$")
STATUSES = {"draft", "stable", "deprecated"}


def find_root(start: Path) -> Path:
    """Bundle root: nearest ancestor with .git, .okfignore or a root index.md."""
    start = start if start.is_dir() else start.parent
    for candidate in [start, *start.parents]:
        if (candidate / ".git").exists() or (candidate / ".okfignore").exists():
            return candidate
    for candidate in [start, *start.parents]:
        if (candidate / "index.md").exists():
            return candidate
    return start


def load_ignores(root: Path) -> list[str]:
    patterns = list(DEFAULT_IGNORES)
    ignore_file = root / ".okfignore"
    if ignore_file.is_file():
        for line in ignore_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                patterns.append(line)
    return patterns


def is_ignored(path: Path, root: Path, patterns: list[str]) -> bool:
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return False
    for pattern in patterns:
        pattern = pattern.rstrip("/")
        if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(rel, pattern + "/**"):
            return True
        if any(fnmatch.fnmatch(part, pattern) for part in rel.split("/")[:-1]):
            return True
    return False


def iter_markdown(target: Path, root: Path, patterns: list[str], recurse: bool = True):
    if target.is_file():
        if target.suffix == ".md" and not is_ignored(target, root, patterns):
            yield target
        return
    walker = target.rglob("*.md") if recurse else target.glob("*.md")
    for path in sorted(walker):
        if not is_ignored(path, root, patterns):
            yield path


def split_frontmatter(text: str) -> tuple[str | None, int]:
    """Return (raw frontmatter block or None, 1-based line where the body starts)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, 1
    for i in range(1, len(lines)):
        if lines[i].strip() in ("---", "..."):
            return "\n".join(lines[1:i]), i + 2
    return None, 1  # unterminated


def _coerce(value: str):
    value = value.strip()
    if not value:
        return None
    if value[0] in "\"'" and value[-1] == value[0] and len(value) > 1:
        return value[1:-1]
    if value.startswith("{") and value.endswith("}"):
        out = {}
        for item in re.split(r",(?![^\[]*\])", value[1:-1]):
            if ":" in item:
                k, v = item.split(":", 1)
                out[k.strip()] = _coerce(v)
        return out
    if value.startswith("[") and value.endswith("]"):
        return [_coerce(v) for v in value[1:-1].split(",") if v.strip()]
    return value


def parse_frontmatter(raw: str):
    """Return a dict, or raise ValueError when the block cannot be parsed at all."""
    if yaml is not None:
        try:
            data = yaml.safe_load(raw)
        except Exception as exc:  # malformed YAML
            raise ValueError(str(exc).splitlines()[0]) from exc
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise ValueError("frontmatter is not a mapping")
        return data
    return _fallback_parse(raw)


def _fallback_parse(raw: str) -> dict:
    data: dict = {}
    key = None
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t", "-")):
            if key is None:
                continue
            stripped = line.strip()
            if stripped.startswith("- "):
                data.setdefault(key, [])
                if isinstance(data[key], list):
                    data[key].append(_coerce(stripped[2:]))
            continue
        match = re.match(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$", line)
        if not match:
            raise ValueError(f"cannot parse line: {line[:60]!r}")
        key, value = match.group(1), match.group(2)
        value = value.strip()
        for opener, closer in (("{", "}"), ("[", "]")):
            if value.startswith(opener) and not value.endswith(closer):
                raise ValueError(f"unbalanced {opener}{closer} in `{key}`")
        data[key] = _coerce(value)
    return data


def frontmatter_of(path: Path):
    """Return (data|None, error|None, body_line). data is None when absent."""
    text = path.read_text(encoding="utf-8", errors="replace")
    raw, body_line = split_frontmatter(text)
    if raw is None:
        return None, None, body_line
    try:
        return parse_frontmatter(raw), None, body_line
    except ValueError as exc:
        return None, str(exc), body_line


def first_sentence(text: str) -> str:
    text = " ".join(text.split())
    match = re.match(r"^(.{0,240}?[.!?])(\s|$)", text)
    return match.group(1) if match else text[:240]

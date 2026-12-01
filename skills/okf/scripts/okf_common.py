"""Shared helpers for the OKF scripts: bundle scope, frontmatter parsing, OKF markers.

Stdlib-only. Uses PyYAML when importable, and falls back to a tolerant line parser
that recovers top-level scalar keys, inline flow mappings and simple block lists.
"""
from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

try:  # optional
    import yaml  # type: ignore
except Exception:  # pragma: no cover - yaml is optional
    yaml = None

RESERVED = {"index.md", "log.md"}

DEFAULT_IGNORES = [
    "README.md", "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE.md",
    "CODE_OF_CONDUCT.md", "SECURITY.md", "AGENTS.md", "CLAUDE.md",
    # Dot-directories (.claude/, .github/, .venv/, ...) need no entry: Scope excludes
    # every path with a segment starting with "." before patterns are consulted.
    "graphify-out/**", "node_modules/**", "vendor/**", "venv/**", "target/**",
    "build/**", "dist/**", "site-packages/**",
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


def normalize(path: Path) -> Path:
    """Absolute, `..`-free path that keeps symlinks in place.

    Scope rules look at the path as the agent sees it: `.claude/memory` stays a
    dot-directory even when it is a symlink to somewhere outside the repo.
    """
    return Path(os.path.normpath(os.path.abspath(path)))


def match_pattern(rel: str, patterns: list[str]) -> str | None:
    """First ignore pattern that matches the root-relative posix path `rel`."""
    dirs = rel.split("/")[:-1]
    for raw in patterns:
        pattern = raw.rstrip("/")
        if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(rel, pattern + "/**"):
            return raw
        if any(fnmatch.fnmatch(part, pattern) for part in dirs):
            return raw
    return None


def is_ignored(path: Path, root: Path, patterns: list[str]) -> bool:
    """Pattern-only check, kept for callers outside this package."""
    try:
        rel = normalize(path).relative_to(normalize(root)).as_posix()
    except ValueError:
        return False
    return match_pattern(rel, patterns) is not None


SKILL_MARKER = "SKILL.md"
PLUGIN_FILE_MARKERS = ("tile.json", "agent-plugin.yaml")
PLUGIN_DIR_MARKERS = (".claude-plugin",)


@dataclass(frozen=True)
class Exclusion:
    """Why a path is outside the OKF bundle."""

    rule: str  # dot-directory | ignore-pattern | skill-marker | plugin-marker
    #            | git-ignored | not-markdown
    detail: str

    def __str__(self) -> str:
        return f"{self.rule}: {self.detail}"


class Scope:
    """The single answer to "is this file part of the OKF bundle?".

    Rules run in order on the path relative to `root`, and the first match names the
    reason: dot segment, ignore pattern (defaults + .okfignore), skill marker (a
    SKILL.md in the file's directory or any ancestor up to and including the root),
    plugin marker (tile.json, agent-plugin.yaml or .claude-plugin/ in an ancestor
    strictly below the root), and finally git-ignored.

    Paths are compared without resolving symlinks (see `normalize`); a path given in
    resolved form is matched against the resolved root as a fallback.
    """

    def __init__(self, root: Path, patterns: list[str] | None = None) -> None:
        self.root = normalize(root)
        self._real_root = self.root.resolve()
        self.patterns = load_ignores(self.root) if patterns is None else patterns
        self._marker_cache: dict[Path, Exclusion | None] = {}
        self._git_cache: dict[Path, bool] = {}

    # -- path helpers -------------------------------------------------------------

    def _rel(self, path: Path) -> tuple[Path, tuple[str, ...]] | None:
        """(path re-anchored on self.root, its parts below the root), or None."""
        path = normalize(path)
        for base in (self.root, self._real_root):
            try:
                parts = path.relative_to(base).parts
            except ValueError:
                continue
            return self.root.joinpath(*parts), parts
        return None

    def show(self, path: Path) -> str:
        found = self._rel(path)
        return "/".join(found[1]) if found and found[1] else str(path)

    def _dir_marker(self, directory: Path, rel: str) -> Exclusion | None:
        """Marker found in `directory` itself (not its ancestors)."""
        if directory in self._marker_cache:
            return self._marker_cache[directory]
        found = None
        if (directory / SKILL_MARKER).is_file():
            found = Exclusion("skill-marker", f"{rel}/{SKILL_MARKER}" if rel else SKILL_MARKER)
        elif rel:  # plugin manifests count only below the root
            for name in PLUGIN_FILE_MARKERS:
                if (directory / name).is_file():
                    found = Exclusion("plugin-marker", f"{rel}/{name}")
                    break
            else:
                for name in PLUGIN_DIR_MARKERS:
                    if (directory / name).is_dir():
                        found = Exclusion("plugin-marker", f"{rel}/{name}/")
                        break
        self._marker_cache[directory] = found
        return found

    def _markers(self, dir_parts: tuple[str, ...]) -> Exclusion | None:
        """Outermost marker on the root..directory chain; a skill wins over a plugin."""
        plugin = None
        directory = self.root
        for depth in range(len(dir_parts) + 1):
            if depth:
                directory = directory / dir_parts[depth - 1]
            found = self._dir_marker(directory, "/".join(dir_parts[:depth]))
            if found is None:
                continue
            if found.rule == "skill-marker":
                return found
            plugin = plugin or found
        return plugin

    def _static(self, parts: tuple[str, ...], is_dir: bool) -> Exclusion | None:
        """Rules 1-4 on root-relative parts."""
        for part in parts:
            if part.startswith("."):
                return Exclusion("dot-directory", part)
        if parts:
            rel = "/".join(parts) + ("/x.md" if is_dir else "")
            pattern = match_pattern(rel, self.patterns)
            if pattern is not None:
                return Exclusion("ignore-pattern", pattern)
        dir_parts = parts if is_dir else parts[:-1]
        found = self._markers(dir_parts)
        if found is not None:
            return found
        if not is_dir and parts and parts[-1] == SKILL_MARKER:
            return Exclusion("skill-marker", "/".join(parts))
        return None

    # -- public API ---------------------------------------------------------------

    def dir_exclusion(self, directory: Path) -> Exclusion | None:
        """Rules 1-4 for a directory (git is checked per file)."""
        found = self._rel(directory)
        return None if found is None else self._static(found[1], is_dir=True)

    def _static_file_exclusion(self, path: Path) -> Exclusion | None:
        if not path.name.endswith(".md"):
            return Exclusion("not-markdown", path.name)
        found = self._rel(path)
        return None if found is None else self._static(found[1], is_dir=False)

    def file_exclusion(self, path: Path) -> Exclusion | None:
        """Why `path` is outside the bundle, or None when it is in scope.

        `path` need not exist: the guard asks about files that are about to be written.
        """
        found = self._static_file_exclusion(path)
        if found is not None:
            return found
        if normalize(path) in self.git_ignored([path]):
            return Exclusion("git-ignored", self.show(path))
        return None

    def in_scope(self, path: Path) -> bool:
        return self.file_exclusion(path) is None

    def git_ignored(self, paths) -> set[Path]:
        """Subset of `paths` (normalized) that git ignores. Empty when git cannot answer.

        Results are cached, so calling this once with a whole walk's files makes every
        later `file_exclusion` on those files free of subprocesses.
        """
        normalized = [normalize(p) for p in paths]
        todo = list(dict.fromkeys(p for p in normalized if p not in self._git_cache))
        if todo:
            hits = self._check_ignore(todo)
            if hits is None and len(todo) > 1:
                # One bad path (e.g. inside a submodule or behind a symlink) fails the
                # whole batch with exit 128; fall back to asking per path.
                hits = set()
                for p in todo:
                    hits |= self._check_ignore([p]) or set()
            for p in todo:
                self._git_cache[p] = p in (hits or set())
        return {p for p in normalized if self._git_cache.get(p)}

    def _check_ignore(self, paths: list[Path]) -> set[Path] | None:
        """Ignored subset of `paths`, or None when git failed for this batch."""
        payload = "\0".join(str(p) for p in paths) + "\0"
        try:
            result = subprocess.run(
                ["git", "-C", str(self.root), "check-ignore", "--stdin", "-z"],
                input=payload.encode(), capture_output=True, timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if result.returncode not in (0, 1):  # 128: not a work tree, bad path, ...
            return None
        out = set()
        for item in result.stdout.decode(errors="replace").split("\0"):
            if item:
                candidate = Path(item)
                out.add(normalize(candidate if candidate.is_absolute() else self.root / candidate))
        return out

    def iter_markdown(self, target: Path, recurse: bool = True):
        """In-scope .md files under `target` (or `target` itself), sorted.

        Excluded directories are pruned before descending, and git is asked once for
        all candidate files.
        """
        target = normalize(target)
        if target.is_file():
            if self.in_scope(target):
                yield target
            return
        if self.dir_exclusion(target) is not None:
            return
        candidates: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(target):
            current = Path(dirpath)
            if recurse:
                dirnames[:] = sorted(
                    d for d in dirnames if self.dir_exclusion(current / d) is None
                )
            else:
                dirnames[:] = []
            for name in filenames:
                path = current / name
                if self._static_file_exclusion(path) is None:
                    candidates.append(path)
        ignored = self.git_ignored(candidates)
        yield from sorted(p for p in candidates if p not in ignored)


def iter_markdown(target: Path, root: Path, patterns: list[str], recurse: bool = True):
    """Backward-compatible wrapper around Scope.iter_markdown."""
    yield from Scope(root, patterns).iter_markdown(target, recurse)


FRONTMATTER_KEY_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*:")


def top_level_keys(text: str | None) -> set[str] | None:
    """Top-level keys of the frontmatter block in `text`, or None when it has none.

    Regex-based on purpose: it still answers for half-written or unparseable YAML, and
    indented (nested) keys such as `metadata.type` never appear.
    """
    if text is None:
        return None
    raw, _ = split_frontmatter(text)
    if raw is None:
        return None
    keys = set()
    for line in raw.splitlines():
        match = FRONTMATTER_KEY_RE.match(line)
        if match:
            keys.add(match.group(1))
    return keys


def okf_markers(name: str, before: set[str] | None, after: set[str] | None) -> list[str]:
    """OKF shapes an edit introduces. `before=None` means no frontmatter before."""
    markers = []
    if name in RESERVED:
        markers.append(f"reserved file name {name}")
    prior = before or set()
    now = after or set()
    if "okf_version" in now and "okf_version" not in prior:
        markers.append("okf_version key")
    if "type" in now and "type" not in prior and ({"title", "description"} & (now - prior)):
        markers.append("new type + title/description keys")
    return markers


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

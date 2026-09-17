#!/usr/bin/env python3
"""Validate a repository (or a single file) against OKF v0.2 + house rules.

Usage:
  okf_validate.py [PATH ...] [--strict] [--quiet] [--no-links]

Exit 0 when conformant, 1 when any ERROR (or, with --strict, any WARN) is reported.
Spec: https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/main/SPEC.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep installed skill trees free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parent))
from okf_common import (  # noqa: E402
    ACTOR_RE, DATE_HEADING_RE, ISO_INSTANT_RE, RESERVED, STATUSES,
    find_root, frontmatter_of, is_ignored, iter_markdown, load_ignores,
)

LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


class Report:
    def __init__(self, root: Path | None = None) -> None:
        self.errors = []
        self.warnings = []
        self.root = root

    def _show(self, path: Path) -> str:
        if self.root is None:
            return str(path)
        try:
            return path.resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return str(path)

    def error(self, path: Path, line: int, message: str) -> None:
        self.errors.append(f"{self._show(path)}:{line}: ERROR: {message}")

    def warn(self, path: Path, line: int, message: str) -> None:
        self.warnings.append(f"{self._show(path)}:{line}: WARN: {message}")


def check_actor(rep: Report, path: Path, field: str, entry) -> None:
    if not isinstance(entry, dict):
        rep.warn(path, 1, f"`{field}` should be a mapping with `by` and `at`")
        return
    by, at = entry.get("by"), entry.get("at")
    if not by:
        rep.warn(path, 1, f"`{field}` is missing `by`")
    elif not ACTOR_RE.match(str(by)):
        rep.warn(path, 1, f"`{field}.by` {by!r} is not <producer>/<version>, "
                          "human:<id> or process:<id>")
    if not at:
        rep.warn(path, 1, f"`{field}` is missing `at`")
    elif not ISO_INSTANT_RE.match(at.isoformat() if hasattr(at, "isoformat") else str(at)):
        rep.warn(path, 1, f"`{field}.at` {at!r} is not ISO 8601 with a UTC offset")


def check_concept(rep: Report, path: Path, data: dict) -> None:
    doc_type = data.get("type")
    if doc_type is None or str(doc_type).strip() == "":
        rep.error(path, 1, "frontmatter has no non-empty `type` (OKF §11.2)")
    for field in ("title", "description"):
        if not str(data.get(field) or "").strip():
            rep.warn(path, 1, f"missing recommended `{field}`")
    if "okf_version" in data:
        rep.error(path, 1, "`okf_version` may only appear in the bundle-root index.md")
    tags = data.get("tags")
    if tags is not None and not isinstance(tags, list):
        rep.warn(path, 1, "`tags` should be a YAML list of strings")
    status = data.get("status")
    if status is not None and str(status) not in STATUSES:
        rep.warn(path, 1, f"`status` {status!r} is not draft|stable|deprecated")
    if "generated" in data:
        check_actor(rep, path, "generated", data["generated"])
    verified = data.get("verified")
    if verified is not None:
        entries = verified if isinstance(verified, list) else [verified]
        for entry in entries:
            check_actor(rep, path, "verified", entry)
    for field in ("stale_after",):
        value = data.get(field)
        if value is None:
            continue
        text = value.isoformat() if hasattr(value, "isoformat") else str(value)
        if not ISO_INSTANT_RE.match(text):
            rep.warn(path, 1, f"`{field}` {text!r} is not ISO 8601 with a UTC offset")
        else:
            try:
                when = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
                if when.tzinfo is None:
                    when = when.replace(tzinfo=dt.timezone.utc)
                if when <= dt.datetime.now(dt.timezone.utc):
                    rep.warn(path, 1, f"`stale_after` {text} has passed — review the doc")
            except ValueError:
                pass
    sources = data.get("sources")
    if sources is not None:
        if not isinstance(sources, list):
            rep.warn(path, 1, "`sources` should be a list of mappings")
        else:
            for source in sources:
                if not isinstance(source, dict):
                    continue
                if not source.get("id"):
                    rep.warn(path, 1, "every `sources[]` entry needs a stable `id`")
                stamp = source.get("last_modified")
                if stamp is not None:
                    text = stamp.isoformat() if hasattr(stamp, "isoformat") else str(stamp)
                    if not ISO_INSTANT_RE.match(text):
                        rep.warn(path, 1, f"`sources[].last_modified` {text!r} is not "
                                          "ISO 8601 with a UTC offset")


def check_index(rep: Report, path: Path, root: Path, is_bundle_root: bool) -> None:
    data, err, _ = frontmatter_of(path)
    if err:
        rep.error(path, 1, f"unparseable frontmatter: {err}")
    elif data is not None:
        extra = set(data) - {"okf_version"}
        if not is_bundle_root:
            rep.error(path, 1, "index.md must not carry frontmatter (OKF §8)")
        elif extra:
            rep.error(path, 1, "bundle-root index.md may only carry `okf_version`; "
                               f"found {sorted(extra)}")
        elif str(data.get("okf_version")) != "0.2":
            rep.warn(path, 1, f"`okf_version` is {data.get('okf_version')!r}, expected \"0.2\"")
    elif is_bundle_root:
        rep.warn(path, 1, 'bundle-root index.md should declare okf_version: "0.2"')

    text = path.read_text(encoding="utf-8", errors="replace")
    if not re.search(r"^#\s+\S", text, re.M):
        rep.warn(path, 1, "index.md should group entries under at least one `#` heading")
    if not re.search(r"^\s*[*-]\s+\[", text, re.M):
        rep.warn(path, 1, "index.md has no `* [Title](url) - description` entries")


def check_log(rep: Report, path: Path) -> None:
    data, err, _ = frontmatter_of(path)
    if err:
        rep.error(path, 1, f"unparseable frontmatter: {err}")
    elif data is not None:
        rep.error(path, 1, "log.md must not carry frontmatter (OKF §9)")
    dates: list[str] = []
    for lineno, line in enumerate(
        path.read_text(encoding="utf-8", errors="replace").splitlines(), 1
    ):
        if line.startswith("## "):
            match = DATE_HEADING_RE.match(line)
            if not match:
                rep.error(path, lineno,
                          "log.md `##` headings must be ISO 8601 YYYY-MM-DD (OKF §9)")
            else:
                dates.append(match.group(1))
    if dates and dates != sorted(dates, reverse=True):
        rep.warn(path, 1, "log.md entries should be newest-first")


def check_links(rep: Report, path: Path, root: Path) -> None:
    in_fence = False
    for lineno, line in enumerate(
        path.read_text(encoding="utf-8", errors="replace").splitlines(), 1
    ):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for target in LINK_RE.findall(line):
            if re.match(r"^(?:[a-z][a-z0-9+.-]*:|//|#|mailto:)", target):
                continue
            clean = target.split("#", 1)[0].split("?", 1)[0]
            if not clean:
                continue
            resolved = (root / clean.lstrip("/")) if clean.startswith("/") \
                else (path.parent / clean)
            if not resolved.exists():
                rep.warn(path, lineno, f"broken link: {target}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate docs against OKF v0.2.")
    parser.add_argument("paths", nargs="*", default=["."])
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings as errors")
    parser.add_argument("--quiet", action="store_true",
                        help="print findings only, no summary")
    parser.add_argument("--no-links", action="store_true",
                        help="skip cross-link resolution")
    parser.add_argument("--root", help="override the bundle root")
    args = parser.parse_args()

    targets = [Path(p) for p in (args.paths or ["."])]
    missing = [t for t in targets if not t.exists()]
    if missing:
        print(f"okf_validate: no such path: {missing[0]}", file=sys.stderr)
        return 2

    root = Path(args.root).resolve() if args.root else find_root(targets[0].resolve())
    patterns = load_ignores(root)
    rep = Report(root)
    checked = 0
    dirs_with_concepts: set[Path] = set()

    for target in targets:
        for path in iter_markdown(target, root, patterns):
            checked += 1
            name = path.name
            if name in RESERVED:
                if name == "index.md":
                    check_index(rep, path, root,
                                path.resolve().parent == root.resolve())
                else:
                    check_log(rep, path)
            else:
                data, err, _ = frontmatter_of(path)
                if err:
                    rep.error(path, 1, f"unparseable YAML frontmatter: {err}")
                elif data is None:
                    rep.error(path, 1, "no YAML frontmatter block — every non-reserved "
                                       ".md file needs one (OKF §11.1)")
                else:
                    check_concept(rep, path, data)
                dirs_with_concepts.add(path.parent)
            if not args.no_links:
                check_links(rep, path, root)

    root_index = root / "index.md"
    if not root_index.exists() and not is_ignored(root_index, root, patterns):
        rep.error(root_index, 1, "bundle root has no index.md (house rule)")
    for directory in sorted(dirs_with_concepts):
        if not (directory / "index.md").exists():
            rep.warn(directory / "index.md", 1,
                     "directory holds concept documents but has no index.md")

    for line in rep.errors + rep.warnings:
        print(line)
    failed = bool(rep.errors) or (args.strict and bool(rep.warnings))
    if not args.quiet:
        print(f"\nokf: bundle root {root}; {checked} file(s) checked; "
              f"{len(rep.errors)} error(s), {len(rep.warnings)} warning(s) — "
              f"{'FAIL' if failed else 'OK'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

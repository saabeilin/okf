#!/usr/bin/env python3
"""Generate or refresh OKF `index.md` files.

Usage:
  okf_index.py [PATH] [--no-recurse] [--dry-run] [--title TEXT]

For each directory it writes an index.md listing the directory's concept documents and
its subdirectories, using each document's frontmatter `title`/`description`. Existing
section headings are preserved for links that still resolve, so hand-authored grouping
survives a refresh. The bundle-root index.md keeps `okf_version: "0.2"` frontmatter.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep installed skill trees free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parent))
from okf_common import (  # noqa: E402
    RESERVED, find_root, first_sentence, frontmatter_of, is_ignored, load_ignores,
)

ENTRY_RE = re.compile(r"^\s*[*-]\s+\[[^\]]*\]\(([^)\s]+)\)\s*(?:-\s*(.*))?$")
DOC_SECTION = "Documents"
DIR_SECTION = "Subdirectories"


def describe(path: Path) -> tuple[str, str]:
    """(title, description) for a concept document."""
    data, _, _ = frontmatter_of(path)
    data = data or {}
    title = str(data.get("title") or "").strip()
    description = str(data.get("description") or "").strip()
    if not title or not description:
        text = path.read_text(encoding="utf-8", errors="replace")
        body = text.split("---", 2)[-1] if text.startswith("---") else text
        if not title:
            heading = re.search(r"^#\s+(.+)$", body, re.M)
            title = heading.group(1).strip() if heading else path.stem.replace("-", " ").title()
        if not description:
            for para in re.split(r"\n\s*\n", body):
                para = para.strip()
                if para and not para.startswith(("#", "```", "|", "<!--")):
                    description = first_sentence(para)
                    break
    return title, description


def existing_h1(index: Path) -> str:
    """The current H1 of an index.md, so a hand-edited title survives a refresh."""
    if not index.is_file():
        return ""
    match = re.search(r"^#\s+(.+)$", index.read_text(encoding="utf-8", errors="replace"), re.M)
    return match.group(1).strip() if match else ""


def existing_entries(index: Path) -> dict[str, tuple[str, str]]:
    """link target -> (section heading, description) from a previous index.md.

    Lets hand-authored grouping and hand-written descriptions survive a refresh.
    """
    if not index.is_file():
        return {}
    mapping: dict[str, tuple[str, str]] = {}
    section = ""
    for line in index.read_text(encoding="utf-8", errors="replace").splitlines():
        heading = re.match(r"^#+\s+(.+)$", line)
        if heading:
            section = heading.group(1).strip()
            continue
        entry = ENTRY_RE.match(line)
        if entry:
            mapping[entry.group(1)] = (section, (entry.group(2) or "").strip())
    return mapping


def build(directory: Path, root: Path, patterns: list[str], title: str | None) -> str:
    index = directory / "index.md"
    previous = existing_entries(index)
    sections: dict[str, list[str]] = {}

    def add(section: str, line: str) -> None:
        sections.setdefault(section, []).append(line)

    for doc in sorted(directory.glob("*.md")):
        if doc.name in RESERVED or is_ignored(doc, root, patterns):
            continue
        doc_title, description = describe(doc)
        link = doc.name
        prior_section, prior_description = previous.get(link, ("", ""))
        description = description or prior_description
        line = f"* [{doc_title}]({link})" + (f" - {description}" if description else "")
        add(prior_section or DOC_SECTION, line)

    for sub in sorted(p for p in directory.iterdir() if p.is_dir()):
        if is_ignored(sub / "x.md", root, patterns) or sub.name.startswith("."):
            continue
        has_docs = any(
            not is_ignored(md, root, patterns) and md.name not in RESERVED
            for md in sub.rglob("*.md")
        )
        if not has_docs:
            continue
        link = f"{sub.name}/"
        prior_section, description = previous.get(link, ("", ""))
        line = f"* [{link}]({link})" + (f" - {description}" if description else "")
        add(prior_section or DIR_SECTION, line)

    if not sections:
        return ""

    is_root = directory.resolve() == root.resolve()
    out: list[str] = []
    if is_root:
        out += ["---", 'okf_version: "0.2"', "---", ""]
    heading = title or existing_h1(index) or (
        f"{root.name} Knowledge Bundle" if is_root
        else f"{directory.name.replace('-', ' ').title()}")
    out += [f"# {heading}", ""]
    ordered = [s for s, _ in previous.values() if s in sections]
    seen: list[str] = []
    for section in ordered + [DOC_SECTION, DIR_SECTION] + sorted(sections):
        if section in sections and section not in seen:
            seen.append(section)
    for section in seen:
        if section != heading:
            out += [f"## {section}", ""]
        out += sections[section] + [""]
    return "\n".join(out).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate OKF index.md files.")
    parser.add_argument("path", nargs="?", default=".")
    parser.add_argument("--no-recurse", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--title", help="H1 for the generated index (single directory)")
    parser.add_argument("--root", help="override the bundle root")
    args = parser.parse_args()

    start = Path(args.path).resolve()
    if not start.is_dir():
        start = start.parent
    root = Path(args.root).resolve() if args.root else find_root(start)
    patterns = load_ignores(root)

    directories = [start]
    if not args.no_recurse:
        directories += [
            d for d in sorted(start.rglob("*"))
            if d.is_dir() and not d.name.startswith(".")
            and not is_ignored(d / "x.md", root, patterns)
        ]
    # deepest first: a parent index renders after the children it links to exist
    directories.sort(key=lambda d: len(d.parts), reverse=True)

    written = 0
    for directory in directories:
        content = build(directory, root, patterns, args.title if directory == start else None)
        if not content:
            continue
        index = directory / "index.md"
        if index.is_file() and index.read_text(encoding="utf-8") == content:
            continue
        print(f"{'would write' if args.dry_run else 'wrote'} {index}")
        if not args.dry_run:
            index.write_text(content, encoding="utf-8")
        written += 1
    if not written:
        print("okf_index: nothing to do")
    return 0


if __name__ == "__main__":
    sys.exit(main())

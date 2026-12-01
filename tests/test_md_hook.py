from __future__ import annotations

import json

from conftest import run_script


def hook(path) -> int:
    payload = {"tool_name": "Write", "tool_input": {"file_path": str(path)}}
    return run_script("okf_md_hook.py", stdin=json.dumps(payload)).returncode


def test_out_of_scope_file_passes_in_unmigrated_repo(repo):
    path = repo.write(".claude/memory.md", "no frontmatter\n")
    assert hook(path) == 0


def test_out_of_scope_skill_file_passes(repo):
    repo.write("skills/s/SKILL.md", "---\nname: s\n---\n")
    assert hook(repo.write("skills/s/notes.md", "plain\n")) == 0


def test_in_scope_file_without_frontmatter_is_blocked(repo):
    repo.write("index.md", '---\nokf_version: "0.2"\n---\n# R\n\n* [a](docs/a.md) - D.\n')
    assert hook(repo.write("docs/a.md", "# A\n")) == 2

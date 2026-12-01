from __future__ import annotations

import json

from conftest import run_script

OKF_DOC = "---\ntype: Reference\ntitle: R\ndescription: D.\n---\n# R\n"


def guard(payload) -> tuple[int, str]:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    result = run_script("okf_scope_guard.py", stdin=text)
    return result.returncode, result.stderr


def write(path, content):
    return {"tool_name": "Write", "tool_input": {"file_path": str(path), "content": content}}


def edit(path, old, new, replace_all=False):
    return {"tool_name": "Edit", "tool_input": {
        "file_path": str(path), "old_string": old, "new_string": new,
        "replace_all": replace_all}}


def test_blocks_index_md_in_dot_directory(repo):
    code, err = guard(write(repo.root / ".claude/skills/index.md", "# Skills\n"))
    assert code == 2
    assert ".claude/skills/index.md" in err
    assert "dot-directory: .claude" in err
    assert "keep their own format" in err


def test_blocks_okf_version_added_by_edit(repo):
    path = repo.write(".codex/notes.md", "---\nname: n\n---\n")
    code, err = guard(edit(path, "name: n", 'name: n\nokf_version: "0.2"'))
    assert code == 2
    assert "okf_version key" in err


def test_blocks_okf_frontmatter_on_skill_file(repo):
    repo.write("skills/s/SKILL.md", "---\nname: s\ndescription: d\n---\n")
    path = repo.write("skills/s/REFERENCE.md", "# Ref\n")
    code, err = guard(edit(path, "# Ref\n", OKF_DOC))
    assert code == 2
    assert "skill-marker: skills/s/SKILL.md" in err


def test_blocks_multiedit(repo):
    path = repo.write("skills/s/SKILL.md", "---\nname: s\n---\n# S\n")
    payload = {"tool_name": "MultiEdit", "tool_input": {"file_path": str(path), "edits": [
        {"old_string": "name: s", "new_string": "name: s\ntype: Skill"},
        {"old_string": "type: Skill", "new_string": "type: Skill\ntitle: S"},
    ]}}
    assert guard(payload)[0] == 2


def test_allows_memory_write_with_nested_type(repo):
    content = "---\nname: x\ndescription: d\nmetadata:\n  type: feedback\n---\nbody\n"
    assert guard(write(repo.root / ".claude/memory/x.md", content))[0] == 0


def test_allows_skill_edit_keeping_existing_keys(repo):
    path = repo.write("skills/s/SKILL.md", "---\nname: s\ndescription: old\n---\n# S\n")
    assert guard(edit(path, "description: old", "description: new"))[0] == 0


def test_allows_okf_doc_in_scope(repo):
    assert guard(write(repo.root / "docs/a.md", OKF_DOC))[0] == 0
    assert guard(write(repo.root / "docs/index.md", "# Docs\n"))[0] == 0


def test_allows_non_markdown(repo):
    assert guard(write(repo.root / ".claude/settings.json", "{}"))[0] == 0


def test_allows_other_tools(repo):
    payload = {"tool_name": "Bash", "tool_input": {"command": "true"}}
    assert guard(payload)[0] == 0


def test_fails_open_on_garbage(repo):
    assert guard("not json")[0] == 0
    assert guard({"tool_name": "Write", "tool_input": None})[0] == 0


def test_relative_path_resolved_against_cwd(repo):
    payload = write(".claude/index.md", "# x\n")
    payload["cwd"] = str(repo.root)
    assert guard(payload)[0] == 2


def test_edit_with_missing_old_string_is_allowed(repo):
    path = repo.write("skills/s/SKILL.md", "---\nname: s\n---\n")
    assert guard(edit(path, "absent", OKF_DOC))[0] == 0


def test_blocks_write_over_existing_out_of_scope_file(repo):
    path = repo.write(".codex/notes.md", "---\nname: n\n---\n# N\n")
    code, err = guard(write(path, "---\nname: n\ntype: Note\ntitle: N\n---\n# N\n"))
    assert code == 2
    assert "new type + title/description keys" in err


def test_allows_write_over_file_that_already_had_type(repo):
    path = repo.write(".claude/mem/x.md", "---\ntype: user\nname: x\n---\n")
    assert guard(write(path, "---\ntype: user\nname: x\ndescription: d\n---\n"))[0] == 0


def test_blocks_replace_all_edit(repo):
    repo.write("skills/s/SKILL.md", "---\nname: s\n---\n")
    path = repo.write("skills/s/a.md", "---\nk: 1\n---\nk: 1\n")
    code, _ = guard(edit(path, "k: 1", "k: 1\nokf_version: x", replace_all=True))
    assert code == 2


def test_blocks_multiedit_creating_new_file(repo):
    path = repo.root / ".claude/new.md"
    payload = {"tool_name": "MultiEdit", "tool_input": {"file_path": str(path), "edits": [
        {"old_string": "", "new_string": "---\nname: n\n---\n"},
        {"old_string": "name: n", "new_string": 'name: n\nokf_version: "0.2"'},
    ]}}
    assert guard(payload)[0] == 2


def test_blocks_log_md_out_of_scope(repo):
    assert guard(write(repo.root / ".github/log.md", "# Log\n"))[0] == 2


def test_fails_open_on_internal_error(repo):
    payload = {"tool_name": "Write", "tool_input": {"file_path": 123, "content": "x"}}
    assert guard(payload)[0] == 0

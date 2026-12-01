from __future__ import annotations

from conftest import run_script
from okf_common import Scope


def test_walk_and_in_scope_agree(repo):
    repo.write(".gitignore", "scratch/\n")
    repo.write(".okfignore", "docs/vendor/**\n")
    repo.write("skills/s/SKILL.md")
    repo.write("plugins/p/agent-plugin.yaml")
    for rel in ("docs/a.md", "docs/vendor/v.md", "docs/.h.md", ".claude/m.md",
                "skills/s/r.md", "plugins/p/x.md", "scratch/s.md", "specs/1/req.md",
                "README.md", "tile.md"):
        repo.write(rel, "x\n")
    walked = set(Scope(repo.root).iter_markdown(repo.root))
    accepted = {
        p.resolve() for p in repo.root.rglob("*.md")
        if ".git" not in p.relative_to(repo.root).parts
        and run_script("okf_validate.py", "--in-scope", str(p)).returncode == 0
    }
    assert walked == accepted
    assert {p.relative_to(repo.root.resolve()).as_posix() for p in walked} == {
        "docs/a.md", "specs/1/req.md", "tile.md"}

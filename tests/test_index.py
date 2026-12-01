from __future__ import annotations

from conftest import run_script

DOC = "---\ntype: Guide\ntitle: Guide\ndescription: A guide.\n---\n# Guide\n"


def test_index_skips_excluded_directories(repo):
    repo.write("docs/a.md", DOC)
    repo.write("skills/s/SKILL.md", "---\nname: s\n---\n")
    repo.write("skills/s/ref/r.md", DOC)
    repo.write("plugins/p/tile.json", "{}")
    repo.write("plugins/p/x.md", DOC)
    repo.write(".claude/mem/m.md", DOC)
    repo.write(".gitignore", "scratch/\n")
    repo.write("scratch/s.md", DOC)
    result = run_script("okf_index.py", str(repo.root))
    assert result.returncode == 0, result.stderr
    written = sorted(p.relative_to(repo.root).as_posix() for p in repo.root.rglob("index.md"))
    assert written == ["docs/index.md", "index.md"]
    root_index = (repo.root / "index.md").read_text()
    assert "docs/" in root_index
    for name in ("skills", "plugins", ".claude", "scratch"):
        assert name not in root_index


def test_index_on_excluded_start_writes_nothing(repo):
    repo.write("skills/s/SKILL.md", "---\nname: s\n---\n")
    repo.write("skills/s/a.md", DOC)
    result = run_script("okf_index.py", str(repo.root / "skills/s"))
    assert result.returncode == 0
    assert not (repo.root / "skills/s/index.md").exists()


def test_index_makes_one_git_call(repo, monkeypatch):
    import sys

    import okf_common
    import okf_index

    for i in range(10):
        repo.write(f"docs/d{i}/a.md", DOC)
    real_run = okf_common.subprocess.run
    calls = []
    monkeypatch.setattr(okf_common.subprocess, "run",
                        lambda cmd, **kw: calls.append(cmd) or real_run(cmd, **kw))
    monkeypatch.setattr(sys, "argv", ["okf_index.py", str(repo.root)])
    assert okf_index.main() == 0
    assert len(calls) == 1
    assert (repo.root / "docs/d3/index.md").is_file()
    assert "d3/" in (repo.root / "docs/index.md").read_text()


def test_index_no_recurse_lists_subdirs_with_docs(repo):
    repo.write("docs/a.md", DOC)
    repo.write("docs/sub/b.md", DOC)
    repo.write("docs/empty/x.txt", "")
    result = run_script("okf_index.py", str(repo.root / "docs"), "--no-recurse")
    assert result.returncode == 0, result.stderr
    text = (repo.root / "docs/index.md").read_text()
    assert "[sub/](sub/)" in text
    assert "empty" not in text
    assert not (repo.root / "docs/sub/index.md").exists()

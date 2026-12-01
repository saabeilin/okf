from __future__ import annotations

from conftest import run_script

DOC = "---\ntype: Guide\ntitle: T\ndescription: D.\n---\n# T\n"


def test_in_scope_exit_zero(repo):
    repo.write("docs/a.md", DOC)
    result = run_script("okf_validate.py", "--in-scope", str(repo.root / "docs/a.md"))
    assert result.returncode == 0
    assert result.stdout.strip() == "in scope: docs/a.md"


def test_out_of_scope_exit_three_with_rule(repo):
    result = run_script("okf_validate.py", "--in-scope", str(repo.root / ".claude/m.md"))
    assert result.returncode == 3
    assert result.stdout.strip() == "out of scope: .claude/m.md (dot-directory: .claude)"


def test_in_scope_accepts_missing_path(repo):
    result = run_script("okf_validate.py", "--in-scope", str(repo.root / "docs/new.md"))
    assert result.returncode == 0


def test_in_scope_non_markdown(repo):
    result = run_script("okf_validate.py", "--in-scope", str(repo.root / "a.py"))
    assert result.returncode == 3
    assert "not-markdown" in result.stdout


def test_validator_reports_nothing_for_out_of_scope(repo):
    repo.write("index.md", '---\nokf_version: "0.2"\n---\n# R\n\n* [a](docs/a.md) - D.\n')
    repo.write("docs/index.md", "# Docs\n\n* [T](a.md) - D.\n")
    repo.write("docs/a.md", DOC)
    repo.write(".claude/memory/MEMORY.md", "no frontmatter\n")
    repo.write("skills/s/SKILL.md", "---\nname: s\n---\n")
    repo.write("skills/s/notes.md", "plain\n")
    result = run_script("okf_validate.py", str(repo.root), "--quiet")
    assert result.returncode == 0, result.stdout
    assert result.stdout.strip() == ""


def test_report_lists_out_of_scope_markers(repo):
    repo.write(".claude/skills/x/index.md", "# x\n")
    repo.write("skills/s/SKILL.md", "---\nname: s\ndescription: d\n---\n")
    repo.write("skills/s/REF.md", "---\ntype: Reference\ntitle: R\n---\n")
    repo.write(".codex/memory.md", "---\nokf_version: \"0.2\"\n---\n")
    repo.write(".claude/mem/user.md", "---\nname: u\ndescription: d\nmetadata:\n  type: user\n---\n")
    repo.write("docs/a.md", DOC)
    before = {p: p.read_text() for p in repo.root.rglob("*.md")}
    result = run_script("okf_validate.py", "--report-out-of-scope", str(repo.root))
    assert result.returncode == 0
    lines = [ln for ln in result.stdout.splitlines() if ln and not ln.startswith("okf:")]
    assert lines == [
        ".claude/skills/x/index.md: reserved file name index.md (dot-directory: .claude)",
        ".codex/memory.md: okf_version key (dot-directory: .codex)",
        "skills/s/REF.md: new type + title/description keys "
        "(skill-marker: skills/s/SKILL.md)",
    ]
    assert {p: p.read_text() for p in repo.root.rglob("*.md")} == before


def test_report_empty(repo):
    repo.write("docs/a.md", DOC)
    result = run_script("okf_validate.py", "--report-out-of-scope", str(repo.root))
    assert result.returncode == 0
    assert result.stdout.strip() == "okf: no out-of-scope files with OKF markers"


def test_single_out_of_scope_file_reports_nothing(repo):
    path = repo.write(".claude/memory.md", "no frontmatter\n")
    result = run_script("okf_validate.py", str(path), "--quiet")
    assert result.returncode == 0
    assert result.stdout.strip() == ""


def test_in_scope_rejects_extra_paths(repo):
    result = run_script("okf_validate.py", "--in-scope", "a.md", "b.md")
    assert result.returncode == 2
    assert "exactly one PATH" in result.stderr


def test_report_rejects_several_paths(repo):
    result = run_script("okf_validate.py", "--report-out-of-scope", "a", "b")
    assert result.returncode == 2


def test_report_makes_one_git_call_per_run(repo, monkeypatch, capsys):
    import sys

    import okf_common
    import okf_validate

    for i in range(10):
        repo.write(f".claude/m{i}.md", "---\nokf_version: x\n---\n")
        repo.write(f"docs/a{i}.md", DOC)
    real_run = okf_common.subprocess.run
    calls = []
    monkeypatch.setattr(okf_common.subprocess, "run",
                        lambda cmd, **kw: calls.append(cmd) or real_run(cmd, **kw))
    monkeypatch.setattr(sys, "argv", ["okf_validate.py", "--report-out-of-scope",
                                      str(repo.root)])
    assert okf_validate.main() == 0
    assert "10 out-of-scope file(s)" in capsys.readouterr().out
    assert len(calls) <= 1

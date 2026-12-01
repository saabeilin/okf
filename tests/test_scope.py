from __future__ import annotations

from pathlib import Path

from okf_common import Scope

DOC = "---\ntype: Guide\ntitle: T\ndescription: D.\n---\n# T\n"


def reason(scope: Scope, path: Path) -> str | None:
    found = scope.file_exclusion(path)
    return None if found is None else found.rule


def test_plain_doc_is_in_scope(repo):
    doc = repo.write("docs/guide.md", DOC)
    assert Scope(repo.root).file_exclusion(doc) is None


def test_dot_directory_at_any_depth_is_excluded(repo):
    scope = Scope(repo.root)
    assert reason(scope, repo.write(".claude/memory/MEMORY.md")) == "dot-directory"
    assert reason(scope, repo.write("docs/.kiro/steering/x.md")) == "dot-directory"
    assert scope.file_exclusion(repo.write(".codex/a.md")).detail == ".codex"


def test_hidden_markdown_file_is_excluded(repo):
    assert reason(Scope(repo.root), repo.write("docs/.notes.md")) == "dot-directory"


def test_root_under_dot_directory_still_has_in_scope_files(tmp_path):
    root = tmp_path / ".herdr" / "worktrees" / "proj"
    root.mkdir(parents=True)
    (root / ".okfignore").write_text("", encoding="utf-8")
    doc = root / "docs" / "a.md"
    doc.parent.mkdir()
    doc.write_text(DOC, encoding="utf-8")
    assert Scope(root).file_exclusion(doc) is None


def test_okfignore_cannot_reinclude_dot_directory(repo):
    repo.write(".okfignore", "!.docs/**\n")
    assert reason(Scope(repo.root), repo.write(".docs/a.md")) == "dot-directory"


def test_ignore_patterns_still_apply(repo):
    repo.write(".okfignore", "docs/vendor/**\n")
    scope = Scope(repo.root)
    assert reason(scope, repo.write("docs/vendor/x.md")) == "ignore-pattern"
    assert reason(scope, repo.write("README.md")) == "ignore-pattern"


def test_skill_directory_and_subtree_are_excluded(repo):
    repo.write("skills/foo/SKILL.md", "---\nname: foo\n---\n")
    scope = Scope(repo.root)
    assert reason(scope, repo.root / "skills/foo/SKILL.md") == "skill-marker"
    assert reason(scope, repo.write("skills/foo/REFERENCE.md")) == "skill-marker"
    assert reason(scope, repo.write("skills/foo/refs/deep.md")) == "skill-marker"
    assert scope.file_exclusion(repo.root / "skills/foo/x.md").detail == "skills/foo/SKILL.md"


def test_new_skill_md_is_excluded_before_it_exists(repo):
    assert reason(Scope(repo.root), repo.root / "skills/new/SKILL.md") == "skill-marker"


def test_skill_md_at_root_excludes_whole_bundle(repo):
    repo.write("SKILL.md", "---\nname: x\n---\n")
    assert reason(Scope(repo.root), repo.write("docs/a.md", DOC)) == "skill-marker"


def test_plugin_markers_below_root_exclude_subtree(repo):
    repo.write("plugins/a/tile.json", "{}")
    repo.write("plugins/b/agent-plugin.yaml", "")
    (repo.root / "plugins/c/.claude-plugin").mkdir(parents=True)
    scope = Scope(repo.root)
    for name in ("a", "b", "c"):
        assert reason(scope, repo.write(f"plugins/{name}/docs/x.md")) == "plugin-marker"


def test_plugin_markers_at_root_do_not_exclude_bundle(repo):
    repo.write("tile.json", "{}")
    repo.write("agent-plugin.yaml", "")
    (repo.root / ".claude-plugin").mkdir()
    assert Scope(repo.root).file_exclusion(repo.write("docs/a.md", DOC)) is None


def test_git_ignored_file_is_excluded(repo):
    repo.write(".gitignore", "memory-bank/\n")
    assert reason(Scope(repo.root), repo.write("memory-bank/notes.md")) == "git-ignored"


def test_tracked_file_matching_gitignore_stays_in_scope(repo):
    doc = repo.write("docs/keep.md", DOC)
    repo.git("add", "docs/keep.md")
    repo.write(".gitignore", "docs/keep.md\n")
    assert Scope(repo.root).file_exclusion(doc) is None


def test_without_git_the_git_rule_is_skipped(plain_dir):
    plain_dir.write(".gitignore", "notes/\n")
    assert Scope(plain_dir.root).file_exclusion(plain_dir.write("notes/a.md", DOC)) is None


def test_non_markdown_is_out_of_scope(repo):
    assert reason(Scope(repo.root), repo.write("docs/a.txt")) == "not-markdown"


def test_rule_order_dot_before_marker(repo):
    repo.write(".claude/skills/x/SKILL.md")
    assert reason(Scope(repo.root), repo.write(".claude/skills/x/a.md")) == "dot-directory"


def test_iter_markdown_prunes_excluded_trees(repo):
    keep = repo.write("docs/a.md", DOC)
    repo.write(".claude/m.md")
    repo.write("skills/s/SKILL.md")
    repo.write("skills/s/r.md")
    repo.write("node_modules/p/readme.md")
    repo.write(".gitignore", "scratch/\n")
    repo.write("scratch/x.md")
    assert list(Scope(repo.root).iter_markdown(repo.root)) == [keep.resolve()]


def test_iter_markdown_on_excluded_target_yields_nothing(repo):
    repo.write("skills/s/SKILL.md")
    repo.write("skills/s/a.md")
    assert list(Scope(repo.root).iter_markdown(repo.root / "skills/s")) == []


def test_symlinked_dot_directory_stays_excluded(repo, tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (repo.root / ".claude").mkdir()
    (repo.root / ".claude/memory").symlink_to(outside, target_is_directory=True)
    path = repo.root / ".claude/memory/M.md"
    path.write_text("x\n", encoding="utf-8")
    assert reason(Scope(repo.root), path) == "dot-directory"


def test_symlinked_root_matches_resolved_paths(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (real / ".okfignore").write_text("", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    (real / ".claude").mkdir()
    scope = Scope(link)
    assert reason(scope, real / ".claude/a.md") == "dot-directory"
    assert scope.file_exclusion(real / "docs/a.md") is None


def test_uppercase_md_extension_is_not_markdown(repo):
    assert reason(Scope(repo.root), repo.write("docs/NOTES.MD")) == "not-markdown"


def test_git_missing_skips_git_rule(repo, monkeypatch):
    repo.write(".gitignore", "scratch/\n")
    path = repo.write("scratch/s.md")
    monkeypatch.setenv("PATH", "")
    assert Scope(repo.root).file_exclusion(path) is None


def test_failed_batch_falls_back_to_per_path(repo, monkeypatch):
    import okf_common

    repo.write(".gitignore", "scratch/\n")
    ignored = repo.write("scratch/s.md")
    kept = repo.write("docs/a.md")
    real_run = okf_common.subprocess.run
    calls = []

    def flaky(cmd, **kwargs):
        calls.append(kwargs["input"].count(b"\0"))
        if kwargs["input"].count(b"\0") > 1:
            return okf_common.subprocess.CompletedProcess(cmd, 128, b"", b"fatal")
        return real_run(cmd, **kwargs)

    monkeypatch.setattr(okf_common.subprocess, "run", flaky)
    assert Scope(repo.root).git_ignored([ignored, kept]) == {ignored}
    assert calls == [2, 1, 1]


def test_submodule_does_not_disable_git_rule(repo, tmp_path):
    sub = tmp_path / "subsrc"
    sub.mkdir()
    subprocess_run = __import__("subprocess").run
    subprocess_run(["git", "-C", str(sub), "init", "-q"], check=True)
    (sub / "s.md").write_text("x\n", encoding="utf-8")
    subprocess_run(["git", "-C", str(sub), "add", "."], check=True)
    subprocess_run(["git", "-C", str(sub), "commit", "-qm", "init"], check=True)
    repo.git("-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub), "vendored")
    repo.write(".gitignore", "scratch/\n")
    repo.write("scratch/s.md")
    keep = repo.write("docs/a.md")
    walked = {p.relative_to(repo.root).as_posix() for p in Scope(repo.root).iter_markdown(repo.root)}
    assert "scratch/s.md" not in walked
    assert keep.relative_to(repo.root).as_posix() in walked


def test_walk_makes_one_git_call(repo, monkeypatch):
    import okf_common

    for i in range(20):
        repo.write(f"docs/d{i}/a.md")
    real_run = okf_common.subprocess.run
    calls = []
    monkeypatch.setattr(okf_common.subprocess, "run",
                        lambda cmd, **kw: calls.append(cmd) or real_run(cmd, **kw))
    scope = Scope(repo.root)
    files = list(scope.iter_markdown(repo.root))
    assert len(files) == 20
    assert all(scope.in_scope(f) for f in files)
    assert len(calls) == 1

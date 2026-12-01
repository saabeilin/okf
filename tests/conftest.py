"""Shared fixtures: put the skill's scripts and hooks on sys.path, build throwaway repos."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent / "skills" / "okf"
SCRIPTS = SKILL / "scripts"
HOOKS = SKILL / "hooks"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True


class Repo:
    def __init__(self, root: Path) -> None:
        self.root = root

    def write(self, rel: str, text: str = "") -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *args], check=True,
                       capture_output=True)


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch, tmp_path: Path) -> None:
    """Keep the user's global/system git excludes out of scope decisions."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "no-global-gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "t")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "t@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "t")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "t@example.invalid")


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    root = tmp_path / "repo"
    root.mkdir()
    r = Repo(root)
    r.git("init", "-q")
    return r


@pytest.fixture
def plain_dir(tmp_path: Path) -> Repo:
    """A bundle root without git: marked by .okfignore."""
    root = tmp_path / "plain"
    root.mkdir()
    (root / ".okfignore").write_text("", encoding="utf-8")
    return Repo(root)


def run_script(name: str, *args: str, cwd: Path | None = None,
               stdin: str | None = None) -> subprocess.CompletedProcess:
    folder = HOOKS if name.endswith("_hook.py") or name.endswith("_guard.py") else SCRIPTS
    return subprocess.run([sys.executable, str(folder / name), *args], cwd=cwd,
                          input=stdin, capture_output=True, text=True)

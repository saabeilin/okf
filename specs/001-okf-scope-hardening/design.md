# Design Document

## Overview

All scope decisions move into one object, `Scope`, in `skills/okf/scripts/okf_common.py`.
It takes a bundle root and answers one question for any path: is it in the OKF bundle,
and if not, which rule excluded it. Every consumer — the validator, the index generator,
the existing PostToolUse hook (through the validator), the new PreToolUse guard and the
new out-of-scope report — calls `Scope` and nothing else, so they cannot disagree [R4.3].

The rules are applied in a fixed order: dot segment, ignore pattern (defaults +
`.okfignore`), skill marker, plugin marker, git-ignored. The first match names the reason.
Git runs last because it is the only rule that spawns a process, and it is batched for
tree walks.

The guard is a new standalone hook script, `skills/okf/hooks/okf_scope_guard.py`. It
reconstructs the file content the tool call would produce, compares the top-level
frontmatter keys before and after, and blocks with exit code 2 when an out-of-scope file
would gain OKF markers. Marker detection is one function shared with the report, so the
guard and the report agree on what "looks like OKF" means. The instruction files (rule,
skill, migration playbook, hook README, repo README) are reworded to scope OKF to the
bundle and to point at `--in-scope`.

## Architecture

```mermaid
flowchart LR
    subgraph scripts[skills/okf/scripts]
        common[okf_common.py<br/>Scope · okf_markers · top_level_keys]
        validate[okf_validate.py<br/>validate · --in-scope · --report-out-of-scope]
        index[okf_index.py]
    end
    subgraph hooks[skills/okf/hooks]
        post[okf_md_hook.py<br/>PostToolUse]
        guard[okf_scope_guard.py<br/>PreToolUse]
    end
    validate --> common
    index --> common
    post -->|subprocess| validate
    guard -->|import via find_scripts| common
    common -->|git check-ignore --stdin -z| git[(git)]
```

Data flow for the guard: hook payload on stdin → target path → `find_root` → `Scope` →
if out of scope, compute before/after text → `top_level_keys` on both → `okf_markers` →
block or allow.

External dependencies: Python 3.10+ stdlib, optional PyYAML (unchanged), and the `git`
binary when present. No new third-party packages.

Performance: the tree walk prunes excluded directories (dot, pattern, marker) before
descending, so `.venv/`, `node_modules/` and agent directories are never read. Git is
called once per walk with all candidate files on stdin.

## Components and Interfaces

### 1. `Scope` (okf_common.py) — [R1, R2, R3, R4.3]

```python
@dataclass(frozen=True)
class Exclusion:
    rule: str      # "dot-directory" | "ignore-pattern" | "skill-marker"
                   # | "plugin-marker" | "git-ignored" | "not-markdown"
    detail: str    # e.g. ".claude", "skills/okf/SKILL.md", "docs/vendor/**"

class Scope:
    def __init__(self, root: Path, patterns: list[str] | None = None) -> None
    def file_exclusion(self, path: Path) -> Exclusion | None
    def dir_exclusion(self, directory: Path) -> Exclusion | None
    def in_scope(self, path: Path) -> bool
    def git_ignored(self, paths: Iterable[Path]) -> set[Path]
    def iter_markdown(self, target: Path, recurse: bool = True) -> Iterator[Path]
```

Rules, evaluated on the path **relative to `root`** only [R1.3]:

| Order | Rule | Applies when | Criteria |
|---|---|---|---|
| 1 | `dot-directory` | any relative directory segment, or the file name, starts with `.` | R1.1, R1.2, R1.4 |
| 2 | `ignore-pattern` | existing `is_ignored` matches defaults or `.okfignore` | R1.5 |
| 3 | `skill-marker` | the file or any ancestor directory up to and including `root` contains `SKILL.md`, or the target file itself is named `SKILL.md` | R2.1 |
| 4 | `plugin-marker` | an ancestor directory strictly below `root` contains `tile.json`, `agent-plugin.yaml` or a `.claude-plugin/` directory | R2.2, R2.3 |
| 5 | `git-ignored` | `git -C root check-ignore --stdin -z` lists the file | R3.1–R3.3 |

- Dot rule runs before patterns, and `.okfignore` has no negation, so no pattern can
  re-include a dot path [R1.4].
- `git check-ignore` without `--no-index` never reports tracked files [R3.2].
- `git_ignored` returns an empty set when git is missing (`FileNotFoundError`), the root
  is not a work tree (exit 128), or any other failure [R3.3]. Results are cached per path.
- Marker lookups are cached per directory, so a walk stats each directory at most once.
- A path outside `root` keeps today's behaviour: no relative path, so only the git rule
  can exclude it. In practice `find_root` derives `root` from the path, so this does not
  arise.
- `dir_exclusion` applies rules 1–4 to a directory (pattern via the existing
  `dir / "x.md"` probe). `iter_markdown` uses it with `os.walk` to prune, then applies
  `file_exclusion` without git to each file, then filters the survivors through one
  `git_ignored` batch.
- `DEFAULT_IGNORES` loses its dot entries (`.github/**`, `.claude/**`, …), which the dot
  rule now covers. The non-dot defaults stay.
- The module-level `iter_markdown` and `is_ignored` stay as thin wrappers for backward
  compatibility; no caller in this repo uses `iter_markdown` after the change.

### 2. OKF marker detection (okf_common.py) — [R6.1–R6.4, R7.1, R7.2]

```python
def top_level_keys(text: str | None) -> set[str] | None
def okf_markers(name: str, before: set[str] | None, after: set[str] | None) -> list[str]
```

- `top_level_keys` returns `None` when the text has no frontmatter block, else the set of
  keys on unindented `key:` lines inside it. It uses a regex, not YAML, so unparseable or
  partly-written frontmatter still yields keys. Nested keys such as `metadata.type` are
  indented and never appear [R6.4].
- `okf_markers` returns human-readable markers; an empty list means "no OKF shape":
  - `name` is `index.md` or `log.md` → `"reserved file name <name>"` [R6.1, R7.1]
  - `okf_version` in `after` and not in `before` → `"okf_version key"` [R6.2, R7.2]
  - `type` in `after`, `type` not in `before`, and `title` or `description` in
    `after - before` → `"new type + title/description keys"` [R6.3, R7.2]
- `before=None` means "no frontmatter before" (new file or none), so the report calls it
  with `before=None` and the same function gives R7.2's presence test.

### 3. Validator CLI (okf_validate.py) — [R4.1, R4.2, R4.4, R4.5, R7]

New mutually exclusive modes; default mode is unchanged except that it walks with
`Scope.iter_markdown`, and the root `index.md` check uses `Scope.in_scope`:

| Invocation | Output | Exit |
|---|---|---|
| `--in-scope PATH` | `in scope: <rel>` | 0 [R4.1] |
| `--in-scope PATH` (excluded) | `out of scope: <rel> (<rule>: <detail>)` | 3 [R4.2] |
| `--report-out-of-scope [PATH]` | one line per hit: `<rel>: <markers joined by "; "> (<rule>: <detail>)`, then a count; or `no out-of-scope files with OKF markers` | 0 [R7.3, R7.5] |

- `--in-scope` accepts a path that does not exist yet, so the guard semantics and a
  manual check agree. A non-`.md` path is reported out of scope with rule `not-markdown`.
- Exit 3 is new; 1 stays "violations", 2 stays "no such path".
- The report walks every `*.md` under the target with `os.walk`, skipping only `.git`
  directories, keeps files whose `Scope.file_exclusion` is not `None`, and calls
  `okf_markers(name, None, top_level_keys(text))`. It opens files read-only and writes
  nothing [R7.4].

### 4. Index generator (okf_index.py) — [R4.4]

- The directory list comes from `os.walk` pruned by `Scope.dir_exclusion`; the start
  directory is skipped when it is itself excluded.
- `build` lists documents and subdirectories only when `Scope` says they are in scope.
  The subdirectory "has docs" test uses `Scope.iter_markdown(sub)`.
- Result: no `index.md` is ever written into, or links to, an excluded directory.

### 5. PreToolUse guard (hooks/okf_scope_guard.py) — [R6, R8.2]

Input: Claude Code PreToolUse payload (`tool_name`, `tool_input`). Handles `Write`,
`Edit` and `MultiEdit`; every other tool is allowed.

1. Resolve the target path (`file_path`, relative paths against `cwd` from the payload).
   Allow when it is not `.md` [R6.6].
2. `find_root(path)`, build `Scope`, call `file_exclusion`. Allow when `None` [R6.6].
3. `before_text` = current file content, or `None` if the file does not exist.
4. `after_text`:
   - `Write`: `content`.
   - `Edit`: replace `old_string` with `new_string` in `before_text` (all occurrences when
     `replace_all`, else the first). If `old_string` is absent, allow — the tool will fail
     on its own.
   - `MultiEdit`: apply each entry of `edits` in order with the same rule.
5. `markers = okf_markers(name, top_level_keys(before_text), top_level_keys(after_text))`.
6. Empty → exit 0. Otherwise print to stderr and exit 2 [R6.5]:

```
OKF guard: <rel> is outside the OKF bundle (<rule>: <detail>), and this edit would add
<markers>. Files outside the bundle keep their own format: do not add OKF frontmatter
or create index.md/log.md there. Make the edit without the OKF keys.
```

- Any exception, unreadable payload or missing scripts directory → exit 0 [R6.7].
- `find_scripts()` is copied from `okf_md_hook.py`: ACR installs each hook alone in its
  own directory, so the two hooks cannot import a shared helper [R8.2]. The function
  derives the skill directory from the hook directory's `acr__<owner>__<repo>__` prefix,
  which works for any hook id.

### 6. Instruction and distribution files — [R5, R8]

| File | Change |
|---|---|
| `rules/okf-documentation.md` | "any `.md` file" → "`.md` files in the OKF bundle"; a short scope paragraph naming the rules and `--in-scope`; out-of-scope files keep their format, no OKF frontmatter, no `index.md`/`log.md` [R5.1, R5.3] |
| `skills/okf/SKILL.md` | description limited to the bundle; new §5 "Scope" listing all rules; `--in-scope` and `--report-out-of-scope` in §6; guard in §7; definition-of-done item [R5.2, R5.3, R5.5] |
| `skills/okf/MIGRATION.md` | §1 survey uses `okf_validate.py . --strict` findings plus `--report-out-of-scope` instead of `git ls-files`; §9 wires both hooks [R5.4] |
| `skills/okf/hooks/README.md` | PreToolUse registration snippet and behaviour [R8.3] |
| `agent-plugin.yaml` | add hook `okf-scope-guard`, `event: pre-tool-use`; version `0.2.0` [R8.1, R8.4] |
| `tile.json` | version `0.2.0` [R8.4] |
| `README.md` | contents table adds the guard; plugin-repo note updated (skill dirs are now excluded automatically) |

## Error Handling

| Situation | Behaviour |
|---|---|
| git missing / not a repo / check-ignore fails | git rule skipped, other rules apply [R3.3] |
| Guard payload not JSON, missing keys, exception | allow (exit 0) [R6.7] |
| Guard target unreadable | treat `before_text` as `None`; still blocks only on markers |
| `Edit.old_string` not found | allow; Claude Code reports the failed edit itself |
| `--in-scope` on a missing path | evaluated as if it existed; no exit 2 |
| Validator walk hits unreadable file | unchanged (`errors="replace"`) |

## Testing Strategy

Tests live in `tests/` at the repo root (not shipped in the skill tree), run with
`pytest`, and import the scripts from `skills/okf/scripts` and `skills/okf/hooks`
through `tests/conftest.py`. Each test builds a throwaway repository in `tmp_path`
(with `git init` where the git rule matters) and runs the code against it. Nothing reads
manifests, docs or other repo files.

| Test module | Covers |
|---|---|
| `test_scope.py` | each rule and its reason; rule order; root under a dot-directory; `SKILL.md` at root vs manifest at root; tracked-but-matching `.gitignore` stays in scope; no-git fallback; directory pruning | R1, R2, R3 |
| `test_markers.py` | `top_level_keys` (no frontmatter, nested keys, unparseable YAML); each `okf_markers` branch; pre-existing keys never trigger; `metadata.type` memory file | R6.1–R6.4, R7.2 |
| `test_validate_cli.py` | `--in-scope` exit codes and messages; validator ignores out-of-scope files; report output, empty report, report writes nothing | R4.1, R4.2, R4.5, R7 |
| `test_index.py` | no `index.md` written in excluded directories; excluded files and dirs not listed | R4.4 |
| `test_guard.py` | Write/Edit/MultiEdit blocked and allowed cases via subprocess with a JSON payload; message content; fail-open on garbage input; in-scope and non-`.md` pass | R6 |
| `test_consistency.py` | for a mixed tree, the set of files `iter_markdown` yields equals the set `--in-scope` accepts | R4.3 |

Instruction-file wording (R5) and manifest content (R8.1, R8.4) are verified by the spec
audit, not by tests: pinning prose or manifest fields in a test is a lint.

## Revisions after spec audit and quality review

- **PostToolUse hook** asks `okf_validate.py --in-scope` first and skips out-of-scope
  files, so an unmigrated repo (no root `index.md`) no longer blocks writes to agent
  files. The validator raises "bundle root has no index.md" only when it checked at least
  one in-scope file. [R4.3]
- **Symlinks:** `Scope` compares normalized absolute paths without resolving symlinks
  (`normalize`), so a symlinked `.claude/memory` stays a dot-directory. A path given in
  resolved form is matched against the resolved root as a fallback. [R1.1]
- **Git batch failure:** when the batched `check-ignore` fails (exit 128, e.g. a path in
  a submodule or behind a symlink), `git_ignored` retries per path instead of switching
  the rule off. [R3.1, R4.3]
- **Performance:** patterns are matched against one relative string per path; the report
  and the index generator make one git call per run; the index generator builds every
  directory's entries from a single scoped walk.
- **Extension match** stays case-sensitive (`.md`), as before the change.
- **CLI:** `--in-scope` rejects positional paths; `--report-out-of-scope` takes at most
  one path.
- **Guard:** a `MultiEdit` or `Edit` that creates a file (empty first `old_string`) is
  reconstructed from an empty file; reserved names come from `okf_common.RESERVED`.

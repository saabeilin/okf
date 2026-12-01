# Quality Review — 001-okf-scope-hardening

Reviewed: 50ad5f7 + uncommitted working tree (branch `feat/001-okf-scope-hardening`)
Note: the working tree changed during the review (18:27): `okf_md_hook.py` gained an
`--in-scope` pre-check, `okf_validate.py` shifted by one line, and `tests/test_md_hook.py`
was added. Findings below are re-checked against that later state.
Spec: specs/001-okf-scope-hardening/
Date: 2026-12-01
Reviewer: quality-sentinel, round 1

Scope: `git diff` of `skills/okf/scripts/{okf_common,okf_validate,okf_index}.py`, the new
`skills/okf/hooks/okf_scope_guard.py`, and `tests/`. Instruction and manifest files (R5, R8)
were read only for context; their wording belongs to the spec audit.

**Requirement coverage: not assessed — no spec audit available**
(`specs/001-okf-scope-hardening/audit-report.md` does not exist). Test gaps below cite
acceptance criteria where the gap is plain from the code, not from a traceability table.

**Project standards:** the repository declares no tooling or coding standards: no
`pyproject.toml`, no linter or type-checker configuration, no CI workflow, no pre-commit
configuration, no contributing guide. Review applies general criteria plus the constraints
the caller stated (stdlib-only Python 3.10+, optional PyYAML, hooks fail open, tests must
not read deployment/infra/docs files or pin prose).

## 🛡️ Quality Summary

| Area | Rating | Critical issues | Warnings |
|---|---|---|---|
| Code structure | 🟡 | 0 | 1 |
| Correctness (scope rules) | 🔴 | 2 | 3 |
| Error handling / fail-open | 🟡 | 0 | 1 |
| Performance | 🔴 | 1 | 0 |
| Naming & clarity | 🟢 | 0 | 0 |
| Complexity | 🟢 | 0 | 0 |
| Test coverage | 🟡 | 0 (2 major gaps) | 3 minor gaps |
| Test meaningfulness | 🟢 | 0 | 0 |
| Test isolation | 🟡 | 0 | 1 |

**Test run:** `python3 -m pytest -q tests` rc=0, 54 passed / 0 failed (51 before the
concurrent change).
Branch coverage (`coverage run --branch --source=skills/okf/scripts`, in-process only):
`okf_common.py` 67%; `okf_validate.py` and `okf_index.py` show 0% because every test runs
them as subprocesses, which coverage does not instrument here (gate: none configured).

**Static analysis (advisory — the project gates on nothing):** `ruff check --isolated`
0 findings; `ty check skills/okf` 1 finding (`unresolved-import` of `okf_common` inside the
guard, expected for the deferred `sys.path` import).

**Overall verdict: 🔴 Blocking — the review found critical issues** (CODE-01, CODE-02,
CODE-04). The suite
passes and no gate is configured. This verdict covers code and test quality only; it is
not a shipping decision and does not speak to spec conformance.

**Stack reviewed:** Python (stdlib scripts + pytest tests). Standards source: none declared
by the project; general criteria only.

---

## 🚨 Critical Issues

**[CODE-01]** `skills/okf/scripts/okf_common.py:228-246` (`_run_check_ignore`) — one path
that git refuses poisons the whole batch. `git check-ignore --stdin` exits 128 with
`fatal: Pathspec '<p>' is in submodule '<sub>'` as soon as any input path lies inside a
submodule, and the code then returns an empty set for *every* path. Reproduced: a repo with
`scratch/` in `.gitignore` plus one registered submodule — `Scope.iter_markdown` yields
`scratch/s.md` (git-ignored) and `sub/r.md`, while `--in-scope scratch/s.md` (a batch of
one) reports it out of scope. So the git rule silently turns off for the validator, the
index generator and the report in any repo with a submodule, and the walk disagrees with
`--in-scope` (R3.1, R4.3). The same failure mode applies to any other per-path fatal.

Options to consider: exclude submodule paths before batching (treat as not-ignored or as their own scope) · on exit 128 fall back to per-path / bisected calls · prune submodule directories in the walk

**[CODE-02]** `skills/okf/scripts/okf_common.py:117-121` (`_rel_parts`), `:186`, and
`skills/okf/hooks/okf_scope_guard.py:89` — every rule is evaluated on `path.resolve()`, so
a symlink erases the dot-directory segment in the path the agent actually writes to. When
the link target is outside the root, `_rel_parts` returns `None` and only the git rule can
exclude the file. Reproduced: `.claude/memory -> <outside>/memory`;
`okf_validate.py --in-scope <repo>/.claude/memory/M.md` prints `in scope: M.md` (rc 0, and
with `--root <repo>` also rc 0), and the guard allows `Write .claude/memory/index.md` and a
Write adding `okf_version` (both rc 0). Agent memory directories symlinked out of the repo
are exactly the files R1/R6 protect.

Options to consider: evaluate dot/pattern/marker rules on the lexical (absolute, non-resolved) path relative to root, and resolve only for marker lookups · treat "resolves outside root" as out of scope · apply rules to both lexical and resolved paths and exclude if either matches

**[CODE-03] — resolved during the review.** As first read, a PostToolUse write to an
out-of-scope file in a repo without a root `index.md` made `okf_md_hook.py` exit 2 with
"`<path>` is not conformant … needs YAML frontmatter" (reproduced). The concurrent
change adds an `--in-scope` pre-check to the hook; the same reproduction now exits 0, and
`tests/test_md_hook.py` covers it. Residual issue moved to WARN-06.

**[CODE-04]** Performance regression on tree walks —
`okf_common.py:166-169` and `:193-195` call `is_ignored(..., [pattern])` once *per pattern*,
and each call re-resolves both the path and the root (`realpath` = one `lstat` per path
component); `okf_validate.py:230-231` calls `scope.file_exclusion(path)` per file, which
spawns one `git check-ignore` per statically-in-scope file; `okf_index.py:89` calls
`iter_markdown(directory, recurse=False)` per directory (one git spawn each) and
`okf_index.py:101` re-walks every subtree from every ancestor, and `any()` no longer
short-circuits because `iter_markdown` materialises the whole walk before yielding.
Measured on a synthetic repo with 1,500 `.md` files in 300 directories:

| Entry point | HEAD (50ad5f7) | Working tree | git spawns |
|---|---|---|---|
| `iter_markdown` walk | 0.15 s | 1.39 s | 1 |
| `--report-out-of-scope` | n/a | 2.60 s | 1,500 |
| `okf_index.py --dry-run` | 0.66 s | 5.43 s | 300 |

The design states "Git is called once per walk"; the report and the index generator break
that, and the walk itself is ~9× slower. At 50k files this is minutes.

Options to consider: resolve once per path and match all patterns on one relative string · pre-batch `git_ignored(files)` before per-file loops in report/index · compute per-directory "has in-scope docs" bottom-up in one walk

---

## ⚠️ Warnings

**[WARN-01]** `skills/okf/hooks/okf_scope_guard.py:51-56` — `MultiEdit` on a file that does
not exist yet returns `None` and is allowed, although Claude Code creates the file from an
edit whose `old_string` is empty. A MultiEdit that creates `.claude/new.md` with
`okf_version` passes (reproduced, rc 0). Only the single-`Edit` new-file case is handled.

**[WARN-02]** `skills/okf/scripts/okf_common.py:189` and `:272` — Markdown detection is now
case-insensitive (`.MD`), where HEAD used `rglob("*.md")` / `suffix == ".md"`. Existing
`*.MD` files are now validated and indexed: `docs/NOTES.MD` produces a new `no YAML
frontmatter` ERROR. An unannounced behaviour change of the validator and index generator.

**[WARN-03]** `skills/okf/scripts/okf_validate.py:268-271` — the new modes silently drop
arguments: `--report-out-of-scope a b` reports only `a`; `--in-scope X docs/` ignores
`docs/`; `--strict`/`--no-links` are accepted and ignored in both modes. Prefer an argparse
error over a silent partial answer.

**[WARN-04]** `skills/okf/hooks/okf_scope_guard.py:100` — hard-codes
`("index.md", "log.md")` instead of using `okf_common.RESERVED`, which `okf_markers` uses.
Two sources for one rule.

**[WARN-05]** `skills/okf/scripts/okf_common.py:228-235` and `tests/conftest.py:28-38` —
`git check-ignore` honours the user's global `core.excludesFile` and system config, so scope
differs per machine (a personal global ignore can drop a team doc out of the bundle), and the
tests inherit the reviewer's global git config. Neither is pinned (`GIT_CONFIG_GLOBAL`,
`GIT_CONFIG_NOSYSTEM` in the fixture).

**[WARN-06]** `skills/okf/scripts/okf_validate.py:308-310` — called directly on a single
out-of-scope file, the validator still checks 0 files and reports `bundle root has no
index.md` (exit 1). The hook now avoids this, but the CLI does not; the root-index house
rule is applied even when no in-scope file was checked. The hook also now spawns two
Python processes per `.md` write (scope check + validation).

---

## 🧪 Test Gaps

**[TEST-01]** (major) No test for git failure modes named in the design's Error Handling
table: `check-ignore` exiting 128 for part of a batch (CODE-01), git missing
(`FileNotFoundError`), timeout. `test_without_git_the_git_rule_is_skipped` covers only the
"not a work tree" case. R3.3, R4.3.

**[TEST-02]** (major) Guard R6.3/R6.4 paths not exercised: `Write` over an *existing*
out-of-scope file (before-keys come from disk), `replace_all`, `MultiEdit` creating a new
file (WARN-01), `log.md`. Only `Edit` exercises the before/after comparison for R6.3.

**[TEST-03]** resolved during the review by `tests/test_md_hook.py`.

**[TEST-04]** (minor) No symlink cases: link into a dot-directory, link out of the root,
symlinked directory inside the bundle (CODE-02).

**[TEST-05]** (minor) No guard against spawn-count regressions (for example, counting
`git` invocations for a report over N files), which would have caught CODE-04.

**[TEST-06]** (minor) R6.7 fail-open is tested only for unparseable JSON and `tool_input:
null`; not for a missing scripts directory or an exception raised inside `Scope`.

Test-rule compliance: no test reads manifests, docs or infra files, and no prose is pinned
beyond the guard's own message fragments that R6.5 requires. `tests/conftest.py:10` reaches
`skills/okf/` through the repo layout, which is the source tree and therefore allowed.

---

## ✅ What's Done Well

- One `Scope` object with a named `Exclusion` per rule; every consumer calls it, and the
  messages carry the rule and the detail, which makes `--in-scope` genuinely useful.
- `top_level_keys` is regex-based on purpose, so half-written frontmatter still yields keys,
  and nested `metadata.type` never trips the guard; `okf_markers` is shared by guard and
  report.
- Guard fails open around the whole decision and reconstructs Edit/MultiEdit results
  instead of pattern-matching the edit text; `old_string` absent → allow is correct.
- Directory pruning in the walk keeps `.venv/`, `node_modules/` and agent directories out of
  the traversal.
- Tests build throwaway git repos in `tmp_path`, run the scripts as real subprocesses with
  JSON payloads, and assert exact outputs and exit codes; the report test verifies the tree
  is unchanged (R7.4).

---

## Notes for the spec auditor (not quality findings)

- R6.1 blocks *every* edit to an out-of-scope `index.md`/`log.md`, including ordinary edits
  to pre-existing files of those names that another tool owns (for example a vendored
  `references/index.md` inside a skill). R6.4's "normal edits still work" does not cover
  them. Worth confirming that this is intended.
- Submodule content is currently treated as in scope (see CODE-01); the requirements say
  nothing about submodules.

```yaml
review_result:
  stage: implementation
  reviewer: quality-sentinel
  round: 1
  status: done
  blocked_reason: null
  tests: {run: true, rc: 0, passed: 54, failed: 0, line: null, branch: null, gate: "none configured"}
  counts: {blocker: 0, major: 5, minor: 9}
  findings:
    - {id: CODE-01, severity: major, ref: "skills/okf/scripts/okf_common.py:228", summary: "check-ignore exit 128 on any submodule path disables git rule for the whole batch; walk and --in-scope disagree"}
    - {id: CODE-02, severity: major, ref: "skills/okf/scripts/okf_common.py:117", summary: "rules run on resolved path; symlinked dot-dir pointing outside root is reported in scope and guard allows OKF writes"}
    - {id: CODE-04, severity: major, ref: "skills/okf/scripts/okf_common.py:166", summary: "walk ~9x slower; report spawns git per file; index spawns git per dir and re-walks subtrees"}
    - {id: TEST-01, severity: major, ref: "tests/test_scope.py", summary: "no tests for git failure modes (partial 128, missing git, timeout)"}
    - {id: TEST-02, severity: major, ref: "tests/test_guard.py", summary: "Write-over-existing, replace_all, MultiEdit new file, log.md not tested"}
    - {id: WARN-01, severity: minor, ref: "skills/okf/hooks/okf_scope_guard.py:51", summary: "MultiEdit creating a new out-of-scope file bypasses guard"}
    - {id: WARN-02, severity: minor, ref: "skills/okf/scripts/okf_common.py:272", summary: ".MD files now validated/indexed; unannounced behaviour change"}
    - {id: WARN-03, severity: minor, ref: "skills/okf/scripts/okf_validate.py:267", summary: "new modes silently ignore extra paths and flags"}
    - {id: WARN-04, severity: minor, ref: "skills/okf/hooks/okf_scope_guard.py:100", summary: "reserved names hard-coded instead of RESERVED"}
    - {id: WARN-05, severity: minor, ref: "tests/conftest.py:28", summary: "scope and tests depend on user's global git excludes/config"}
    - {id: WARN-06, severity: minor, ref: "skills/okf/scripts/okf_validate.py:308", summary: "validator CLI on a lone out-of-scope file still reports missing root index.md"}
    - {id: TEST-04, severity: minor, ref: "tests/test_scope.py", summary: "no symlink cases"}
    - {id: TEST-05, severity: minor, ref: "tests/", summary: "no spawn-count / performance regression guard"}
    - {id: TEST-06, severity: minor, ref: "tests/test_guard.py", summary: "fail-open not tested for missing scripts dir or internal exception"}
```

Audited:  50ad5f7 + uncommitted changes (working tree on feat/001-okf-scope-hardening)
Spec:     specs/001-okf-scope-hardening/, tasks.md @ 9 tasks
Date:     2026-12-01

Test run: `python3 -m pytest -q tests` → 51 passed. `acr validate` → "Package saabeilin/okf@0.2.0 is valid with 11 distribution files."

`requirements.md` has no Requirement Status table and no Unresolved Constraints section: every criterion R1.1–R8.4 is active.

### 📋 Audit Summary

| Category | Total | ✅ Conformant | ⚠️ Partial | ❌ Non-conformant | ❓ Unverifiable |
|---|---|---|---|---|---|
| Functional requirements | 38 | 35 | 2 | 1 | 0 |
| Design constraints | 10 | 8 | 2 | 0 | 0 |
| Task completion | 9 | 8 | 1 | 0 | 0 |

**Overall verdict:** 🔴 **Non-conformant**: there is one ❌ finding (R4.3).

---

### 🔍 Functional Requirements

**R1.1** — Directory segment starting with `.` is out of scope ✅
> *Finding:* `Scope._static_file_exclusion` (`skills/okf/scripts/okf_common.py:190-192`) and `_static_dir_exclusion` (`:163-165`) return `dot-directory` for any relative segment that starts with `.`.
> *Evidence:* `tests/test_scope.py:20` (`test_dot_directory_at_any_depth_is_excluded`).

**R1.2** — File name starting with `.` is out of scope ✅
> *Finding:* The same loop covers the file name, because `parts` includes it (`okf_common.py:187-192`).
> *Evidence:* `tests/test_scope.py:27`.

**R1.3** — Only segments below the bundle root count ✅
> *Finding:* `_rel_parts` evaluates `path.relative_to(self.root)` (`okf_common.py:117-121`). Segments above the root are never examined.
> *Evidence:* `tests/test_scope.py:31` (`test_root_under_dot_directory_still_has_in_scope_files`).

**R1.4** — `.okfignore` cannot re-include a dot path ✅
> *Finding:* The dot rule runs before patterns, and `.okfignore` has no negation (`okf_common.py:190-195`).
> *Evidence:* `tests/test_scope.py:41`.

**R1.5** — Defaults and `.okfignore` still exclude ✅
> *Finding:* The `ignore-pattern` rule uses the existing `is_ignored` over `load_ignores` (`okf_common.py:193-195`, `:57-79`).
> *Evidence:* `tests/test_scope.py:46`.

**R2.1** — A `SKILL.md` at any depth, including the root, excludes its subtree ✅
> *Finding:* `_dir_markers` checks for `SKILL.md` in every directory including the root (`okf_common.py:129-130`). `_ancestor_markers` walks from the root to the file's directory (`:144-160`). A target named `SKILL.md` is excluded even before it exists (`:199-200`).
> *Evidence:* `tests/test_scope.py:53, 62, 66`.

**R2.2** — Plugin markers below the root exclude their subtree ✅
> *Finding:* `okf_common.py:131-140` checks `tile.json`, `agent-plugin.yaml` and `.claude-plugin/`, guarded by `directory != self.root`.
> *Evidence:* `tests/test_scope.py:71`.

**R2.3** — Plugin markers at the root do not exclude the bundle ✅
> *Finding:* The `elif directory != self.root` guard is at `okf_common.py:131`.
> *Evidence:* `tests/test_scope.py:80`. In this repo, which has both manifests at its root, `--in-scope rules/okf-documentation.md` reports "in scope".

**R2.4** — Files outside marker directories fall through to the other rules ✅
> *Finding:* When no marker is found, `_ancestor_markers` returns `None` and evaluation continues (`okf_common.py:196-201`).
> *Evidence:* `tests/test_scope.py:15`, `tests/test_consistency.py:7`.

**R3.1** — Git-ignored files are out of scope ✅
> *Finding:* `file_exclusion` → `git_ignored` → `git -C root check-ignore --stdin -z` (`okf_common.py:208-246`). I also verified it with a bundle root in a sub-directory of a git work tree: `scratch/a.md` reported `git-ignored`.
> *Evidence:* `tests/test_scope.py:87`.

**R3.2** — Tracked files are not excluded by `.gitignore` ✅
> *Finding:* `check-ignore` is called without `--no-index` (`okf_common.py:232`).
> *Evidence:* `tests/test_scope.py:92`.

**R3.3** — With no git or no work tree, the git rule is skipped ✅
> *Finding:* `OSError`/`SubprocessError` and any return code other than 0 or 1 produce an empty set (`okf_common.py:235-238`).
> *Evidence:* `tests/test_scope.py:99`.

**R4.1** — `--in-scope` on an in-scope file exits 0 with a message ✅
> *Finding:* `in_scope_mode` (`skills/okf/scripts/okf_validate.py:203-211`).
> *Evidence:* `tests/test_validate_cli.py:8, 21`.

**R4.2** — Out-of-scope paths get a distinct non-zero exit and the rule name ✅
> *Finding:* The code exits 3 (`EXIT_OUT_OF_SCOPE`, `okf_validate.py:31`) and prints `out of scope: <rel> (<rule>: <detail>)` (`:210-211`).
> *Evidence:* `tests/test_validate_cli.py:15, 26`.

**R4.3** — Every consumer reaches the same answer as `--in-scope` ❌ Non-conformant
> *Spec:* WHEN the validator, the index generator, the PostToolUse hook, the guard (R6) and the report (R7) decide whether a file is in scope THEN they SHALL all reach the same answer as `--in-scope` for that file.
>
> *Finding:* The validator walk, the index generator, the guard and the report all call `Scope`, and they agree. The PostToolUse hook does not. It runs `okf_validate.py <file> --quiet` (`skills/okf/hooks/okf_md_hook.py:57-60`). When the bundle root has no `index.md`, the validator still emits `index.md:1: ERROR: bundle root has no index.md` (`okf_validate.py:307-309`), even though the target file was skipped as out of scope (0 files checked). The hook then exits 2 and tells the agent that `<file> is not conformant`, with instructions to give the file OKF frontmatter (`okf_md_hook.py:61-80`).
>
> Reproduced: in a fresh `git init` repo with no root `index.md`, I sent a `Write` payload for `.claude/memory.md` to `okf_md_hook.py`. The result was exit 2 and the message "…/.claude/memory.md is not conformant … every non-reserved .md file needs YAML frontmatter with a non-empty `type`". For the same file, `--in-scope` exits 3 (`dot-directory: .claude`). This is exactly the failure the feature targets: the agent is told to put OKF into an out-of-scope file, and the R6 guard then blocks it. This affects every repo where the plugin is installed but not yet migrated. The new claim in `skills/okf/hooks/README.md` that the scope rules mean "READMEs, skills, agent files and vendored docs never trip it" is false in this case.
>
> *Evidence:* `okf_md_hook.py:49-80`, `okf_validate.py:307-309`. No test covers the PostToolUse hook: `tests/test_consistency.py:7` compares only `Scope.iter_markdown` with `--in-scope`.

**R4.4** — The index generator never writes into or lists out-of-scope directories or files ✅
> *Finding:* The walk is pruned by `dir_exclusion` (`skills/okf/scripts/okf_index.py:152-157`). An excluded start directory returns early (`:146-148`). `build` uses `scope.iter_markdown(directory, recurse=False)` and the per-sub-directory `iter_markdown` for "has docs" (`:88, 99-103`). A directory that is git-ignored is still walked, but it yields no in-scope docs, so `build` returns `""` and nothing is written. I verified this manually.
> *Evidence:* `tests/test_index.py:8, 27`.

**R4.5** — The validator reports no findings for out-of-scope files ✅
> *Finding:* The default mode walks with `scope.iter_markdown` (`okf_validate.py:284-285`), so out-of-scope files are never checked, linked or counted. (The root-index error in R4.3 is attributed to `index.md`, not to the out-of-scope file.)
> *Evidence:* `tests/test_validate_cli.py:32`.

**R5.1** — The rule says "`.md` files in the OKF bundle", not "any `.md` file" ⚠️ Partial
> *Finding:* "any `.md` file" is gone. Line 6 of `rules/okf-documentation.md` now reads "a `.md` file **in the OKF bundle** — under `docs/`, `specs/`, `adr/` or the root `index.md`". The dash clause presents three directories as the definition of the bundle. The real bundle (SKILL.md §5, `Scope`) is every `.md` under the root minus the exclusions, so for example `guides/x.md` or `specs/` siblings such as `rfcs/` are in scope. An agent reading the rule may skip the skill for in-scope files outside those directories. This is instruction-level and changes agent behaviour, so it is not minor.
> *Evidence:* `rules/okf-documentation.md:6-7`. Compare `skills/okf/SKILL.md:214`.

**R5.2** — The skill description and body limit OKF to the bundle and point to `--in-scope` ⚠️ Partial
> *Finding:* The body does both (`skills/okf/SKILL.md:26-30`, `:212-243`). The description limits OKF with the same narrowed directory list as R5.1 ("files under `docs/`, `specs/`, `adr/` and the root `index.md`", `SKILL.md:7-9`), and it does not mention `--in-scope`. The criterion says the description and body together "SHALL tell the agent to run `--in-scope` when it is unsure". The body satisfies this; the description does not.
> *Evidence:* `skills/okf/SKILL.md:3-13`.

**R5.3** — Out-of-scope files are edited in their existing format, with no OKF frontmatter and no `index.md`/`log.md` ✅
> *Evidence:* `rules/okf-documentation.md:21-22`, `skills/okf/SKILL.md:26-30, 40, 297`.

**R5.4** — The migration survey lists only in-scope files using the scope rules ✅
> *Finding:* `git ls-files '*.md'` is replaced by `okf_validate.py . --no-links` and `--report-out-of-scope`, with an explicit warning against `git ls-files` (`skills/okf/MIGRATION.md:8-21`).

**R5.5** — The skill documents R1, R2 and R3 alongside the defaults and `.okfignore` ✅
> *Evidence:* `skills/okf/SKILL.md:212-235` (§5, rules 1–5).

**R6.1** — Writing or editing `index.md`/`log.md` out of scope is blocked ✅
> *Finding:* `okf_markers` adds "reserved file name" (`okf_common.py:308-309`). The guard does not skip reserved names even when the post-edit text is unknown (`skills/okf/hooks/okf_scope_guard.py:100`).
> *Evidence:* `tests/test_guard.py:26`, `tests/test_markers.py:21`.

**R6.2** — Adding `okf_version` is blocked ✅
> *Evidence:* `okf_common.py:312-313`, `tests/test_guard.py:34`, `tests/test_markers.py:26, 30`.

**R6.3** — A new top-level `type` plus a newly added `title`/`description` is blocked ✅
> *Finding:* `okf_common.py:314-315` checks `type` absent before and `{"title","description"} & (now - prior)`. New files count as `before=None`.
> *Evidence:* `tests/test_guard.py:41, 49`, `tests/test_markers.py:34, 40, 44`.

**R6.4** — Everything else is allowed, including pre-existing keys and nested `metadata.type` ✅
> *Finding:* The `top_level_keys` regex matches only unindented keys (`okf_common.py:283-302`).
> *Evidence:* `tests/test_guard.py:58, 63`, `tests/test_markers.py:11, 49, 53`.

**R6.5** — The block message names the file, the rule and the keep-format instruction ✅
> *Evidence:* `okf_scope_guard.py:105-111`, `tests/test_guard.py:41`.

**R6.6** — In-scope or non-`.md` targets are allowed ✅
> *Evidence:* `okf_scope_guard.py:80-81, 91-93`, `tests/test_guard.py:68, 73`.

**R6.7** — Unreadable payloads or internal failures allow the call ✅
> *Finding:* The whole `decide` runs in `try/except Exception → 0`, and missing scripts return `None` (`okf_scope_guard.py:83-85, 114-119`).
> *Evidence:* `tests/test_guard.py:82`.

**R7.1** — The report lists every out-of-scope `index.md`/`log.md` ✅
> *Finding:* `report_mode` calls `okf_markers(path.name, None, …)` on every out-of-scope `.md` (`okf_validate.py:214-247`).
> *Evidence:* `tests/test_validate_cli.py:44` (covers `index.md`; `log.md` is not exercised).

**R7.2** — The report lists files with `okf_version`, or a top-level `type` plus `title`/`description` ✅
> *Evidence:* `okf_validate.py:237`, `tests/test_validate_cli.py:44`. The negative case, `metadata.type`, is also covered.

**R7.3** — Each listed file shows its relative path, the marker and the scope rule ✅
> *Evidence:* `okf_validate.py:239`, with the exact line format asserted in `tests/test_validate_cli.py:44`.

**R7.4** — The report is read-only ✅
> *Finding:* The code only calls `read_text`, and there are no writes in `report_mode`.
> *Evidence:* `tests/test_validate_cli.py:44`, which compares the tree before and after.

**R7.5** — With no hits, the report says so and exits 0 ✅
> *Evidence:* `okf_validate.py:245-247`, `tests/test_validate_cli.py:64`.

**R8.1** — `agent-plugin.yaml` declares the guard as a pre-tool-use hook ✅
> *Evidence:* `agent-plugin.yaml:23-25`. `acr validate` passes.

**R8.2** — The guard finds the scripts the way the PostToolUse hook does ✅
> *Finding:* `find_scripts` is copied from `okf_md_hook.py:21-32`, probing for `okf_common.py` instead of `okf_validate.py` (`okf_scope_guard.py:26-37`). Both probe files ship in the same `scripts/` directory.
> *Evidence:* Code comparison. No test covers the ACR directory layout.

**R8.3** — The hook README shows manual `PreToolUse` registration ✅
> *Evidence:* `skills/okf/hooks/README.md:22-32`.

**R8.4** — `agent-plugin.yaml` and `tile.json` carry the same version ✅
> *Evidence:* Both are `0.2.0` (`agent-plugin.yaml:5`, `tile.json:3`).

---

### 🏗️ Design Constraints

**D1** — One `Scope` object is used by every consumer (design §Overview, §1) ✅
> The validator, index generator, guard and report all construct `Scope`, and the PostToolUse hook reaches it through the validator. No scope logic remains elsewhere: `is_ignored` and `iter_markdown` survive only as wrappers (`okf_common.py:68, 278`). The R4.3 defect lies in how the hook reads the validator's exit code, not in a second scope implementation.

**D2** — Rule order is dot → pattern → skill → plugin → git, with the first match named (design §1 table) ✅
> `okf_common.py:182-213`; `_ancestor_markers` prefers skill over plugin (`:156-160`). Evidence: `tests/test_scope.py:108`.

**D3** — Git is called once per walk with all candidates on stdin (design §Architecture "Performance", §1) ⚠️ Partial (minor)
> `Scope.iter_markdown` batches correctly (`okf_common.py:274`). `report_mode` walks with `os.walk` but calls `scope.file_exclusion(path)` per file (`okf_validate.py:229-230`), which spawns one `git check-ignore` per statically in-scope file. Results are the same; only the process count differs.

**D4** — Dot entries are dropped from `DEFAULT_IGNORES`, and the wrappers are kept (design §1) ✅
> `okf_common.py:22-29, 68-79, 278-280`.

**D5** — Marker detection (`top_level_keys`, `okf_markers`) is regex-based and shared by the guard and the report (design §2) ✅
> `okf_common.py:283-316`; used at `okf_scope_guard.py:102` and `okf_validate.py:237`.

**D6** — Validator CLI contract: mutually exclusive modes, exit codes 0/1/2/3, output strings (design §3 table) ⚠️ Partial (minor)
> The modes and exit codes match (`okf_validate.py:253-270`). The empty-report line is `okf: no out-of-scope files with OKF markers` (`:246`), not the design's `no out-of-scope files with OKF markers`, and the count line has an `okf:` prefix and extra advice (`:243-244`). This is cosmetic.

**D7** — The index generator prunes with `dir_exclusion`, skips an excluded start directory, and lists only in-scope entries (design §4) ✅
> `okf_index.py:88-103, 145-157`.

**D8** — Guard flow: Write/Edit/MultiEdit, content reconstruction, exit 2 with stderr, fail open, copied `find_scripts` (design §5) ✅
> `okf_scope_guard.py:23, 40-65, 68-123`. The message wording differs slightly from the design text ("OKF parts" instead of "OKF keys", and a `--in-scope` hint is added). The content requirements of R6.5 are all present.

**D9** — Instruction and distribution file changes (design §6 table) ✅
> Every listed file is changed as the table describes. `README.md` contents table and plugin-repo note: `README.md:16, 39-42`. Content defects in the rule and SKILL description are reported under R5.1/R5.2.

**D10** — Testing strategy: `tests/` at the repo root, `tmp_path` repos, no reading of manifests or docs (design §Testing Strategy) ✅
> `tests/conftest.py` builds `git init` repos in `tmp_path`. No test reads `README.md`, `tile.json` or `agent-plugin.yaml`: grep hits only create files with those names inside throwaway repos.

---

### ✅ Task Completion

| Task | Claimed | Verdict | Note |
|---|---|---|---|
| 1.1 Scope + Exclusion | [x] | ✅ | `okf_common.py:82-280`; `tests/conftest.py`, `tests/test_scope.py` (15 tests) |
| 1.2 top_level_keys / okf_markers | [x] | ✅ | `okf_common.py:283-316`; `tests/test_markers.py` (11 tests) |
| 2.1 Validator on Scope + `--in-scope` | [x] | ✅ | `okf_validate.py:203-211, 279-309`; `tests/test_validate_cli.py:8-42` |
| 2.2 `--report-out-of-scope` | [x] | ✅ | `okf_validate.py:214-247`; `tests/test_validate_cli.py:44-68` |
| 2.3 Index generator on Scope | [x] | ✅ | `okf_index.py:80-157`; `tests/test_index.py` |
| 2.4 Consistency test | [x] | ✅ | `tests/test_consistency.py:7`. Done as the task specifies, but its scope does not cover the PostToolUse hook (see R4.3) |
| 3.1 PreToolUse guard | [x] | ✅ | `skills/okf/hooks/okf_scope_guard.py`; `tests/test_guard.py` (12 tests) |
| 4.1 Reword rule, skill, migration | [x] | ⚠️ | All three files are reworded; the rule and the SKILL description still define the bundle as `docs/`, `specs/`, `adr/` (R5.1, R5.2) |
| 4.2 Register guard, bump versions | [x] | ✅ | `agent-plugin.yaml:5, 23-25`, `tile.json:3`, hooks README, README; `acr validate` passes; 51 tests pass |

No task carries a `BLOCKED:`, `CHECK:`, `ASSUMED:`, `WITHDRAWN:` or `NARROWED:` annotation.

---

### 🔗 Traceability Table

| ID | Criterion | Implemented at | Verdict | Test found |
|---|---|---|---|---|
| R1.1 | Dot directory segment → out | `okf_common.py:190-192` | ✅ | `tests/test_scope.py:20` |
| R1.2 | Dot file name → out | `okf_common.py:190-192` | ✅ | `tests/test_scope.py:27` |
| R1.3 | Only path below root counts | `okf_common.py:117-121` | ✅ | `tests/test_scope.py:31` |
| R1.4 | `.okfignore` cannot re-include dot path | `okf_common.py:190-195` | ✅ | `tests/test_scope.py:41` |
| R1.5 | Defaults + `.okfignore` still exclude | `okf_common.py:193-195` | ✅ | `tests/test_scope.py:46` |
| R2.1 | SKILL.md at any depth incl. root | `okf_common.py:129-130, 144-160, 199-200` | ✅ | `tests/test_scope.py:53, 62, 66` |
| R2.2 | Plugin markers below root | `okf_common.py:131-140` | ✅ | `tests/test_scope.py:71` |
| R2.3 | Plugin markers at root ignored | `okf_common.py:131` | ✅ | `tests/test_scope.py:80` |
| R2.4 | Other files decided by other rules | `okf_common.py:196-201` | ✅ | `tests/test_scope.py:15` |
| R3.1 | Git-ignored → out | `okf_common.py:208-246` | ✅ | `tests/test_scope.py:87` |
| R3.2 | Tracked file stays in | `okf_common.py:232` | ✅ | `tests/test_scope.py:92` |
| R3.3 | No git → rule skipped | `okf_common.py:235-238` | ✅ | `tests/test_scope.py:99` |
| R4.1 | `--in-scope` exit 0 | `okf_validate.py:203-211` | ✅ | `tests/test_validate_cli.py:8` |
| R4.2 | `--in-scope` exit 3 + rule | `okf_validate.py:31, 210-211` | ✅ | `tests/test_validate_cli.py:15, 26` |
| R4.3 | All consumers agree with `--in-scope` | `okf_md_hook.py:57-80`, `okf_validate.py:307-309` | ❌ | `tests/test_consistency.py:7` (walk only; no hook test) |
| R4.4 | Index never writes/lists out of scope | `okf_index.py:88-103, 145-157` | ✅ | `tests/test_index.py:8, 27` |
| R4.5 | Validator: no findings for out-of-scope files | `okf_validate.py:284-285` | ✅ | `tests/test_validate_cli.py:32` |
| R5.1 | Rule says "in the OKF bundle" | `rules/okf-documentation.md:6-7` | ⚠️ | none (prose; audit only) |
| R5.2 | Skill limits to bundle + `--in-scope` | `skills/okf/SKILL.md:3-13, 26-30` | ⚠️ | none (prose; audit only) |
| R5.3 | Out-of-scope: keep format, no OKF | `rules/okf-documentation.md:21-22`, `SKILL.md:26-30` | ✅ | none (prose; audit only) |
| R5.4 | Migration survey uses scope tooling | `skills/okf/MIGRATION.md:8-21` | ✅ | none (prose; audit only) |
| R5.5 | Skill documents R1–R3 | `skills/okf/SKILL.md:212-235` | ✅ | none (prose; audit only) |
| R6.1 | Block index.md/log.md out of scope | `okf_common.py:308-309`, `okf_scope_guard.py:100` | ✅ | `tests/test_guard.py:26` |
| R6.2 | Block added `okf_version` | `okf_common.py:312-313` | ✅ | `tests/test_guard.py:34` |
| R6.3 | Block new type + title/description | `okf_common.py:314-315` | ✅ | `tests/test_guard.py:41, 49` |
| R6.4 | Allow everything else | `okf_common.py:283-316` | ✅ | `tests/test_guard.py:58, 63` |
| R6.5 | Block message content | `okf_scope_guard.py:105-111` | ✅ | `tests/test_guard.py:41` |
| R6.6 | Allow in-scope / non-.md | `okf_scope_guard.py:80-81, 91-93` | ✅ | `tests/test_guard.py:68, 73` |
| R6.7 | Fail open | `okf_scope_guard.py:83-85, 114-119` | ✅ | `tests/test_guard.py:82` |
| R7.1 | Report lists out-of-scope index/log | `okf_validate.py:214-247` | ✅ | `tests/test_validate_cli.py:44` (index.md only) |
| R7.2 | Report lists okf_version / type+title/desc | `okf_validate.py:237` | ✅ | `tests/test_validate_cli.py:44` |
| R7.3 | Report line: path, marker, rule | `okf_validate.py:239` | ✅ | `tests/test_validate_cli.py:44` |
| R7.4 | Report read-only | `okf_validate.py:214-247` | ✅ | `tests/test_validate_cli.py:44` |
| R7.5 | Empty report message, exit 0 | `okf_validate.py:245-247` | ✅ | `tests/test_validate_cli.py:64` |
| R8.1 | ACR pre-tool-use hook declared | `agent-plugin.yaml:23-25` | ✅ | none (manifest; audit only) |
| R8.2 | Guard finds scripts like PostToolUse hook | `okf_scope_guard.py:26-37` | ✅ | none |
| R8.3 | Hook README PreToolUse snippet | `skills/okf/hooks/README.md:22-32` | ✅ | none (docs; audit only) |
| R8.4 | Versions in lockstep | `agent-plugin.yaml:5`, `tile.json:3` | ✅ | none (manifest; audit only) |

---

### 🚨 Priority Findings

1. **R4.3 (❌, blocker): the PostToolUse hook contradicts `--in-scope` when the bundle root has no `index.md`.**
   - *What:* `okf_md_hook.py` runs the validator on the edited file and treats exit 1 as "this file is not conformant". The validator always adds the root `index.md` check (`okf_validate.py:307-309`), even when the target file was skipped as out of scope. The hook then blocks a write to `.claude/memory.md`, `skills/x/notes.md`, or similar files, and tells the agent to add OKF frontmatter to them. Reproduced in a fresh repo.
   - *Where to fix:* Either run the root-index check only when the walk checked at least one file, or only in a whole-bundle run; or have `okf_md_hook.py` query `--in-scope` (or `Scope`) first and return 0 when the file is out of scope. Add a hook test for an out-of-scope file in a repo without a root `index.md`, and correct the claim in `skills/okf/hooks/README.md` ("never trip it").
2. **R5.1 / R5.2 / Task 4.1 (⚠️, major): the rule and the SKILL description define the bundle as `docs/`, `specs/`, `adr/` and the root `index.md`.**
   - *Where:* `rules/okf-documentation.md:6-7`, `skills/okf/SKILL.md:7-9`.
   - *Action:* Describe the bundle as every `.md` under the bundle root except the §5 exclusions, or mark those directories as examples ("e.g."). Add the `--in-scope` hint to the SKILL description if R5.2 is read as applying to the description too, or clarify R5.2.
3. **D3 (⚠️, minor):** `report_mode` spawns one `git check-ignore` per file instead of batching (`okf_validate.py:229-230`).
4. **D6 (⚠️, minor):** The report's output strings carry an `okf:` prefix that the design table does not show (`okf_validate.py:243-246`). Align the design or the code.

---

### ❓ Unverifiable Items

None.

---

### Spec Clarifications Needed

- **R5.2:** Must the skill *description* itself mention `--in-scope`, or is the body enough? The criterion names "description and body" jointly.

### Scope Creep / Undocumented Behaviour

- The guard's block message adds the sentence "Check a path with `okf_validate.py --in-scope <path>`." (`okf_scope_guard.py:110`). This is harmless.
- `--in-scope` and `--report-out-of-scope` honour `--root` (`okf_validate.py:205, 219`). This is not in the design table.
- `--report-out-of-scope` accepts a single-file target (`okf_validate.py:221-222`).
- `README.md` gains a "Tests" section.

### Footnotes (not conformance)

- When no `.git`, `.okfignore` or `index.md` ancestor exists, `find_root` falls back to the file's own directory. A file in `~/.claude/memory/` outside any repo would then be evaluated relative to `~/.claude/memory/` and read as in scope. This is pre-existing root-discovery behaviour, outside R1–R3.
- The test gaps behind ✅ verdicts: `log.md` in the report (R7.1), and the ACR layout for `find_scripts` (R8.2).

### Review result

```yaml
review_result:
  stage: implementation
  reviewer: spec-auditor
  round: 1
  counts: {blocker: 1, major: 3, minor: 3}
  findings:
    - {id: R4.3, severity: blocker, verdict: "❌", summary: "PostToolUse hook blocks out-of-scope .md edits and demands OKF frontmatter when bundle root lacks index.md (okf_md_hook.py:57-80 + okf_validate.py:307-309)"}
    - {id: R5.1, severity: major, verdict: "⚠️", summary: "Rule defines the bundle as docs/, specs/, adr/ + root index.md, narrower than the scope rules (rules/okf-documentation.md:6-7)"}
    - {id: R5.2, severity: major, verdict: "⚠️", summary: "SKILL description uses the same narrowed bundle definition and omits --in-scope (SKILL.md:7-9)"}
    - {id: TASK-4.1, severity: major, verdict: "⚠️", summary: "Rewording task leaves the narrowed bundle definition in rule and SKILL description"}
    - {id: D3, severity: minor, verdict: "⚠️", summary: "report_mode runs git check-ignore per file instead of one batch (okf_validate.py:229-230)"}
    - {id: D6, severity: minor, verdict: "⚠️", summary: "Report output strings carry an okf: prefix not in the design table (okf_validate.py:243-246)"}
    - {id: SCOPE, severity: minor, verdict: "⚠️", summary: "Undocumented extras: --root on new modes, single-file report target, extra guard hint, README Tests section"}
```

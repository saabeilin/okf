# Implementation Plan

## Progress Summary

- **Total Tasks**: 9
- **Completed**: 9
- **Remaining**: 0
- **Progress**: 100%

## Tasks

### Phase 1: Scope core

- [x] 1.1 Implement `Exclusion` and `Scope` in okf_common.py
    - Add `Exclusion` dataclass and `Scope` with `file_exclusion`, `dir_exclusion`,
      `in_scope`, `git_ignored`, `iter_markdown` per design §1, rule order dot →
      pattern → skill marker → plugin marker → git
    - Evaluate on the path relative to root only; target named `SKILL.md` counts as a
      skill marker; plugin markers only strictly below root
    - `git_ignored` batches `git -C root check-ignore --stdin -z`, caches, returns an empty
      set on any failure
    - Drop dot entries from `DEFAULT_IGNORES`; keep `is_ignored` and a module-level
      `iter_markdown` wrapper delegating to `Scope`
    - Add `tests/conftest.py` (sys.path to `skills/okf/scripts` and `skills/okf/hooks`,
      `make_repo` fixture with optional `git init`) and `tests/test_scope.py` covering
      every rule, its reason, root under a dot-directory, SKILL.md at root vs manifest at
      root, tracked file matching `.gitignore`, no-git fallback, directory pruning
    - Files: skills/okf/scripts/okf_common.py, tests/conftest.py, tests/test_scope.py
    - Requirements: [R1.1], [R1.2], [R1.3], [R1.4], [R1.5], [R2.1], [R2.2], [R2.3],
      [R2.4], [R3.1], [R3.2], [R3.3]
    - Depends on: none

- [x] 1.2 Implement `top_level_keys` and `okf_markers` in okf_common.py
    - Regex-based top-level key extraction from a frontmatter block; `None` when absent
    - Marker rules per design §2; `before=None` means no frontmatter before
    - Tests: no frontmatter, nested `metadata.type`, unparseable YAML, each marker branch,
      pre-existing keys never trigger
    - Files: skills/okf/scripts/okf_common.py, tests/test_markers.py
    - Requirements: [R6.1], [R6.2], [R6.3], [R6.4], [R7.1], [R7.2]
    - Depends on: none

### Phase 2: Script integration

- [x] 2.1 Switch okf_validate.py to `Scope` and add `--in-scope`
    - Default mode walks with `Scope.iter_markdown`; root `index.md` check uses
      `Scope.in_scope`
    - `--in-scope PATH`: works on non-existent paths; `in scope: <rel>` exit 0, or
      `out of scope: <rel> (<rule>: <detail>)` exit 3; non-`.md` → `not-markdown`
    - Tests: exit codes and messages; out-of-scope files produce no findings
    - Files: skills/okf/scripts/okf_validate.py, tests/test_validate_cli.py
    - Requirements: [R4.1], [R4.2], [R4.5]
    - Depends on: 1.1

- [x] 2.2 Add `--report-out-of-scope` to okf_validate.py
    - Walk every `*.md` under target skipping `.git`; keep excluded files with markers
      from `okf_markers(name, None, top_level_keys(text))`
    - Line format `<rel>: <markers> (<rule>: <detail>)`, a count, or
      `no out-of-scope files with OKF markers`; always exit 0; read-only
    - Tests: hits listed with marker and rule; empty report; tree unchanged after run
    - Files: skills/okf/scripts/okf_validate.py, tests/test_validate_cli.py
    - Requirements: [R7.1], [R7.2], [R7.3], [R7.4], [R7.5]
    - Depends on: 1.2, 2.1

- [x] 2.3 Switch okf_index.py to `Scope`
    - Directory walk pruned by `Scope.dir_exclusion`; skip an excluded start directory
    - `build` lists only in-scope documents and subdirectories with in-scope docs
    - Tests: no `index.md` written into excluded dirs; excluded entries not listed
    - Files: skills/okf/scripts/okf_index.py, tests/test_index.py
    - Requirements: [R4.4]
    - Depends on: 1.1

- [x] 2.4 Add the cross-component consistency test
    - Mixed tree: set yielded by `Scope.iter_markdown` equals the set `--in-scope` accepts
    - Files: tests/test_consistency.py
    - Requirements: [R4.3]
    - Depends on: 2.1

### Phase 3: Guard

- [x] 3.1 Implement the PreToolUse guard
    - `skills/okf/hooks/okf_scope_guard.py` per design §5: Write/Edit/MultiEdit content
      reconstruction, `find_scripts` copied from okf_md_hook.py, block with exit 2 and the
      design's message, fail open on any error
    - Tests via subprocess with JSON payloads: each block case, memory file with
      `metadata.type` allowed, edit keeping existing keys allowed, in-scope and non-`.md`
      allowed, garbage stdin allowed, message names file, rule and format instruction
    - Files: skills/okf/hooks/okf_scope_guard.py, tests/test_guard.py
    - Requirements: [R6.1], [R6.2], [R6.3], [R6.4], [R6.5], [R6.6], [R6.7], [R8.2]
    - Depends on: 1.1, 1.2

### Phase 4: Instructions and distribution

- [x] 4.1 Reword rule, skill and migration playbook
    - Rule: bundle-scoped wording, scope summary, out-of-scope handling
    - SKILL.md: description, new scope section replacing the ignore section, `--in-scope`
      and report in validate section, guard in hook section, done-checklist item
    - MIGRATION.md: survey via scope tooling, wire both hooks
    - Files: rules/okf-documentation.md, skills/okf/SKILL.md, skills/okf/MIGRATION.md
    - Requirements: [R5.1], [R5.2], [R5.3], [R5.4], [R5.5]
    - Depends on: 2.1, 2.2, 3.1

- [x] 4.2 Register the guard and bump versions
    - agent-plugin.yaml: hook `okf-scope-guard`, `event: pre-tool-use`; version 0.2.0
    - tile.json version 0.2.0; hooks/README.md PreToolUse snippet and behaviour;
      README.md contents table and plugin-repo note
    - Run `acr validate` and the full test suite
    - Files: agent-plugin.yaml, tile.json, skills/okf/hooks/README.md, README.md
    - Requirements: [R8.1], [R8.3], [R8.4]
    - Depends on: 3.1

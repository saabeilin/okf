# Requirements Document

## Introduction

The `okf` plugin makes agents write repository documentation in the Open Knowledge Format
(OKF v0.2). It does this through an always-on rule, a skill, a validator, an index
generator and a PostToolUse hook. In practice agents also apply OKF to Markdown files that
are not repository knowledge: skills bundled with the repository, and the memory and
internal files that Claude Code, Codex, Copilot and similar tools keep inside the repo.
Agents add OKF frontmatter to those files and create `index.md` / `log.md` next to them,
which corrupts files that other tools own.

The scripts already skip a hand-maintained deny-list of paths, but the rule and the skill
tell the agent to apply OKF to "any `.md` file", the migration survey lists every tracked
`.md` file, and nothing stops an edit to an out-of-scope file. The deny-list also misses
agent directories that did not exist when it was written.

This feature defines one scope for the OKF bundle, makes every part of the plugin use it,
blocks edits that turn an out-of-scope file into an OKF document, and gives the repository
owner a read-only report of past damage. The users are repository owners who install the
plugin and the coding agents that write documentation under it.

## Requirements

### R1: Dot-directories are outside the bundle

**User Story:** As a repository owner, I want every dot-directory excluded from OKF, so
that agent configuration, memory and tooling files are never treated as documentation,
including directories created by agents that do not exist yet.

#### Acceptance Criteria

- **R1.1** WHEN a `.md` file's path relative to the bundle root contains a directory
  segment that starts with `.` THEN the plugin SHALL treat the file as out of scope.
- **R1.2** WHEN a `.md` file's own name starts with `.` THEN the plugin SHALL treat the
  file as out of scope.
- **R1.3** WHEN the bundle root itself lies under a dot-directory (for example
  `~/.herdr/worktrees/<repo>/`) THEN the plugin SHALL evaluate R1.1 and R1.2 on the path
  relative to the bundle root only, and SHALL NOT treat files as out of scope because of
  segments above the bundle root.
- **R1.4** IF `.okfignore` contains a pattern that would re-include a path under a
  dot-directory THEN the plugin SHALL still treat that path as out of scope.
- **R1.5** WHEN the bundle root's existing defaults and `.okfignore` patterns exclude a
  path THEN the plugin SHALL continue to treat it as out of scope.

### R2: Skill and plugin directories are outside the bundle

**User Story:** As a maintainer of a repository that bundles skills or plugins, I want
skill and plugin directories excluded from OKF wherever they sit, so that their Markdown
keeps the format its tooling expects.

#### Acceptance Criteria

- **R2.1** WHEN a directory at any depth, including the bundle root, contains a file
  named `SKILL.md` THEN the plugin SHALL treat every `.md` file in that directory and its
  subdirectories as out of scope.
- **R2.2** WHEN a directory below the bundle root contains `tile.json`,
  `agent-plugin.yaml` or a `.claude-plugin/` directory THEN the plugin SHALL treat every
  `.md` file in that directory and its subdirectories as out of scope.
- **R2.3** WHEN the bundle root itself contains `tile.json`, `agent-plugin.yaml` or a
  `.claude-plugin/` directory THEN the plugin SHALL NOT treat the bundle as out of scope
  because of that marker.
- **R2.4** WHEN a `.md` file is not under any directory named in R2.1 or R2.2 THEN the
  plugin SHALL decide its scope by the other scope rules only.

### R3: Git-ignored files are outside the bundle

**User Story:** As a repository owner, I want files that git ignores excluded from OKF,
so that local memory, session and scratch files are never converted.

#### Acceptance Criteria

- **R3.1** WHEN git reports a `.md` file as ignored THEN the plugin SHALL treat the file
  as out of scope.
- **R3.2** WHEN a `.md` file is tracked by git THEN the plugin SHALL NOT treat it as out
  of scope under this requirement, even if a `.gitignore` pattern matches it.
- **R3.3** IF the bundle root is not inside a git work tree, or git is not available,
  THEN the plugin SHALL skip this rule and decide scope by the other rules.

### R4: One scope query

**User Story:** As an agent working under the `okf` rule, I want a single command that
tells me whether a file belongs to the OKF bundle, so that I do not guess from prose.

#### Acceptance Criteria

- **R4.1** WHEN `okf_validate.py --in-scope <path>` is run on an in-scope `.md` file THEN
  it SHALL exit 0 and print that the file is in scope.
- **R4.2** WHEN `okf_validate.py --in-scope <path>` is run on an out-of-scope path THEN it
  SHALL exit with a distinct non-zero code and print which rule excluded it (dot-directory,
  skill or plugin marker, git-ignored, or ignore pattern).
- **R4.3** WHEN the validator, the index generator, the PostToolUse hook, the guard (R6)
  and the report (R7) decide whether a file is in scope THEN they SHALL all reach the same
  answer as `--in-scope` for that file.
- **R4.4** WHEN the index generator walks the bundle THEN it SHALL NOT create or update
  an `index.md` in any out-of-scope directory and SHALL NOT list out-of-scope files.
- **R4.5** WHEN the validator checks the bundle THEN it SHALL report no findings for
  out-of-scope files.

### R5: Instructions are bound to the bundle

**User Story:** As a repository owner, I want the rule, the skill and the migration
playbook to tell agents to apply OKF only inside the bundle, so that agents stop
converting files the scripts would skip.

#### Acceptance Criteria

- **R5.1** WHEN the rule `okf-documentation` states which files OKF applies to THEN it
  SHALL say "`.md` files in the OKF bundle" and SHALL NOT say "any `.md` file".
- **R5.2** WHEN the `okf` skill description and body state which files OKF applies to
  THEN they SHALL limit OKF to the bundle and SHALL tell the agent to run `--in-scope`
  when it is unsure.
- **R5.3** WHEN the rule or the skill tells the agent what to do with an out-of-scope
  `.md` file THEN it SHALL tell the agent to edit the file in its existing format and
  SHALL forbid adding OKF frontmatter or creating `index.md` / `log.md` next to it.
- **R5.4** WHEN the migration playbook surveys candidate files THEN it SHALL list only
  in-scope files, using the plugin's scope rules, and SHALL NOT use a plain list of every
  tracked `.md` file.
- **R5.5** WHEN the skill documents the scope rules THEN it SHALL describe R1, R2 and R3
  in addition to the existing defaults and `.okfignore`.

### R6: Guard against turning out-of-scope files into OKF documents

**User Story:** As a repository owner using Claude Code, I want edits that turn an
out-of-scope file into an OKF document blocked before they happen, so that a wrong edit
never reaches disk, while normal edits to those files still work.

#### Acceptance Criteria

- **R6.1** WHEN an agent writes or edits a file named `index.md` or `log.md` at an
  out-of-scope path THEN the guard SHALL block the tool call.
- **R6.2** WHEN an edit to an out-of-scope `.md` file adds an `okf_version` key to its
  frontmatter THEN the guard SHALL block the tool call.
- **R6.3** WHEN an edit to an out-of-scope `.md` file results in frontmatter with a
  top-level `type` key, AND the file had no top-level `type` key before the edit (a new
  file counts as having none), AND the same edit adds a top-level `title` or
  `description` key THEN the guard SHALL block the tool call.
- **R6.4** WHEN an edit to an out-of-scope `.md` file matches none of R6.1–R6.3 THEN the
  guard SHALL allow the tool call. This includes frontmatter keys that were already in
  the file before the edit, and a nested `metadata.type` key.
- **R6.5** WHEN the guard blocks a tool call THEN it SHALL tell the agent which file was
  blocked, which scope rule makes it out of scope, and that the file must keep its
  existing format.
- **R6.6** WHEN the target file is in scope, or is not a `.md` file THEN the guard SHALL
  allow the tool call.
- **R6.7** IF the guard cannot read the hook payload or fails internally THEN it SHALL
  allow the tool call, matching the existing PostToolUse hook's behaviour.

### R7: Read-only report of out-of-scope OKF markers

**User Story:** As the owner of a repository that was converted before this fix, I want a
list of out-of-scope files that already look like OKF documents, so that I can review and
revert them by hand.

#### Acceptance Criteria

- **R7.1** WHEN the owner runs the validator's report option on a bundle THEN it SHALL
  list every out-of-scope `index.md` and `log.md` file.
- **R7.2** WHEN the owner runs the report THEN it SHALL list every out-of-scope `.md` file
  whose frontmatter has an `okf_version` key, or both a top-level `type` key and a
  top-level `title` or `description` key.
- **R7.3** WHEN the report lists a file THEN it SHALL show the file's path relative to the
  bundle root, which marker it found, and which scope rule makes the file out of scope.
- **R7.4** WHEN the report runs THEN it SHALL NOT change, create or delete any file.
- **R7.5** WHEN the report finds no files THEN it SHALL say so and exit 0.

### R8: Distribution covers the new guard

**User Story:** As a repository owner installing the plugin through ACR or tessl, I want
the guard installed and documented with the rest of the plugin, so that I do not have to
wire it up by hand.

#### Acceptance Criteria

- **R8.1** WHEN the plugin is installed through ACR THEN `agent-plugin.yaml` SHALL declare
  the guard as a pre-tool-use hook alongside the existing post-tool-use hook.
- **R8.2** WHEN the guard is installed by ACR into an agent's hooks directory THEN it
  SHALL find the skill's scripts the same way the existing PostToolUse hook does.
- **R8.3** WHEN a repository owner reads the hook documentation THEN it SHALL show how to
  register the guard in `.claude/settings.json` for a manual install.
- **R8.4** WHEN the plugin version changes for this feature THEN `agent-plugin.yaml` and
  `tile.json` SHALL carry the same version.

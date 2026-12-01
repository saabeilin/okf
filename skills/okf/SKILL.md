---
name: okf
description: >
  Open Knowledge Format (OKF v0.2) is the mandatory documentation format for all
  repositories: every Markdown document carries YAML frontmatter with a `type`,
  every directory has an `index.md`, and the repo root has a bundle-root
  `index.md`. Use this skill ALWAYS BEFORE creating or editing a `.md` file in
  the repo's OKF bundle — every `.md` under the repo root except skills, plugin
  trees, agent memory, git-ignored files and anything under a dot-directory,
  which keep their own format (typically `docs/`, `specs/`, `adr/`, root
  `index.md`). When unsure whether a file is in the bundle, run
  `okf_validate.py --in-scope <path>`. Also use it when asked to convert
  a repo to OKF, add or fix documentation frontmatter, refresh an `index.md` or
  `log.md`, check whether docs are OKF-conformant, or when a hook reports an OKF
  violation.
---

# OKF — Open Knowledge Format for repository docs

Spec: <https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/main/SPEC.md> (v0.2).
Condensed field reference: [REFERENCE.md](REFERENCE.md). One-time repo conversion:
[MIGRATION.md](MIGRATION.md).

**Plain Markdown docs are no longer acceptable.** Every `.md` file in the OKF bundle is
either a *concept document* (has frontmatter) or a *reserved file* (`index.md`,
`log.md` — never frontmatter, except the bundle root's `okf_version`).

**Files outside the bundle are not yours to convert.** Skills (`SKILL.md` trees), plugin
trees, agent memory and anything under a dot-directory (`.claude/`, `.codex/`,
`.github/`, …) keep the format their own tooling expects. Edit them in that format; never
add OKF frontmatter to them and never create `index.md` or `log.md` beside them. §5 lists
the scope rules; when unsure, run `okf_validate.py --in-scope <path>`.

---

## 0. The 30-second rule set

Before you write a Markdown file, answer three questions:

| Question | Answer |
|---|---|
| Is it outside the bundle (§5)? | Not an OKF file → edit it in its existing format and stop here. |
| Is it `index.md` or `log.md`? | Reserved file → §3 / §4. **No frontmatter** (except bundle-root `okf_version`). |
| Is it any other `.md` in the bundle? | Concept document → **must** open with a frontmatter block containing a non-empty `type`. |
| Did I add, rename, delete or retitle a document? | Update the enclosing `index.md`, and append an entry to the nearest `log.md`. |

Then run the validator (§6). Do not report documentation work as done until it exits 0.

---

## 1. Bundle layout

The **bundle root is the repository root**. Typical shape:

```
index.md                 # bundle root: okf_version + links into docs/ and specs/
log.md                   # optional, repo-level documentation history
docs/
  index.md
  architecture.md
  runbooks/
    index.md
    failover.md
specs/
  index.md
  order-api.md
references/              # convention: mirrored external material, code, run instructions
```

Rules:

1. The repo root **must** have `index.md`, and it is the only place `okf_version` appears:
   frontmatter is exactly `okf_version: "0.2"`.
2. Every directory that contains concept documents **should** have its own `index.md`.
3. Existing `docs/` and `specs/` trees keep their paths — OKF is a format change, not a
   reorganisation. Do not move files just to adopt OKF.
4. `README.md` stays a human-facing README. It is **not** part of the knowledge tree:
   list it in `.okfignore` (§5) rather than bolting frontmatter onto it, and point readers
   to `index.md` from it.

---

## 2. Concept documents

Minimum viable document:

```markdown
---
type: Specification
title: Order API
description: Contract and semantics of the public order-placement API.
---

# Overview
...
```

### Frontmatter fields

**Required**

- `type` — short string naming the kind of concept. Non-empty. This is the *only*
  hard requirement in the spec.

**Recommended on every doc**

- `title` — human-readable display name.
- `description` — one sentence. Reused verbatim as the `index.md` entry description.
- `tags` — YAML list of strings, e.g. `[orders, api, public]`.
- `resource` — URI of the underlying asset, when the doc describes something that exists
  elsewhere (a table, a service, a dashboard, a repo).

**Provenance / trust / lifecycle** — add when known, never invent:

```yaml
generated: { by: reference_agent/gemini-2.5-pro, at: 2026-05-28T14:30:00Z }
verified:  { by: "human:sergei.beilin2", at: 2026-06-30T14:00:00Z }
status: stable            # draft | stable | deprecated  (default: stable)
stale_after: 2027-01-01T00:00:00Z
sources:
  - id: rfc-orders
    resource: https://example.com/rfc/orders
    title: Orders RFC
    author: "human:jdoe"
    last_modified: 2026-04-02T09:00:00Z
```

Actor strings take one of three forms: `<producer>/<version>` for agents,
`human:<id>` for people, `process:<id>` for automation. Quote values containing `:`.
Datetimes are ISO 8601 **with an explicit UTC offset** (`2026-06-30T14:00:00Z`).

Trust tier is *derived*, never written: no `verified` → unverified; only non-`human:`
actors → machine-confirmed; any `human:` actor → human-reviewed. So **never write a
`verified` entry on a human's behalf** — that silently upgrades the trust tier. When you
author a doc, write `generated`, and leave `verified` for the reviewer.

### Type vocabulary

`type` is free-form, but stay consistent within a repo. Reuse a value already present in
the repo before coining a new one (`grep -h '^type:' -r docs specs | sort | uniq -c`).
House vocabulary for service repos:

`Service` · `Specification` · `Architecture` · `ADR` · `Runbook` · `Playbook` ·
`How-To` · `Reference` · `Concept` · `Data Model` · `BigQuery Table` · `Metric` ·
`API` · `Attested Computation`

### Body

Plain Markdown. Conventional headings when they apply: `# Schema` (structured asset
description), `# Examples`, `# Computation` (Attested Computation only). Keep the H1 out
of the body if `title` already carries it, or repeat it — both are conformant; be
consistent per repo.

### Cross-links

Prefer **bundle-relative absolute** links — `[customers](/specs/customers.md)` — they
survive file moves within the bundle. Relative (`./sibling.md`) is allowed. Always link
to the `.md` file, not a rendered URL. Broken links are tolerated by consumers, so a link
to a doc you are about to write is fine.

For `type: Attested Computation` documents (`runtime` is required, agents may supply
parameter *values* but must never edit the computation) see [REFERENCE.md](REFERENCE.md).

---

## 3. `index.md` (reserved)

No frontmatter, except the bundle root, which carries **only** `okf_version: "0.2"`.
Body is one or more `#` sections of bullet entries. Entry descriptions are copied from
the linked document's `description`. Directory entries end with `/`.

```markdown
# Specifications

* [Order API](order-api.md) - Contract and semantics of the public order-placement API.
* [Pricing](pricing.md) - How list price, discounts and taxes compose into a final price.

# Subdirectories

* [runbooks/](runbooks/) - Operational procedures for on-call engineers.
```

Regenerate rather than hand-maintain:

```bash
python3 "$OKF_SKILL/scripts/okf_index.py" .            # every directory, recursively
python3 "$OKF_SKILL/scripts/okf_index.py" docs/runbooks --no-recurse
```

`okf_index.py` preserves existing section headings for links it still finds, so
hand-authored grouping survives a refresh.

---

## 4. `log.md` (reserved)

Optional, at any level; records the history of that scope, **newest first**. No
frontmatter. Date headings are ISO `YYYY-MM-DD`.

```markdown
# Directory Update Log

## 2026-09-16
* **Creation**: Added [Order API](/specs/order-api.md).
* **Update**: Reworked failover steps in [Failover](/docs/runbooks/failover.md).
```

Leading bold word is convention: `**Creation**`, `**Update**`, `**Deprecation**`,
`**Initialization**`. Append to an existing date heading when one matches today; do not
rewrite past entries. Only log substantive changes — not typo fixes.

---

## 5. Scope — what is in the bundle

The OKF bundle is every `.md` file under the bundle root (the repo root) **except**
those excluded by these rules, checked in this order:

1. **Dot-directories** — any path segment, or the file name, starting with `.`
   (`.claude/`, `.codex/`, `.github/`, `.kiro/`, `.venv/`, `.notes.md`, …). Always out;
   nothing can put them back. Only the path below the bundle root counts, so a repo
   checked out under `~/.herdr/worktrees/` is still in scope.
2. **Ignore patterns** — the defaults (`README.md`, `CHANGELOG.md`, `CONTRIBUTING.md`,
   `LICENSE.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `AGENTS.md`, `CLAUDE.md`,
   `graphify-out/**`, `node_modules/**`, `vendor/**`, `venv/**`, `target/**`, `build/**`,
   `dist/**`, `site-packages/**`) plus the root `.okfignore`.
3. **Skill directories** — a directory holding `SKILL.md`, at any depth including the
   root, with everything below it.
4. **Plugin directories** — a directory *below* the root holding `tile.json`,
   `agent-plugin.yaml` or `.claude-plugin/`, with everything below it. A manifest at the
   root does not take the repo out of scope, so a plugin repo can still have OKF `docs/`.
5. **Git-ignored files** — anything `git check-ignore` reports (tracked files never
   are). Skipped when there is no git.

`.okfignore` is a **house extension** (the spec has no ignore mechanism), honoured by the
scripts in this skill only: gitignore-style globs for `.md` files that are deliberately
*not* knowledge documents, e.g. `rules/**` in a plugin repo or `docs/vendor/**`. Be
honest about what you park there.

Ask the scripts rather than guessing:

```bash
python3 "$OKF_SKILL/scripts/okf_validate.py" --in-scope path/to/file.md   # exit 0 in, 3 out
```

Every script — validator, index generator and both hooks — uses these same rules.

---

## 6. Validate — always

`$OKF_SKILL` below is this skill's own directory (the one holding this `SKILL.md`) —
`.agents/skills/tessl__okf`, `.claude/skills/okf`, `.claude/skills/acr__saabeilin__okf__okf`
(ACR), or a tessl plugin path, depending on how it was installed. Resolve it once per
session:

```bash
OKF_SKILL=$(ls -d {.agents/skills/tessl__okf,.claude/skills/okf,.{claude,codex,cursor}/skills/acr__*__okf,.tessl/plugins/*/okf/skills/okf,~/.tessl/plugins/*/okf/skills/okf,~/.claude/skills/okf} 2>/dev/null | head -1)
```

```bash
python3 "$OKF_SKILL/scripts/okf_validate.py" .            # whole repo
python3 "$OKF_SKILL/scripts/okf_validate.py" docs/x.md    # single file, after an edit
python3 "$OKF_SKILL/scripts/okf_validate.py" . --strict   # warnings become errors
python3 "$OKF_SKILL/scripts/okf_validate.py" --in-scope docs/x.md   # is it in the bundle?
python3 "$OKF_SKILL/scripts/okf_validate.py" --report-out-of-scope .  # OKF leaked outside
```

Exit 0 = conformant. Exit 1 = errors printed as `path:line: ERROR: …`. The validator
skips out-of-scope files silently.

`--report-out-of-scope` lists files outside the bundle that already look like OKF
(`index.md`/`log.md`, `okf_version`, or `type` plus `title`/`description`), usually left by
an earlier conversion. It changes nothing; review each hit and revert the OKF parts by
hand, because only the file's owner knows whether a `type:` key is theirs. `WARN` lines are
house guidance (missing `title`/`description`, missing `index.md`, broken link, bad actor
or timestamp shape, past `stale_after`) — fix them unless there is a reason not to.

The validator is stdlib-only; it uses PyYAML when importable and falls back to a tolerant
line parser otherwise.

## 7. Hooks

[hooks/README.md](hooks/README.md) installs two hooks on `Write|Edit|MultiEdit`, per repo
(`.claude/settings.json`) or globally (`~/.claude/settings.json`):

- `hooks/okf_md_hook.py` (`PostToolUse`) validates any in-scope `.md` file just written
  and fails the tool call with the violations on stderr, which brings you back here.
- `hooks/okf_scope_guard.py` (`PreToolUse`) blocks an edit that would turn an
  out-of-scope file into an OKF document. If it fires, make the edit without the OKF
  parts — do not move the file into the bundle to get around it.

---

## 8. Definition of done

- [ ] Every touched non-reserved `.md` **in the bundle** has frontmatter with a non-empty
  `type`.
- [ ] No OKF frontmatter, `index.md` or `log.md` added outside the bundle (§5).
- [ ] `title` + `description` present; `description` matches its `index.md` entry.
- [ ] No frontmatter added to any `index.md` / `log.md` (bundle root: `okf_version` only).
- [ ] Repo root `index.md` exists and reaches `docs/` and `specs/`.
- [ ] Enclosing `index.md` regenerated; `log.md` appended for substantive changes.
- [ ] No `verified` entries invented on a human's behalf.
- [ ] `okf_validate.py .` exits 0.

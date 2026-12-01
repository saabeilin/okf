# Documentation format: OKF, not plain Markdown

All repositories document themselves in the **Open Knowledge Format (OKF v0.2)**, not
plain Markdown.

Before creating or editing a `.md` file **in the OKF bundle** — every `.md` file under the
repo root except the exclusions below, typically `docs/`, `specs/`, `adr/` and the root
`index.md` — invoke the `okf` skill and follow it. In short:

- Every non-reserved `.md` file in the bundle opens with a YAML frontmatter block containing a
  non-empty `type` (plus `title` and `description`).
- `index.md` and `log.md` are reserved and carry **no** frontmatter; the repo-root
  `index.md` carries only `okf_version: "0.2"`.
- Every repo has a bundle-root `index.md`; every directory of documents has its own.
- After adding, retitling, or removing a document, refresh the enclosing `index.md` and
  append an entry to the nearest `log.md`.
- Validate with the skill's `scripts/okf_validate.py` before calling docs work done.

The bundle excludes anything under a dot-directory (`.claude/`, `.codex/`, `.github/`, …),
skill directories (holding `SKILL.md`), plugin directories below the root (holding
`tile.json`, `agent-plugin.yaml` or `.claude-plugin/`), git-ignored files, and the
skill's ignore list. Those files keep their own format: edit them as they are, never add
OKF frontmatter to them, and never create `index.md` or `log.md` beside them. When
unsure, run the skill's `okf_validate.py --in-scope <path>`.

Never convert a repo's docs to OKF as a drive-by side effect of an unrelated task —
follow the skill's migration playbook as its own change.

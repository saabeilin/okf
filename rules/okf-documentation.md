# Documentation format: OKF, not plain Markdown

All repositories document themselves in the **Open Knowledge Format (OKF v0.2)**, not
plain Markdown.

Before creating or editing **any** `.md` file — under `docs/`, `specs/`, or anywhere else
in the tree — invoke the `okf` skill and follow it. In short:

- Every non-reserved `.md` file opens with a YAML frontmatter block containing a
  non-empty `type` (plus `title` and `description`).
- `index.md` and `log.md` are reserved and carry **no** frontmatter; the repo-root
  `index.md` carries only `okf_version: "0.2"`.
- Every repo has a bundle-root `index.md`; every directory of documents has its own.
- After adding, retitling, or removing a document, refresh the enclosing `index.md` and
  append an entry to the nearest `log.md`.
- Validate with the skill's `scripts/okf_validate.py` before calling docs work done.

Never convert a repo's docs to OKF as a drive-by side effect of an unrelated task —
follow the skill's migration playbook as its own change.

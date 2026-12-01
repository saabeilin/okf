# Converting an existing repo to OKF

One-time procedure. Run it once per repo, in one commit, then rely on the hook and the
`okf` skill to keep new docs conformant.

## 1. Survey

Let the scripts decide what is in the bundle — never start from `git ls-files '*.md'`,
which also lists skills, plugin trees and agent files that OKF must not touch (SKILL.md
§5):

```bash
python3 "$OKF_SKILL/scripts/okf_validate.py" . --no-links   # in-scope files only
python3 "$OKF_SKILL/scripts/okf_validate.py" --report-out-of-scope .   # earlier leaks
```

The validator lists only in-scope files; the ones it reports as lacking frontmatter are
your candidates. Classify each into: **concept document**, **reserved**
(`index.md`/`log.md`), or **not knowledge** (vendored docs, generated files). If a file
looks out of place, check it with `okf_validate.py --in-scope <path>`. Revert any hit
from the out-of-scope report by hand, in its own commit.

## 2. Park the non-knowledge files

Write a root `.okfignore` (gitignore-style globs) for the third bucket. The scope rules
in SKILL.md §5 already exclude dot-directories, skill and plugin trees, git-ignored files
and the usual READMEs; add repo-specific ones, e.g.:

```
docs/vendor/**
specs/_scratch/**
```

## 3. Add frontmatter to each concept document

Derive, don't invent:

- `title` — the existing H1, verbatim.
- `description` — one sentence from the opening paragraph. Write it if absent.
- `type` — from the house vocabulary (SKILL.md §2). Directory is the strongest signal:
  `specs/` → `Specification`, `docs/runbooks/` → `Runbook`, `docs/adr/` → `ADR`,
  `docs/architecture*` → `Architecture`, anything describing a deployed thing → `Service`.
- `tags` — existing keywords, lowercase.
- `resource` — only when the doc describes an asset that exists elsewhere and you have
  the real URI. Omit otherwise; never guess a URL.
- `generated: { by: "human:<author>", at: <first-commit ISO date> }` — optional; `git log
  --diff-filter=A --format='%aI %ae' -- <file> | tail -1` gives the real values. Skip the
  field rather than stamping a fake timestamp.
- **No `verified`.** Migration is not review.
- `status: deprecated` for docs the repo already describes as obsolete.

Keep the H1 in the body — removing it churns the diff for no gain.

## 4. Strip frontmatter from reserved files

Any existing `index.md` or `log.md` with frontmatter loses it, except the bundle root,
which keeps exactly `okf_version: "0.2"`.

## 5. Generate the index tree

```bash
python3 "$OKF_SKILL/scripts/okf_index.py" .
```

Then hand-check the root `index.md`: it should read as a table of contents for the repo,
with sections for `docs/` and `specs/` and one line per top-level area. Reword section
headings — the script preserves them on later refreshes.

## 6. Seed `log.md`

Root `log.md`, newest first:

```markdown
# Directory Update Log

## 2026-09-16
* **Initialization**: Converted repository documentation to OKF v0.2.
```

## 7. Convert links

Rewrite intra-bundle links to bundle-relative absolute form (`/specs/foo.md`). Leave
links into code, issues, or external sites alone. Check the diff — a blind
`sed` across a docs tree will mangle code fences and URLs.

## 8. Verify

```bash
python3 "$OKF_SKILL/scripts/okf_validate.py" . --strict
```

Resolve every `ERROR`. Each remaining `WARN` needs either a fix or a one-line reason in
the PR description.

## 9. Wire the hooks

Install both hooks from `hooks/README.md` into the repo's `.claude/settings.json`: the
`PostToolUse` validator catches the next non-conformant doc, and the `PreToolUse` guard
stops OKF leaking into skills, agent memory and dot-directories. Add the validator to CI if the repo has a lint job.

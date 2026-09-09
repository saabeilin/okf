# saabeilin/okf

Repository documentation in the **Open Knowledge Format (OKF v0.2)** instead of plain
Markdown — [spec](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/main/SPEC.md).

## Contents

| Path | What it is |
|---|---|
| `skills/okf/SKILL.md` | The skill: house rules, layout, frontmatter, done-checklist |
| `skills/okf/REFERENCE.md` | Condensed v0.2 field reference (types, actors, trust tiers, attested computation) |
| `skills/okf/MIGRATION.md` | One-time playbook for converting an existing repo |
| `skills/okf/scripts/okf_validate.py` | Conformance validator (stdlib-only; PyYAML if present) |
| `skills/okf/scripts/okf_index.py` | Generates/refreshes `index.md` files, preserving hand-written sections and descriptions |
| `skills/okf/hooks/okf_md_hook.py` | `PostToolUse` hook that blocks non-conformant `.md` writes |
| `rules/okf-documentation.md` | Always-on rule so the format is known before a doc is written |

## Install into a repo

Two distribution channels, one source of truth on disk:

```bash
tessl install saabeilin/okf      # after `tessl tile publish` from this directory
acr install saabeilin/okf         # after `acr publish` (needs a tagged GitHub Release)
```

The ACR manifest is `../agent-plugin.yaml` — ACR requires it at the **repository** root,
so its paths carry the `okf/` prefix and it declares the rule, the skill, the three
scripts, and the `post-tool-use` hook. Bump `version:` there in lockstep with
`tile.json`, and re-root the paths if this tile is ever split into its own repo.

Without tessl, copy `skills/okf/` to `~/.claude/skills/okf/` (global) or
`<repo>/.claude/skills/okf/` (per repo).

Then wire the hook into that repo's `.claude/settings.json` — see
`skills/okf/hooks/README.md`.

Note for skill/plugin-authoring repos such as this one: the Markdown *inside* a skill is
not repo knowledge — add `**/skills/**` and `rules/**` to that repo's `.okfignore`.

## Three layers of auto-activation

1. **Rule** (`rules/okf-documentation.md`) — always in context, states the format exists.
2. **Skill description** — names Markdown creation/editing, so the full rules load before
   a doc is written.
3. **Hook** — deterministic backstop: any `.md` written without conformant frontmatter
   fails the tool call with the violations fed back to the model.

## CI

```bash
python3 <skill>/scripts/okf_validate.py . --strict
```

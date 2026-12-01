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
| `skills/okf/hooks/okf_scope_guard.py` | `PreToolUse` hook that keeps OKF out of skills, agent memory and dot-directories |
| `rules/okf-documentation.md` | Always-on rule so the format is known before a doc is written |

## Install into a repo

Two distribution channels, one source of truth on disk:

```bash
tessl install saabeilin/okf      # after `tessl tile publish` from this directory
acr install github:saabeilin/okf  # after `acr publish` (needs a tagged GitHub Release)
```

The ACR manifest is `agent-plugin.yaml` at the repository root. It declares the rule, the
skill (the scripts ship inside its tree), and the `pre-tool-use` and `post-tool-use`
hooks, and ACR wires the hooks into each agent's settings. Keep `version:` in lockstep with `tile.json`, and check
it with `acr validate`.

Without tessl, copy `skills/okf/` to `~/.claude/skills/okf/` (global) or
`<repo>/.claude/skills/okf/` (per repo).

Then wire the hooks into that repo's `.claude/settings.json` — see
`skills/okf/hooks/README.md`.

Note for skill/plugin-authoring repos such as this one: skill directories (holding
`SKILL.md`) and nested plugin trees are excluded automatically, as is everything under a
dot-directory. Other non-knowledge Markdown, such as `rules/**`, still goes in that
repo's `.okfignore`. `okf_validate.py --in-scope <path>` shows which rule applies.

## Three layers of auto-activation

1. **Rule** (`rules/okf-documentation.md`) — always in context, states the format exists.
2. **Skill description** — names Markdown creation/editing, so the full rules load before
   a doc is written.
3. **Hooks** — deterministic backstops: any in-scope `.md` written without conformant
   frontmatter fails the tool call with the violations fed back to the model, and an edit
   that would make an out-of-scope file look like OKF is blocked before it happens.

## CI

```bash
python3 <skill>/scripts/okf_validate.py . --strict
```

## Tests

```bash
python3 -m pytest tests
```

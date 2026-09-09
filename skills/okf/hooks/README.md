# Auto-activation hook

Two layers make the `okf` skill fire without anyone asking for it:

1. **The skill description** — it names Markdown creation/editing explicitly, so the
   model loads the skill before writing docs.
2. **This hook** — a deterministic backstop. Claude Code runs it after every
   `Write`/`Edit`/`MultiEdit`; if the file was a non-conformant `.md`, the hook exits 2
   and the violations land back in the model's context as tool feedback.

## Install

Per repo, in `.claude/settings.json` (or globally in `~/.claude/settings.json`), with
`OKF_SKILL` pointing at the installed skill directory:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit|MultiEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/skills/okf/hooks/okf_md_hook.py\""
          }
        ]
      }
    ]
  }
}
```

Adjust the path to wherever the skill lives — e.g.
`~/.claude/skills/okf/hooks/okf_md_hook.py` for a global install, or
`~/.claude/plugins/saabeilin/okf/skills/okf/hooks/okf_md_hook.py` for a tessl install.
Ask Claude to "add the OKF hook to my settings" and the `update-config` skill will wire
it up.

## Behaviour

- Only `.md` files that exist on disk are checked; everything else is a no-op.
- Only `ERROR` lines block. `WARN` lines (missing `title`/`description`, broken links,
  missing `index.md`) are left to the skill's checklist so routine edits aren't halted.
- If the validator itself crashes, the hook exits 0 — a broken validator must never
  wedge a session.
- `.okfignore` applies, so READMEs and vendored docs never trip it.

## CI

The same check belongs in CI:

```bash
python3 .claude/skills/okf/scripts/okf_validate.py . --strict
```

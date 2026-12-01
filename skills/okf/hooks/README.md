# Hooks

Two hooks back up the `okf` skill:

1. **`okf_md_hook.py` (PostToolUse)** — a deterministic backstop. Claude Code runs it
   after every `Write`/`Edit`/`MultiEdit`; if the file was a non-conformant `.md` in the
   OKF bundle, the hook exits 2 and the violations land back in the model's context as
   tool feedback.
2. **`okf_scope_guard.py` (PreToolUse)** — keeps OKF out of files that are not part of
   the bundle (skills, plugin trees, agent memory, dot-directories, git-ignored files;
   see SKILL.md §5). It runs before `Write`/`Edit`/`MultiEdit` and blocks the call when
   the edit would turn an out-of-scope file into an OKF document.

## Install

Per repo, in `.claude/settings.json` (or globally in `~/.claude/settings.json`), with
`OKF_SKILL` pointing at the installed skill directory:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Write|Edit|MultiEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/skills/okf/hooks/okf_scope_guard.py\""
          }
        ]
      }
    ],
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

## Behaviour — PostToolUse validator

- Only `.md` files that exist on disk are checked; everything else is a no-op.
- Only `ERROR` lines block. `WARN` lines (missing `title`/`description`, broken links,
  missing `index.md`) are left to the skill's checklist so routine edits aren't halted.
- If the validator itself crashes, the hook exits 0 — a broken validator must never
  wedge a session.
- The scope rules (SKILL.md §5) apply, so READMEs, skills, agent files and vendored docs
  never trip it, even in a repo that has no root `index.md` yet.

## Behaviour — PreToolUse guard

The guard blocks (exit 2, reason on stderr) a `Write`/`Edit`/`MultiEdit` on an
out-of-scope `.md` file when the edit would:

- write or edit a file named `index.md` or `log.md`;
- add an `okf_version` key to the frontmatter; or
- add a top-level `type` key to a file that had none, together with a newly added
  `title` or `description` key.

Everything else passes: normal edits to `SKILL.md`, agent memory files (whose `type`
usually sits under `metadata:`), keys that were already in the file, and every in-scope
or non-`.md` file. If the payload is unreadable or the guard fails, it allows the call.
Check a path by hand with `okf_validate.py --in-scope <path>`.

## CI

The same check belongs in CI:

```bash
python3 .claude/skills/okf/scripts/okf_validate.py . --strict
```

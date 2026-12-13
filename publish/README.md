# publish/

`artifact.json` tracks the ONE Claude artifact that the built guide is published to: its slug, URL,
title, the `claude:search` description, which source paths count as content, a blocklist of terms
that must not be published, and what was last published (version, sha256, commit, time).

Commit this file after every publish so every machine and Claude session updates the same artifact.

How publishing works:

1. `npm run dist` builds `build/output/app-router-guide.html`.
2. `python3 scripts/artifact_sync.py prepare` stages it as `build/output/artifact/index.html` and
   refuses if a blocklisted term is present.
3. A Claude session with the Claude artifacts connector publishes the staged file (the
   `publish-artifact` skill in `.claude/skills/` walks through it) and runs
   `python3 scripts/artifact_sync.py record ...`.

Triggers (all opt-in or advisory; none publishes without a Claude session):

- After `npm run dist`: prints a reminder when the artifact is behind.
- Claude Code SessionStart hook (`.claude/settings.json`): prints the same reminder at session
  start.
- `npm run hooks:install` enables `scripts/git-hooks/post-commit`: on commits to `develop` that
  touch content it prints the reminder, or with `ARTIFACT_AUTOPUBLISH=1` starts a background
  headless `claude -p` run of the skill.

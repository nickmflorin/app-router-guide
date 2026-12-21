---
name: publish-artifact
description:
  Publish or update The App Router Guide as a Claude artifact on Nick's claude.ai account. Use when
  asked to publish, sync or update the guide artifact, after `npm run dist`, or when the
  SessionStart hook says the artifact is behind.
---

# Publish the guide as a Claude artifact

The built single-file guide (`build/output/app-router-guide.html`, from `npm run dist`) is published
to ONE Claude artifact that is updated in place. Its slug and the record of the last publish live in
`publish/artifact.json`, which is committed. Never create a second artifact when that file already
holds a slug.

A script cannot reach claude.ai, so the work is split: `scripts/artifact_sync.py` does the
deterministic parts and you call the `claude-artifacts` connector in between. If no
`mcp__claude-artifacts__*` tools are available in this session, stop and say so: the artifact can
only be published from a session that has the Claude artifacts connector.

## Steps

1. **Start from committed sources.** Publish from the latest `develop` with a clean tree for the
   content paths (`git status --short src public scripts`), so the recorded commit matches what was
   published. Pull first if other work may have landed.

2. **Build and stage.** Run:

   ```
   python3 scripts/artifact_sync.py prepare --build
   ```

   (drop `--build` if `npm run dist` was just run). It writes `build/output/artifact/index.html`
   (the title set and the `claude:search` meta added) and prints JSON with `action`:
   - `create`: no artifact yet. Go to step 3a.
   - `update`: the artifact exists and the staged file differs from the last publish. Go to 3b.
   - `none`: nothing changed since the last publish. Stop and say the artifact is already current.

   Exit code 3 means the content guard found blocklisted terms (names that must never be published;
   the list is the gitignored `publish/blocklist.local.json`). Do not pass `--allow-blocked` on your
   own: report the terms it found and stop. Only override if Nick asks in so many words.

3. **Publish with `mcp__claude-artifacts__publish_files`**, so the 1.5 MB file goes from disk and
   never through the conversation. Follow that tool's own rules, including the one about reviewing
   files Claude did not write before publishing them. Call the connector's `guide` (topic `pages`)
   first if this session has not read it.
   - **3a, create:** `files: [{as: "index.html", path: "<staged path>"}]`, `title` and `icon` from
     the prepare output, no `slug`.
   - **3b, update:** first `mcp__claude-artifacts__get_artifact` with the slug to get the live
     `version` and the `read` mode. Then `publish_files` with `slug`, `base_version` set to that
     version, the same `files`, no title or icon, and `shared_live` set to the read mode when it is
     `users`, `org` or `public`. On a version conflict, get the artifact again and retry once.

4. **Record it.** With the slug, version and URL from the publish result:

   ```
   python3 scripts/artifact_sync.py record --slug <slug> --version <version> --url <url>
   ```

   Then commit `publish/artifact.json` alone, as Nick (see CLAUDE.md), with a message like
   `chore(artifact): publish guide <short sha>`. This commit only touches `publish/`, so it does not
   make the artifact look stale again. Push it to the branch the work is on.

5. **Report** one line: what changed (created or updated, from which commit) and the artifact URL.
   Sharing is done by Nick from the artifact page on claude.ai; this connector cannot change who can
   see it.

## Checking whether a publish is due

`python3 scripts/artifact_sync.py status` reports whether any of `contentPaths` changed between the
last published commit and `HEAD`. The repo's SessionStart hook runs it with `--hook` and prints one
line only when the artifact is behind.

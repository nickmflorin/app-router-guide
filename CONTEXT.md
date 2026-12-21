# CONTEXT — read this first

Orientation + coordination for anyone (human or a Claude thread) working in this repo. This is the
current "state of play" and the rules for working here. `PROJECT.md` is the long history / decisions
log; this file is the map.

---

## What this repo is

**The App Router Guide** — a guide teaching server-first Next.js 16 / React 19 patterns for a
general engineering audience. Built with **Astro 6** (static output) + **Tailwind 4** (via
`@tailwindcss/vite`) + SCSS.

It ships as several **distributables** under `build/output/` (gitignored):

- `app-router-guide_html/` — the browsable multi-page site (Astro's `outDir`).
- `app-router-guide.html` — one self-contained HTML file.
- `app-router-guide_md/` + `app-router-guide.md` — markdown forms.
- ~~`app-router-guide-deck.html`~~ — the DB-driven deck distributable is **temporarily disabled**
  (removed from build_dist FORMATS); the deck being iterated on is the standalone `slide-deck/`
  folder at the repo root.

There are also two **dev-only tooling layers** that never ship: a page-notes annotation system and a
slide-deck authoring system (see below).

---

## Repo map

- `src/pages/sections/NN-slug.astro` — the 24 chapters (the content). §22 is a generic client-first
  anti-pattern case study; keep the guide free of employer/codebase-specific content.
- `src/pages/index.astro` — the cover / TOC. `src/dev/deck.astro` — the deck view (dev-only route,
  injected by astro.config.mjs under `astro dev` only).
- `src/components/` — `Diagram.astro`, `Snippet.astro`, `Compare*.astro`, `Chip`, `Callout`,
  `GoDeeper`, `CodeCaption`, etc.
- `src/layouts/GuidePage.astro` — the guide page shell (imports styles; dev-gates the annotation
  layer).
- `src/styles/style.scss` + `src/styles/partials/*` — the design system.
  `partials/_draft-tools.scss` and `partials/_deck-view.scss` are the tooling styles.
- `src/data/toc.js` — THE single TOC source: sidebar, pager, cover grid, and the build scripts all
  derive from it. `src/components/Sidebar.astro` server-renders the sidebar (deck link only in dev).
- `public/assets/nav.js` — runtime behavior only (code-wrap, search, scroll persistence, pager fill
  from data attributes); a classic script because the shipped guide must work over `file://`.
- `src/dev/draft-tools.js` — the dev-only notes + deck-designation tooling, loaded by GuidePage
  behind `import.meta.env.DEV`; never part of `astro build` output.
- `public/assets/deck-view.js` — the presentation renderer (dev `/deck` + the distributable).
- `server/` — dev-only API code: `db.mjs` (Prisma singleton + notes), `note-enums.mjs`,
  `notes-middleware.mjs`, `deck-db.mjs`, `deck-enums.mjs`, `deck-middleware.mjs`.
- `prisma/schema.prisma` + `prisma/notes.db` (committed SQLite) + `prisma/seed.mjs`.
- `scripts/` — `build_dist.py` (orchestrator), `build_artifact.py`, `build_md.py`, `build_deck.py`,
  `deck_titles.py`, `build_search_index.py`, `postbuild_relativize.py`, `svg_lint.py`.
- `astro.config.mjs` — Astro config + the dev-only `/api/notes` and `/api/deck` Vite middleware.

---

## Dev vs. build (the core invariant)

- **Dev** (`npm run dev`): the annotation + deck-authoring UI is live, and two dev-only endpoints
  exist — `/api/notes` and `/api/deck` — served by a Vite plugin in `astro.config.mjs`
  (`apply: 'serve'`, lazy-imported). They read/write the committed SQLite DB via Prisma.
- **Build** (`astro build`): 100% static HTML. Dev tooling never ships by construction: the JS
  (`src/dev/draft-tools.js`) loads behind `import.meta.env.DEV` in GuidePage, the SCSS
  (`_draft-tools.scss`) is a DEV-gated import, and the sidebar deck link is rendered only in dev.
  `postbuild_relativize.py` VERIFIES this (fails the build if any dev fingerprint reaches the
  output) instead of stripping. If you add dev tooling, put it in `src/dev/` and, if it introduces
  new user-visible class names/endpoints, add them to the postbuild fingerprint check.
- Sanity checks after any nav/dev-tooling change: `npm run build` must exit 0 and print "dev-tooling
  gate: clean".

---

## The two tooling systems (both dev-only, DB-backed)

**Page notes** — annotate any block in the guide; notes persist to the DB immediately
(`/api/notes`). `Note` model; `surface` = `doc`. Claude resolves a note by setting
`status='resolved'` + a `resolution` string in the DB.

**Slide deck** — designate doc blocks into `Slide`s (which hold ordered `SlideItem`s). Any block
region is designatable via its stable `data-content-id` = `"<page>::<type>::<n>"`: paragraphs,
headings, lists, tables, callouts, compares, goal cards (stamped by `src/lib/content-ids.mjs` from
`GuidePage.astro`) plus diagrams/snippets (stamped by their components). Stamped regions are atomic
(no ids nested inside a stamped block) and ids are positional per type per page. The DB stores only
references + arrangement + notes; **content is always pulled live from the document** at view/build
time (never copied into the DB). Slide titles are **stored** in `Slide.title` (never derived at
render); `autoTitle` marks a title as Claude-managed. Deck notes use `Note.surface='deck'`;
inclusion notes are `Note`s linked via `slideId`/`slideItemId`.

Enums (`status`, `kind`, `surface`, `layout`) are **not** Prisma enums (SQLite can't) — they're
plain string columns whose allowed values live in `server/note-enums.mjs` / `server/deck-enums.mjs`
and are validated on every write.

---

## Database

- Committed SQLite at `prisma/notes.db`. Schema in `prisma/schema.prisma`.
- First-time / after schema changes: `npm run db:push` (adds tables/columns, preserves data).
  `npm run db:seed` imports `public/page-notes.json`.
- **Claude edits the DB with Python's stdlib `sqlite3`** (no Prisma needed in the sandbox) — e.g.
  resolve notes, set deck titles. The app uses Prisma at runtime.
- `npm run deck:titles [-- --apply]` fills empty auto-title slides from the first block's nearest
  heading; Claude refines titles by writing to the DB.

---

## Build / verify gate (run before every commit)

1. `npm run build` → exit 0, dev layer stripped.
2. `python3 scripts/svg_lint.py` → `CLEAN.` (diagram geometry rules; see PROJECT.md).
3. A `<Diagram>` has one form, its SVG: the Markdown build exports each one to
   `app-router-guide_md/diagrams/` (`scripts/build_diagram_svgs.py`) and links it as an image.
4. Broken-link / compare-budget / em-dash checks as applicable.
5. `npm run dist` regenerates all distributables (incl. the deck).

Commits are authored **as Nick**:
`git -c user.name="Nick Florin" -c user.email="nickmflorin@gmail.com" commit`.

---

## Conventions (quick reference)

- Diagram colors: `fill-dg-*` / `stroke-dg-*` Tailwind utilities backed by `@theme` tokens in
  `src/styles/tailwind.css`; `svg_lint` resolves them to hex.
- Scaled icons in SVG use `<g transform=...>`, never a nested `<svg>` (breaks lint).
- Snippet encoding: `tok-*` spans, `&lt;`/`&gt;`/`&amp;`, filenames in `<span class="filename">`.
- `page-notes.json` is gitignored (the DB is the source of truth now); don't delete it until every
  resolved note it holds is confirmed in the DB.
- Prefer prose over bullet-heavy formatting in the guide's own content.

---

## Parallel work: prefer worktrees, and always ask first

Every Cowork thread edits the **same working folder on disk**, so two threads changing files at once
in that one folder corrupt each other. To run work in parallel without blocking, the default is an
**isolated git worktree** — a separate branch checked out in its own directory — so each thread has
its own copy and they merge back cleanly.

**The rule: never spin up a worktree (or branch) on your own — always ask the user first.** Confirm
the branch name and the scope before creating one. Do not assume parallelism.

- **Nontrivial / parallel / long-running work → propose a worktree** (e.g. "the deck work and a
  content pass at the same time"): ask, then create a branch + `git worktree` for it, work there,
  and merge back (fast-forward or PR) when done, cleaning up the worktree.
- **Lightweight cases may skip the worktree** — a quick single-file edit, a read-only task,
  resolving a note, or a DB-only change can just happen in the main tree. Still avoid editing a file
  another active thread is in.
- Either way: commit small and often (each commit passes the build gate) so branches/worktrees stay
  easy to merge.

When in doubt about whether a task needs its own worktree, ask.

---

## Publishing to a Claude artifact

The single-file build is published to ONE Claude artifact that is updated in place; its slug and
last-publish record live in `publish/artifact.json` (committed). `scripts/artifact_sync.py` stages,
guards (blocklist) and records; the `publish-artifact` skill (`.claude/skills/`) has a Claude
session with the artifacts connector do the publish. `npm run dist`, the SessionStart hook and the
opt-in `post-commit` hook (`npm run hooks:install`) only remind, or with `ARTIFACT_AUTOPUBLISH=1`
start a headless `claude -p` run. See `publish/README.md`.

---

## Status (update as things change)

- Guide: 24 chapters, complete and building clean. Part D "Own the Data" (§18 State Management, §19
  The Network Boundary, §20 Component Library Design) was added 2026-12-14; the old §18-21 became
  §21-24 (Part E: Applied, then the Appendix).
- Notes system: done (create-on-type → DB, doc-wide panel, cross-page jump, cancel/click-out).
- Deck system: Phase 1–3 built (models, `/api/deck`, deck mode + panel, `/deck` presentation,
  distributable, deck-surface + inclusion notes, stored/auto titles). The schema is in sync: the
  `Slide.autoTitle` column was added directly in the committed DB (2026-07-22), so no `db:push` is
  pending. Designation covers every block region, not just diagrams/snippets (2026-07-22).

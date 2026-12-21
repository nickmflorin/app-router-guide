# The App Router Guide

A guide to building with the **Next.js 16 App Router and React 19**, written for the things the
official documentation does not always explain well: why the server-first model works the way it
does, where the client/server boundary should sit, how Suspense and streaming actually behave, and
how to design data fetching, caching, state and components so a codebase stays fast and easy to
change.

The docs say what each API does. This guide is about how the APIs fit together, which patterns to
use, and how to tell when a codebase has drifted from them. It is 24 chapters, with hand-drawn
diagrams, side-by-side code comparisons and every practice tagged by scope (React, Next.js or UI/UX)
and importance.

> This repository is also the small app that produces the guide: an Astro site that builds the HTML
> and Markdown forms, with in-document note taking and prompts for agents to support writing it. If
> you only want to read the guide, you can ignore all of that; see
> [Working on the Guide](#working-on-the-guide) at the bottom if you do want it.

![The guide's cover page, with the chapter sidebar and search](docs/images/cover.png)

## Reading the Guide

The built guide is committed to this repository in two forms:

- **Markdown, readable right here on GitHub**:
  [`build/output/app-router-guide_md/index.md`](build/output/app-router-guide_md/index.md). One file
  per chapter, linked from the index, with the diagrams rendered as Mermaid charts.
- **HTML, the best way to read it**:
  [`build/output/app-router-guide_html/`](build/output/app-router-guide_html/). Styled, searchable,
  with a sidebar and the diagrams exactly as drawn. GitHub shows HTML as source code, so clone or
  download the repository and open `build/output/app-router-guide_html/index.html` in a browser. It
  needs no server.

The two forms hold the same content. The HTML is meant for people; the Markdown is easier to hand to
an agent or index, and its diagrams are functional conversions rather than faithful copies.
[`build/README.md`](build/README.md) describes every form in more detail.

## What It Covers

| Part                        | Chapters                                                                                                                                                                        |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Foundation                  | 1 Introduction · 2 The Goals · 3 The Mental Model                                                                                                                               |
| Part A: Maximize the Known  | 4 Server-Side Rendering · 5 Client/Server Boundaries · 6 Bootstrapping the First Paint · 7 First-Render JavaScript · 8 Bundle Size & Code Splitting · 9 Server-Resolvable State |
| Part B: Contain the Unknown | 10 Containers & Content Shifting · 11 Suspense & Streaming · 12 Error Boundaries · 13 Designing for the Unknown · 14 Blocking Requests                                          |
| Part C: Decouple the Parts  | 15 Minimize the Wires · 16 Dedupe & Caching · 17 Component Breakdown                                                                                                            |
| Part D: Own the Data        | 18 State Management · 19 The Network Boundary · 20 Component Library Design                                                                                                     |
| Part E: Applied             | 21 Signs You're Doing It Wrong · 22 Anatomy of a Client-First App · 23 New Primitives                                                                                           |
| Appendix                    | 24 References                                                                                                                                                                   |

The thesis, from the introduction: on every page, separate what can be known at first render from
what cannot; then maximize the known, contain the unknown, and decouple the parts.

## A Look Inside

Each chapter pairs the explanation with diagrams. Here, the lifecycle of one Suspense boundary in
Suspense & Streaming:

![A chapter page: the lifecycle of a suspended region, from fallback to real content](docs/images/chapter.png)

Suspense explained as version control, after the React team's own analogy:

![Diagram: Suspense as version control, in five frames](docs/images/diagram-suspense-version-control.png)

The same three reads in four shapes, from Blocking Requests:

![Diagram: a client waterfall, one server round trip, parallel server and parallel client reads on a timeline](docs/images/diagram-three-reads-four-shapes.png)

How every layer between a component and its data widens the error surface, from Client/Server
Boundaries:

![Diagram: the error surface of the data layer, an HTTP API, and a proxy](docs/images/diagram-error-surface.png)

Patterns are shown as side-by-side code, the pattern to avoid beside the one to use:

![Code comparison: a parent page fetching for its children, beside independent children reading a deduplicated data layer](docs/images/code-comparison.png)

## Working on the Guide

Everything below is for maintaining the repository and producing the distributables. After a content
change, rebuild both committed forms with `npm run dist -- --output=html,md --packaging=folder` and
commit `build/output/` with the change, so the committed guide stays current.

### Layout

- `src/` is the source of truth: Astro pages (`src/pages/sections/NN-slug.astro`), components,
  layouts, `src/data/toc.js`, and styles. All authoring happens here. Never hand-edit anything under
  `build/output/`; the build clears and regenerates it.
- `public/assets/` holds runtime assets copied into the build: `nav.js` (runtime behavior only:
  search, sidebar scroll persistence, pager fill, code-wrap; the sidebar itself is server-rendered
  by `src/components/Sidebar.astro` from `src/data/toc.js`, the single TOC source), plus the
  **generated** `search-index.js` (gitignored, rebuilt by the scripts below). The dev-only
  annotation + deck tooling lives in `src/dev/draft-tools.js` and never ships. Styles are no longer
  a static asset here: Vite compiles the SCSS and emits it into `_astro/` (see below).
- `build/` contains a committed `README.md` for recipients and an `output/` folder with every
  distributable. Only the multi-page HTML (`app-router-guide_html/`) and the multi-page Markdown
  (`app-router-guide_md/`) are committed; the single-file forms stay ignored. `docs/images/` holds
  the README's screenshots of the built guide. Zipping `build/` is the intended way to send the
  guide out.
- `supplementary/` holds the working documents: `working-notes.md` (the running content queue; note
  its DO NOT AUTOMATICALLY ADDRESS sections), and `references.md` (the external-sources ledger that
  §21 renders).
- `PROJECT.md` is the project log and the canonical list of authoring conventions (naming,
  formatting rules, diagram style, snippet rules). Read it before writing content.

### Setup and daily workflow

```
npm install        # once; brings in astro, prettier, and dart-sass
npm run dev        # starts the Astro dev server
```

Edit under `src/`, view on the dev server. Styles are SCSS: `src/styles/style.scss` plus
`src/styles/partials/_*.scss`, imported from `src/layouts/GuidePage.astro`. Vite (dart-sass)
compiles them, so editing any partial hot-reloads in the browser with no server restart.
`astro build` emits the compiled CSS into `_astro/`; there is no separate CSS build step to run.

### Building the outputs

```
npm run build      # the multi-page HTML site -> build/output/app-router-guide_html/
npm run dist       # everything: html + markdown, folder + single-file forms
npm run dist -- --output=md --packaging=file    # or any subset
```

`npm run build` chains: `astro build` (compiles the SCSS into `_astro/`),
`scripts/postbuild_relativize.py` (relativizes asset URLs so `file://` works, deletes the notes
ledger from the output, and strips the dev-only block from `nav.js`; it fails the build if the strip
markers are missing), prettier over the output, and `scripts/build_search_index.py` (writes
`search-index.js` into both the build and `public/assets/` so dev-server search works).

`npm run dist` (`scripts/build_dist.py`) additionally produces the single-file HTML
(`scripts/build_artifact.py --final`) and both markdown forms (`scripts/build_md.py`, a
deterministic HTML-to-markdown converter). All dist outputs are final: no draft tooling, prettier
formatted.

### The annotation / draft layer (dev only)

`nav.js` contains an annotation module: a DRAFT badge and a note mode for pinning review comments to
blocks on the page (including TOC rows and sidebar links, which are selectable without navigating).
Notes append to `public/page-notes.json`, the ledger that drives review rounds: open notes get
addressed, then marked `resolved` with a `resolution` explaining what changed.

This whole layer is development-only and never ships by construction: the JS lives in
`src/dev/draft-tools.js`, loaded by `GuidePage.astro` only under `import.meta.env.DEV`; its styles
live in `_draft-tools.scss`, imported the same DEV-gated way, so `astro build` dead-code-eliminates
both. The postbuild step verifies it (the "dev-tooling gate"), deletes `page-notes.json` from the
output, and fails the build if any dev fingerprint leaks. Built output must never show a DRAFT badge
or any annotation UI.

### Diagrams

Diagrams are hand-authored SVG inside `<Diagram>` components; the SVG is the source of truth. Every
diagram also carries a Mermaid twin in a `<pre slot='mermaid'>` (invisible in HTML; extracted into
`mermaid` code fences by the markdown build). The sync rule is strict: whenever a diagram's SVG
changes, update its Mermaid twin in the same edit, and never edit a twin independently. Mermaid
twins follow portability conventions (no init directives, in-diagram classDefs only, short one-line
cluster titles, `%%split%%` instead of invisible edges); the full ruleset is in `PROJECT.md`.

### Verification

After any content change: `npm run build`, then `python3 scripts/svg_lint.py` (diagram geometry) and
the ad-hoc gate we run before committing: link/anchor resolution across pages, HTML tag balance,
zero em dashes (U+2014), code-line width budgets (54/62 columns in compare columns, 110/118
full-width), and markdown output checks (balanced fences, resolvable links, no missing Mermaid
twins, which `build_md.py` warns about on stderr).

### Conventions worth knowing before editing

The complete list is in `PROJECT.md`; the ones that bite fastest:

- Every code snippet lives in a `<Snippet>`; whole-snippet commentary goes in `<CodeCaption>`, not
  code comments. Verdict-bearing snippets carry `v-good`, `v-bad`, or `v-warn` on the `pre`.
- One exported component per example file; no blank line after `"use client"` / `"use server"`.
- Inserting or removing a chapter means renumbering everything: files, kickers, heading numbers,
  both TOCs (`src/data/toc.js`, `public/assets/nav.js`, `src/pages/index.astro`), and every `§`
  reference and href guide-wide, then running the full gate.
- Astro text treats braces as expressions: literal `{` `}` in prose must be `&#123;` / `&#125;`, and
  code blocks keep the `is:raw` attribute.

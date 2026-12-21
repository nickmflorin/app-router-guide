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
> you only want to read the guide, you can ignore all of that.

![The guide's cover page, with the chapter sidebar and search](docs/images/cover.png)

## Reading the Guide

The built guide is committed to this repository in two forms:

- **Markdown, readable right here on GitHub**:
  [`build/output/app-router-guide_md/index.md`](build/output/app-router-guide_md/index.md). One file
  per chapter, linked from the index, with every diagram as the same SVG the HTML shows.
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

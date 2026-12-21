_Next.js 16 · React 19_

# The App Router Guide

_How to build with Next.js and React the way they are designed to be used: server-first. Patterns
for composition, data fetching, streaming, and the client/server boundary, and the goals behind
them._

## Contents

**Foundation**

1. [Introduction](01-introduction.md)
2. [The Goals](02-goals.md)
3. [The Mental Model](03-mental-model.md)

**Part A: Maximize the Known**

4. [Server-Side Rendering](04-ssr.md)
5. [Client/Server Boundaries](05-client-server-boundaries.md)
6. [Bootstrapping the First Paint](06-bootstrapping-first-paint.md)
7. [First-Render JavaScript](07-first-render-js.md)
8. [Bundle Size & Code Splitting](08-bundle-size-code-splitting.md)
9. [Server-Resolvable State](09-server-resolvable-state.md)

**Part B: Contain the Unknown**

10. [Containers & Content Shifting](10-containers-content-shifting.md)
11. [Suspense & Streaming](11-suspense-streaming.md)
12. [Error Boundaries](12-error-boundaries.md)
13. [Designing for the Unknown](13-designing-for-the-unknown.md)
14. [Blocking Requests](14-blocking-requests.md)

**Part C: Decouple the Parts**

15. [Minimize the Wires](15-minimize-the-wires.md)
16. [Dedupe & Caching](16-dedupe-caching.md)
17. [Component Breakdown](17-component-breakdown.md)

**Part D: Own the Data**

18. [State Management](18-state-management.md)
19. [The Network Boundary](19-network-boundary.md)
20. [Component Library Design](20-component-library-design.md)

**Part E: Applied**

21. [Signs You're Doing It Wrong](21-signs-doing-it-wrong.md)
22. [Anatomy of a Client-First App](22-anatomy-client-first-app.md)

**Appendix**

23. [New Primitives](23-new-primitives.md)
24. [References](24-references.md)

> **Why this document exists**
>
> The architecture and approach a team picks early sets the stage for the rest of the product's
> life. This guide is the shared mental model: what we optimize for on every page, the patterns that
> get a codebase there, and the signs it has drifted. Read the docs it links to; this is the map,
> they are the territory.

## The thesis

On every page, your job is to **separate what can be known at first render from what cannot**; then
**maximize the known**, **contain the unknown**, and **decouple the parts**. Everything in this
guide is in service of one of those three goals. Server-side rendering matters because it makes the
"known" surface dramatically larger than a browser-only app can ever make it.

## How to read this document

Every practice in this guide is tagged twice: by **scope** (does it apply to all React, or
specifically to Next.js?) and by **importance** (how much it matters that we follow it).

**Scope**

- **`React`** — Applies to any React application, with or without Next.js.
- **`Next.js`** — Specific to, or dramatically amplified by, the App Router.
- **`UI/UX`** — A general UI/UX practice, independent of the framework; usually a cross-team
  concern.

**Importance**

- **`Critical`** — Foundational. Getting this wrong undermines the architecture itself; deviate only
  with a specific, articulable reason; legitimate exceptions are named where they exist.
- **`Very important`** — The default on every page. Occasional exceptions expected; use judgment and
  be ready to explain the deviation.
- **`Important`** — A meaningful improvement worth adopting as habit; lowest ceremony to deviate
  from.

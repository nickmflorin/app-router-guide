[← Contents](index.md)

_Chapter 2_

# The Goals

_What you are optimizing, on every page, every time. Patterns come later; this chapter is only about
ends, so that when techniques conflict you know which one wins._

## <a id="thesis"></a>The thesis

Every page you build divides into two kinds of content: what can be **known** the moment the first
render happens, and what cannot. Your job (the actual job, underneath every framework feature and
pattern in this guide) is to:

1. **Separate** the known from the unknown, deliberately, on every page.
2. **Maximize the known**: make the first render carry as much finished content as possible.
3. **Contain the unknown**: the parts you must wait for may not disturb anything around them.
4. **Decouple the parts**, so each region's requirements can change without rewiring its neighbors.
   Decoupling buys more than safe change: a component that asks for its own data instead of
   receiving it through props is _portable_, so it can be dropped onto any page without a chain of
   wiring following it ([§15](15-minimize-the-wires.md)), and it lets the interactive parts that
   need hydration be pushed down into small leaves instead of dragging whole regions across the
   client boundary ([§5](05-client-server-boundaries.md)).

Server-side rendering is what makes this framing powerful: in a browser-only app, almost **nothing
is knowable at first render**: the client starts blank and earns every pixel through requests. On
the server, the page's structure, its static content, and any data the server can fetch are all
knowable _before the first byte reaches the browser_. The App Router **exists to make that surface
as large as possible**. Treat it like an SPA and you shrink the known back down to a spinner.

```mermaid
flowchart LR
  NAV("Top navigation: layout.tsx"):::blue
  SB("Sidebar: layout.tsx"):::blue
  subgraph HDR["Header container (known)"]
    direction TB
    H1("await program → title, status"):::amberdash
    H2("actions ✦ interactive leaf"):::cyan
  end
  subgraph TBL["Table container (known)"]
    direction TB
    T1("search ✦ interactive leaf"):::cyan
    T2("await rows → TableBody"):::amberdash
  end
  style HDR fill:#eaf3fe,stroke:#0070f3,color:#0757ba,rx:8px,ry:8px
  style TBL fill:#eaf3fe,stroke:#0070f3,color:#0757ba,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> The anatomy of a page under this model: the structure and containers are known and render
> immediately; data-dependent regions are unknown and stream into space reserved for them;
> interactivity is confined to small leaves.

The three meta-goals below organize the rest of this document. Each sub-goal is an _end_, tagged by
scope; the chapters of Parts A–C cover the techniques (the means) for achieving them.

### <a id="goal-a"></a>A — Maximize the Known

_Make the first render carry as much finished content as possible. Elaborated in
[§4](04-ssr.md)–[§9](09-server-resolvable-state.md)._

- Maximize above-the-fold content delivered as real HTML on the first response, not shells that earn
  their content later. **`Next.js`** — [§4](04-ssr.md)
- Push interactivity down as far as humanly possible: client boundaries at the leaves (a button, a
  filter, an input), never at pages or layouts. **`Next.js`** — [§5](05-client-server-boundaries.md)
- Minimize the JavaScript required for first render: anything not needed at first paint loads behind
  a dynamic boundary. **`React`** — [§7](07-first-render-js.md)
- Prefer state the server can resolve (the URL, route params, search params,
  [cookies](https://nextjs.org/docs/app/api-reference/functions/cookies)) over client state the
  server can't see. **`Next.js`** — [§9](09-server-resolvable-state.md)

### <a id="goal-b"></a>B — Contain the Unknown

_The parts you must wait for may not disturb anything around them. Elaborated in
[§10](10-containers-content-shifting.md)–[§14](14-blocking-requests.md)._

- Minimize content shifting. Containers are known: they render immediately and reserve accurate
  space for both the fallback and the real content. **`React`** —
  [§10](10-containers-content-shifting.md)
- Loading and error states belong to boundaries, not components: a component never shows its own
  spinner. **`React`** — [§11](11-suspense-streaming.md)
- Minimize what sits behind any single blocking request, on the server and the client alike.
  **`React`** — [§14](14-blocking-requests.md)
- Isolate data dependencies, so a change in what a region needs affects only the region it
  determines, never the surrounding content. **`React`** —
  [§11](11-suspense-streaming.md)–[§14](14-blocking-requests.md)

### <a id="goal-c"></a>C — Decouple the Parts

_Minimize the wires that connect parts of the UI together. Elaborated in
[§15](15-minimize-the-wires.md)–[§17](17-component-breakdown.md)._

- Minimize data exchange between components and modules: never pass a child anything the parent
  doesn't itself need. **`React`** — [§15](15-minimize-the-wires.md)
- Prefer repetition backed by dedupe over shared plumbing: it is better for two components to ask
  the same question than to be wired together; deduped fetches and cached functions make the
  repetition free. **`Next.js`** — [§16](16-dedupe-caching.md)
- Communicate through the URL and the cache, not through callbacks up to parents. **`React`** —
  [§15](15-minimize-the-wires.md), [§9](09-server-resolvable-state.md)
- Break components down by UI _and_ responsibility - small, portable, one component per file.
  **`React`** — [§17](17-component-breakdown.md)

## <a id="tension"></a>When goals collide

These goals occasionally pull against each other, and it's worth knowing the tiebreakers in advance.
Containing the unknown (B) can tempt you to over-fragment a page into a dozen
[suspense boundaries](https://react.dev/reference/react/Suspense), but decoupling (C) is about real
_dependencies_; a boundary should trace a real data dependency, not a visual whim. Maximizing the
known (A) can tempt you to block the whole page on a fetch so everything arrives "known", but that
violates B: knowledge that arrives late and all-at-once is worse than structure that arrives
instantly with the slow parts contained. When in doubt: **structure first, then contain, then
optimize what's inside**.

> **Why no importance chips in this chapter**
>
> Goals are ends, not rules: there's nothing here to have an exception to. The importance chips
> (**`Critical`** **`Very important`** **`Important`**) appear from
> [§5](05-client-server-boundaries.md) onward, where concrete practices start.

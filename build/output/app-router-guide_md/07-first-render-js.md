[← Contents](index.md)

_Chapter 7 · Part A: Maximize the Known_

# First-Render JavaScript

_The known isn't only content; it's also the code required to show it. Every kilobyte of JavaScript
the first render demands is a toll paid before the page becomes interactive. This chapter is about
keeping that toll to what the first paint actually uses: boundaries first, `dynamic()` second._

## <a id="tax"></a>7.1 What first-render JavaScript costs

Server rendering gets content on screen before any JavaScript runs ([§4](04-ssr.md)), but the page
isn't _done_ at first paint. The client bundle still has to download, parse, and execute before
hydration attaches your event handlers, and until then the page is a still image: visible and
correct, but unable to respond. Everything in the bundle gates that moment, whether or not it
participates in it. The dialog no one has opened, the chart on a collapsed tab, the editor behind an
"Edit" button: if they're in the main bundle, the user pays for them before the first button click
works.

And the cost isn't limited to interactivity. `<Link>` can't start
[prefetching](https://nextjs.org/docs/app/getting-started/linking-and-navigating) until it hydrates
([§4.5](04-ssr.md#dynamic-loading)), so a heavy bundle doesn't just delay this page, it delays the
head start on the _next_ one. Note what doesn't help here: the
[React Compiler](https://react.dev/learn/react-compiler) removes re-render busywork, not bytes. The
only cure for shipping too much code is shipping less of it.

What determines the bundle's size is exactly one thing: **the module graphs of your client
components** ([§5.1](05-client-server-boundaries.md#what-it-means)). Every
[`"use client"`](https://react.dev/reference/rsc/use-client) file, everything it imports, and
everything _those_ import: that is the bundle. Server components contribute zero bytes, no matter
how heavy their dependencies are; their markdown parsers and date libraries run on the server and
stay there ([§4.2](04-ssr.md#benefits)).

## <a id="boundary-first"></a>7.2 The first lever is the boundary, not the loader

Because the bundle is the sum of client module graphs, the biggest reductions come from
[§5](05-client-server-boundaries.md), not from this chapter. A page that moves its boundary from the
layout to three leaf buttons hasn't "optimized its bundle"; it has deleted most of it. **`Next.js`**
**`Critical`**

Get the order of operations right: **first ask "why is this client at all?", and only then ask
"should this client code load later?"** Lazy-loading a God component
([§5.9](05-client-server-boundaries.md#god-components)) is treating a symptom: the page now
downloads its architectural mistake slightly later. This chapter's tool, `dynamic()`, is for the
code that has legitimately earned its place on the client but hasn't earned a seat in the
_first-render_ bundle.

```mermaid
flowchart LR
  subgraph EG["Everything imported eagerly"]
    direction LR
    Z1("one bundle: React + framework · your leaves<br/>+ charting library · rich-text editor · dialogs"):::amber
    Z1 --> Z2("hydration (and Link prefetching, §4.5)<br/>waits for all of it"):::red
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style EG fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart LR
  subgraph SP["Leaves + dynamic(): the page ships only itself"]
    direction LR
    N1("page bundle:<br/>React + framework + your leaves"):::blue
    N2("charts chunk:<br/>when the tab opens"):::amberdash
    N3("editor chunk:<br/>on first edit"):::amberdash
    N4("dialog chunk:<br/>on first open"):::amberdash
  end
  style SP fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

> The same page, two bundles. Amber code is invisible at first paint by definition (a closed dialog,
> an unopened tab), yet in the top bundle every user downloads, parses, and executes it before any
> button works. Below, the first-render bundle carries only what the first render uses; the rest
> arrives as separate chunks, triggered by the interactions that reveal them.

## <a id="dynamic"></a>7.3 `dynamic()`: loading client code on demand

[`next/dynamic`](https://nextjs.org/docs/app/guides/lazy-loading) is
[`React.lazy()`](https://react.dev/reference/react/lazy) plus Suspense in one call: it turns an
import into a separate chunk, gives you a `loading` fallback for the gap, and, critically, **moves
the download to the moment the component first renders**. Combined with conditional rendering,
"first renders" becomes "the user actually asked for it":

**`components/program/AnalyticsSection.tsx`** ✓

```tsx
'use client';
import dynamic from 'next/dynamic';

/* A charting library is parsing and drawing machinery the first paint never
   uses; the section starts collapsed. The named export comes back from the
   import() promise; the loading fallback mirrors the chart's geometry so
   nothing shifts when it lands (§10). */
const EnrollmentChart = dynamic(() => import('./EnrollmentChart').then(m => m.EnrollmentChart), {
  loading: () => <ChartSkeleton />,
});

export function AnalyticsSection({ programId }: { programId: string }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <Collapsible expanded={expanded} onToggle={() => setExpanded(prev => !prev)}>
      {/* Mounted only when expanded; the chunk downloads on first open. */}
      {expanded && <EnrollmentChart programId={programId} />}
    </Collapsible>
  );
}
```

This is the same shape as [§5.7](05-client-server-boundaries.md#self-contained)'s
dynamically-imported dialog: encapsulation and lazy loading are natural partners, because the
component that owns the interaction is also the only one that knows when the code is actually
needed. Two mechanics to get right:

- **Call `dynamic()` inside client components.** **`Next.js`** **`Critical`** When a _server_
  component dynamically imports a client component, the code is not split, and `ssr: false` there is
  a build error. Do the splitting in the client file that renders the thing; a server component's
  own imports never needed splitting in the first place (they ship nothing).
- **`ssr: false` is for code that can't run on the server at all**: libraries that touch `window` at
  import time, canvas and map widgets. It skips the server prerender pass entirely, so reach for it
  only when the component genuinely can't produce server HTML; otherwise you're giving away
  first-paint content for nothing.
- **Declare lazy components at module top level, never inside a component.** **`React`**
  **`Critical`** The React docs call this out directly: a `lazy()`/`dynamic()` created inside a
  component body is a _new_ component on every render, so the loaded component unmounts and loses
  all state each time the parent re-renders.

**`components/campus/CampusMapPanel.tsx`** ✓

```tsx
'use client';
import dynamic from 'next/dynamic';

/* The map library reads window at import time - it cannot render on the
   server, period. ssr: false skips its server pass; the skeleton reserves
   the map's exact dimensions so the late arrival displaces nothing (§10.3). */
const CampusMap = dynamic(() => import('./CampusMap').then(m => m.CampusMap), {
  ssr: false,
  loading: () => <MapSkeleton />,
});
```

Libraries can be split without splitting a component at all - a plain `await import()` inside the
handler that needs it. A fuzzy-search library used only after the user types, a CSV exporter used
only on the export click:

**`components/table/ExportButton.tsx`** ✓

```tsx
'use client';
export function ExportButton({ rows }: { rows: Row[] }) {
  const [isPending, startTransition] = useTransition();

  return (
    <Button
      loading={isPending}
      onClick={() =>
        startTransition(async () => {
          /* The CSV library enters the browser on the first export click -
             not one page load sooner. */
          const { toCsv } = await import('@/lib/csv');
          download(toCsv(rows));
        })
      }
    >
      Export
    </Button>
  );
}
```

## <a id="candidates"></a>7.4 What earns a dynamic import, and what doesn't

The test is one question: **can the user see or use it at first paint?** If not, its code shouldn't
be in the first-render bundle.

| Candidate                                                                                            | Verdict                                                                                                                                                                        |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Dialogs, drawers, popovers, command palettes                                                         | **Always dynamic**: invisible until an interaction, by definition ([§5.7](05-client-server-boundaries.md#self-contained)).                                                     |
| Heavy libraries: charts, rich-text editors, PDF/file viewers, syntax highlighters, spreadsheet grids | **Always dynamic**: these dwarf your own code; none belong in a main bundle.                                                                                                   |
| Panels behind collapsed sections or non-default tabs                                                 | **Dynamic** when the content is client code; if the panel is server-rendered, prefer route segments ([§9.3](09-server-resolvable-state.md#tabs)) and there's nothing to split. |
| Handler-only libraries: exporters, parsers, fuzzy search                                             | **`await import()` in the handler**: no component wrapper needed.                                                                                                              |
| Small interactive leaves visible at first paint (buttons, inputs, menus)                             | **Leave them alone**: splitting a 2 kB component adds a round trip and a loading flash to save nothing. The chunk has to be worth its own request.                             |
| Anything above the fold that the first paint shows                                                   | **Never dynamic with a fallback the user will see**: you'd be manufacturing a skeleton for content the server could have delivered finished.                                   |

Don't guess: **measure**. **`React`** **`Very important`**
[`@next/bundle-analyzer`](https://nextjs.org/docs/app/guides/package-bundling) shows exactly which
imports own the bytes; the browser's coverage panel shows how much of the bundle the first paint
actually executed. The two usual convictions: a heavy library imported by a component that's visible
for 5% of sessions, and a "shared utils" module that pulls in a huge dependency through one
re-export.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                   | Scope         | Importance           |
| ------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------- | -------------------- |
| The bundle is the client module graphs: **shrink it with boundaries first** ([§5](05-client-server-boundaries.md)), `dynamic()` second.                | **`Next.js`** | **`Critical`**       |
| **Anything invisible at first paint loads behind `dynamic()`**: dialogs, drawers, collapsed panels, non-default tabs.                                  | **`React`**   | **`Very important`** |
| **Heavy libraries never ride the main bundle**: charts, editors, viewers split at their leaf; handler-only libraries via `await import()`.             | **`React`**   | **`Very important`** |
| `dynamic()` calls live **inside client components**; server-side dynamic imports of client components don't split, and `ssr: false` there is an error. | **`Next.js`** | **`Critical`**       |
| **Don't split the small or the visible**: a chunk must be worth its own network round trip.                                                            | **`React`**   | **`Important`**      |

> **Where to go deeper**
>
> React 19 docs: [lazy](https://react.dev/reference/react/lazy) ·
> [Suspense](https://react.dev/reference/react/Suspense). Next.js docs:
> [Lazy Loading guide](https://nextjs.org/docs/app/guides/lazy-loading) (`next/dynamic`,
> `ssr: false`, named exports, library imports) ·
> [Package Bundling](https://nextjs.org/docs/app/guides/package-bundling) (`@next/bundle-analyzer`).
> Full list in [§24](24-references.md).

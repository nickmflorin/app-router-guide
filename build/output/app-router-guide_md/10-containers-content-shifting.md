[← Contents](index.md)

_Chapter 10 · Part B: Contain the Unknown_

# Containers & Content Shifting

_Containers are the known half of "contain the unknown": they render immediately, they reserve
accurate space, and everything uncertain happens *inside* them. Get this right and nothing on the
page ever moves; get it wrong and the page shoves itself around every time a request lands._

## <a id="cost"></a>10.1 What content shifting costs

Content shift is the page rearranging itself while the user is already using it. The costs are
concrete: the paragraph they were reading jumps out from under their eyes; the button they were
about to press moves and they press what replaced it; scroll position stops meaning anything while
the page is still "settling." Each shift also re-runs layout for everything below it. On long pages,
repeatedly. And users read instability as unreliability: a page that jolts three times before it
settles _feels_ broken even when every request succeeded.

This is measured in the field as **Cumulative Layout Shift (CLS)**, one of Google's Core Web Vitals:
every unexpected shift is scored by how much of the viewport it moved, and the scores accumulate.
But the metric only measures the damage. The cause is always the same: **something rendered without
its space having been reserved.** And SPA-style pages have it worst, because when all data arrives
after hydration ([§3](03-mental-model.md)), _every region_ is a late arrival landing in unreserved
space, one request at a time, in whatever order the network decides.

```mermaid
flowchart LR
  subgraph NR["No reservation"]
    direction LR
    A1("t₀: user is reading,<br/>cursor on the Save button"):::neutral
    A1 -->|"stats land; no space was held"| A2("everything below is pushed down<br/>the click hits whatever moved"):::red
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style NR fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart LR
  subgraph RC["Reserved container"]
    direction LR
    B1("t₀: same page<br/>⏳ container holds the space"):::amberdash
    B1 -->|"same response lands"| B2("stats land in the held space<br/>nothing below ever knew"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style RC fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The same late-arriving stats block, frame by frame. Top: no space was held, so the landing
> displaces the text and the Save button mid-click. Bottom: the container held the space from first
> paint; the swap is invisible to everything around it.

## <a id="doctrine"></a>10.2 The container doctrine

The fix is a strict separation of ownership. Split every uncertain region into two roles:

- **The container is known.** It renders immediately, from the server, with the page's first paint:
  its chrome (card, border, heading, toolbar) and, critically, its _dimensions_. It is part of the
  scaffold, so it belongs with the structure ([§3](03-mental-model.md)'s app directory,
  [§10.4](#layouts) below). **`React`** **`Critical`**
- **The occupants are swapped inside it.** First the fallback, then the content - both rendered
  _into_ the container, both sized to fit the reservation. The Suspense boundary sits just inside
  the container's walls ([§11](11-suspense-streaming.md)).

Three rules make the separation real, and each one exists because breaking it produces a specific
visible bug:

| Rule                                                                                           | What breaking it looks like                                                                                           |
| ---------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| **The loading state never includes the container** it sits inside.                             | Double chrome for a moment (a card inside a card), then a jolt as the real content's chrome replaces the fallback's.  |
| **The suspended component never renders its own container.**                                   | Same double-chrome bug from the other side: the content arrives wearing a card the container already provides.        |
| **Both occupants fit the space the container reserved**: fallback and content, same footprint. | The swap itself shifts layout: a 3-bar skeleton replaced by a 400px table moves everything below it, boundary or not. |

**✕ Occupants own chrome and size**

**`page.tsx`** ✕

```tsx
<Suspense fallback={<StatsSkeleton />}>
  <ProgramStats programId={id} />
</Suspense>
```

**`StatsSkeleton.tsx`** ✕

```tsx
export function StatsSkeleton() {
  return (
    <Card title='Stats'>
      <Bars count={3} />
    </Card>
  );
}
```

> The fallback brings its own card: chrome that is torn down and rebuilt when the content arrives.
> Then `ProgramStats` renders another Card, and since neither declares a height, the swap reflows
> the page anyway.

**✓ Container owns chrome and size; occupants fill it**

**`page.tsx`** ✓

```tsx
<StatsCard>
  <Suspense fallback={<StatsSkeleton />}>
    <ProgramStats programId={id} />
  </Suspense>
</StatsCard>
```

> The container is server markup in the scaffold: chrome plus reserved height, painted with the
> shell.

**StatsCard.tsx - server, known, immediate** ✓

```tsx
export function StatsCard({ children }) {
  return (
    <section className='card'>
      <h3>Stats</h3>
      {/* The reservation lives here; both
          occupants render into this box. */}
      <div className='h-24'>{children}</div>
    </section>
  );
}
```

## <a id="reserving"></a>10.3 Reserving space honestly

A reservation is a promise about the future: the container claims the space its content will need.
The strategies, in order of preference:

- **Exact dimensions, when the content's size is knowable.** A paginated table with 10 rows of 44px
  is 440px before any data exists: rows-per-page times row height _is_ the reservation. Media is the
  canonical case: always give images explicit `width`/`height` (or `aspect-ratio`) so the browser
  reserves before loading; `next/image` enforces this. **`React`** **`Critical`**
- **`min-height`, when only the floor is knowable.** Reserve the minimum honest footprint: enough
  that the common case doesn't shift, growth is rare and downward. A dishonest reservation (a token
  40px under a region that always renders 400px) is just a smaller version of the same shift.
- **Flex-grow and scroll, for the main content region.** The strongest reservation is the viewport
  itself: the page frame is a column that clips itself (`h-full max-h-full overflow-hidden`): header
  and toolbars sized by content, the content region growing (`grow`) with `overflow-y: auto`. The
  page as a whole _never changes height_; tables can grow, filters can change the row count, and all
  of it happens inside a scroll area whose outer box is fixed. This is the default posture for every
  list/table page in the app. **`React`** **`Very important`**

**app/(admin)/reports/layout.tsx - the flex-grow-and-scroll frame** ✓

```tsx
export default function ReportsLayout({ children }) {
  return (
    {/* The column is exactly viewport height; the page never grows. */}
    <div className="flex h-full max-h-full overflow-hidden flex-col">
      <ReportsHeader />
      {/* The content region takes the remainder and scrolls inside.
          Whatever streams, loads, or grows in here, the frame holds. */}
      <main className="min-h-0 grow overflow-y-auto">
        {children}
      </main>
    </div>
  );
}
```

```mermaid
flowchart LR
  AH("App header (app layout)"):::blue
  SB("Sidebar (app layout)"):::blue
  subgraph RL["ReportsLayout"]
    direction TB
    RH("ReportsHeader<br/>sized by content, never scrolls"):::blue
    MN("main · grow · overflow-y-auto"):::green
  end
  style RL fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The flex-grow-and-scroll frame from the snippet above, on the page. The app layout owns the
> chrome: the app header bar across the top and the sidebar down the left. `ReportsLayout` is the
> dashed region beside the sidebar and beneath the app header: a column that clips itself
> (`h-full max-h-full overflow-hidden`). Inside it, `<ReportsHeader />` is a page-level header (not
> the app header), sized by its content; the main region takes `grow` and `overflow-hidden`,
> stretching to fill everything beneath the reports header and preventing overflow so scroll
> behavior can be defined by children content. The chrome, the frame, the layout content main, and
> both headers stay put no matter how much data lands. Color coding: gray is app chrome, blue is the
> known frame that `ReportsLayout` owns and reserves, and amber is the unknown: the rows that stream
> into the scroll region later, landing inside space that never moves.

Two more shift sources worth closing here. **Fonts**: a late-swapping webfont reflows every line of
text; `next/font` preloads and applies size-adjusted fallbacks so text renders in its final metrics
from the start **`Next.js`** **`Very important`**. And **conditionally-injected UI** (banners,
alerts, toolbars that appear after a check): give them reserved slots or overlay them; never insert
them into the flow above existing content.

## <a id="layouts"></a>10.4 Containers live in the scaffold

Where should containers be rendered? As high as their stability allows, which usually means **in the
layout or page, as part of the app directory's scaffold** ([§3](03-mental-model.md)). **`Next.js`**
**`Very important`** The payoff is navigation: layouts persist across route changes; they don't
re-render when you move between sibling pages ([§3.1](03-mental-model.md#rendering-model)). A
container rendered in the layout is therefore stable not just against its own content loading, but
against _navigation itself_: moving from one program's report to another swaps what's inside the
containers while the frame (header, tabs, table chrome) never repaints. The page stops feeling like
a sequence of pages and starts feeling like an application.

```mermaid
flowchart LR
  subgraph RA["/programs/42/report · Report tab"]
    direction TB
    L1("Layout: header + tabs + content container<br/>painted once"):::blue
    L1 --> C1("the Report tab: a table"):::green
  end
  subgraph RB["/programs/42/people · People tab"]
    direction TB
    L2("same Layout: header + tabs + container<br/>NOT re-rendered"):::blue
    L2 --> C2("the People tab: a profile"):::amber
  end
  RA -->|"switch tab: only the content swaps"| RB
  linkStyle default stroke:#737373,stroke-width:1.5px
  style RA fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  style RB fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

> A tab change within one program, drawn as what actually re-renders. Everything blue is the
> layout's scaffold (the program header, the tab bar, the content container): it was painted on the
> first visit and persists across the navigation, untouched
> ([§3.1](03-mental-model.md#rendering-model)). Only the region inside the container is torn down
> and replaced, and note it is not just different rows but a different shape entirely, the Report
> tab's table giving way to the People tab's profile, yet the frame it sits in never moves.

### <a id="route-groups"></a>Route groups: peers share one layout

The same persistence extends to **siblings**, and this is where it's most often thrown away. Routes
like `/learners`, `/evaluators`, and `/levels` are not nested under each other; they're peers. A
**route group** (a parenthesized folder that adds no URL segment) exists precisely so peers can
share one layout: **`Next.js`** **`Very important`** define the header, the tab bar, and the table
container once in the group's `layout.tsx`, and all three routes render inside it. Navigating
between them swaps each page's table and moves the active-tab highlight (a one-leaf
`useSelectedLayoutSegment` read, [§9.3](09-server-resolvable-state.md#tabs-layout)), while the frame
never repaints. Being siblings rather than children is not a reason to skip the shared layout; it's
the reason to reach for the group. The common layout should be leveraged as much as humanly
possible, never repeated redundantly at the top of each sibling page, where every navigation would
tear it down and rebuild it.

**app/(program)/ - one layout for three sibling routes** ✓

```text
(program)/                  the group adds no URL segment
├── layout.tsx              header + tabs + table container: painted once
├── learners/page.tsx       /learners
├── evaluators/page.tsx     /evaluators
└── levels/page.tsx         /levels
```

```mermaid
flowchart LR
  subgraph SG1["/learners"]
    direction TB
    G1("(program) layout: header + tabs + container<br/>painted once for the whole group"):::blue
    G1 --> H1("the learners table · Learners tab active"):::green
  end
  subgraph SG2["/evaluators"]
    direction TB
    G2("(program) layout: NOT re-rendered<br/>siblings share it via the route group"):::blue
    G2 --> H2("the evaluators detail · Evaluators tab active"):::amber
  end
  SG1 -->|"navigate: only the page content swaps"| SG2
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SG1 fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  style SG2 fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

> The sibling version of the previous figure. The routes are peers with different paths, yet the
> header, the tab bar, and the content container belong to the `(program)` group's layout, so a
> navigation between them re-renders only the page inside; the active-tab highlight comes from a
> tiny `useSelectedLayoutSegment` leaf, not from re-rendering the bar. The two pages even hold
> different shapes, a table for learners and a detail card for evaluators, and still the frame never
> moves. The wrong version repeats the header and tabs inside each sibling's page file, and every
> navigation tears down and rebuilds the exact chrome the user is staring at.

### <a id="layout-hierarchy"></a>The layout hierarchy: shared chrome, declared once

Route groups are one instance of a rule that governs the whole app directory: **chrome is composed
by nesting layouts, and each piece of it is declared exactly once, in the layout at the level where
it applies.** **`Next.js`** **`Critical`** The root layout (`app/layout.tsx`) owns the app-wide
shell: the header bar, the primary sidebar, whatever frames every screen. A section's layout owns
that section's chrome (a secondary nav, a section header, a tab bar). A page owns only its content.
Each layout renders its own chrome plus `{children}`, and the next layer down (a nested layout, then
a page) renders into that slot. The header and sidebar are written once, in the root, and every page
in the application renders within them.

```mermaid
flowchart TB
  root("app/layout.tsx · app shell: header + sidebar (once)"):::blue
  root -->|"renders {children} into"| main("<main> (app layout) · reserves the space, overflow-hidden"):::blue
  main -->|"the section layout fills it"| sec("app/programs/[id]/layout.tsx · section header + tabs (once)"):::blue
  sec -->|"renders {children} into"| smain("<main> (section layout) · reserves the space"):::blue
  smain -->|"the page fills it"| page("reports/page.tsx · content, fills the slot"):::green
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> Layers of chrome, each owning exactly one slice of the frame. The root layout renders the app
> header and sidebar and drops its `<main>` in the middle; that `<main>` is a fixed content slot
> that reserves the space and clips overflow. The section layout renders the program header and tabs
> and drops its own `<main>` below them, reserving the space for the page in turn; the page renders
> only its content and stretches to fill that innermost reserved slot. Every layout reserves a
> container for the layer beneath it, so nesting composes them into the screen the user sees and a
> navigation re-renders only the innermost box that changed.

The failure mode is re-declaring the shell lower down: a page (or, worse, every nested layout)
imports `<AppHeader />` and `<Sidebar />` and wraps its own content in them. It looks like it works,
and it is three kinds of wrong. It **re-mounts the shell on every navigation** instead of letting it
persist ([§3.1](03-mental-model.md#rendering-model)), so the header and sidebar visibly rebuild as
the user moves around. The copies **drift**: a change to the header lands in the routes that
remembered to update and not the others. And where a page sits under a section layout that _also_
renders the shell, the app paints the header **twice**.

**app/programs/[id]/reports/page.tsx - the shell, wrongly re-declared in a page** ✕

```tsx
export default function ReportsPage() {
  /* AppHeader and Sidebar are app-wide chrome. Rendering them here
     re-mounts them on every navigation and forks a private copy that
     drifts from every other page's. A page should return content. */
  return (
    <div className='app-shell'>
      <AppHeader />
      <Sidebar />
      <main className='min-h-0 grow overflow-hidden'>
        <ReportsTable />
      </main>
    </div>
  );
}
```

> Every page that does this owns a private copy of the app shell. The header and sidebar rebuild on
> each navigation instead of persisting, and the copies drift the moment one route updates the
> header and the rest do not.

The fix is to hoist each piece of chrome to the highest layout that needs it and let composition do
the rest. The root owns the shell; a section layout owns its own header and tabs; the page is a
leaf.

**app/layout.tsx - the app shell, declared once for every route** ✓

```tsx
export default function RootLayout({ children }: LayoutProps) {
  return (
    <html lang='en'>
      <body>
        <AppHeader />
        <div className='flex min-h-0 grow'>
          <Sidebar />
          {/* Every route renders here. A navigation swaps this slot;
              the header and sidebar persist, never re-rendering. */}
          <main className='min-h-0 grow overflow-hidden'>{children}</main>
        </div>
      </body>
    </html>
  );
}
```

> The app shell exists in exactly one file. Every page in the app is the `{children}` here, so it
> renders inside the header and sidebar without knowing they exist, and a navigation leaves them
> untouched ([§3.1](03-mental-model.md#rendering-model)).

**app/programs/[id]/layout.tsx - the section's chrome, declared once** ✓

```tsx
export default function ProgramLayout({ children }: LayoutProps) {
  return (
    <div className='flex min-h-0 grow flex-col'>
      <ProgramHeader />
      <ProgramTabs />
      {/* reports / people / settings fill this slot; each returns
          only its own content, never the header, tabs, or app shell */}
      {children}
    </div>
  );
}
```

> The section adds only its own chrome and nests inside the root's slot; `reports/page.tsx` is then
> a two-liner that returns `<ReportsTable />` and nothing else. The rule, stated plainly: if you are
> importing the app header or sidebar anywhere other than the one layout that owns it, that is the
> bug. It belongs in an ancestor layout, and the page belongs in that layout's `{children}`. Same
> statically-knowable composition as [§3.2](03-mental-model.md#app-directory): the folder tree is
> the layout tree.

This is also the bridge to [§14](14-blocking-requests.md): once containers live in the layout, each
one can be filled independently: its own data, its own Suspense boundary, its own error state.
That's exactly what parallel routes formalize ([§14.3](14-blocking-requests.md#parallel-routes)):
slots in the layout's scaffold, filled as independent units.

## <a id="rules"></a>The rules

| Rule                                                                                                                                 | Scope         | Importance           |
| ------------------------------------------------------------------------------------------------------------------------------------ | ------------- | -------------------- |
| Containers are **known, server-rendered, and painted with the first response**: chrome and dimensions both.                          | **`React`**   | **`Critical`**       |
| The loading state **never includes the container**; the suspended component **never renders its own container**.                     | **`React`**   | **`Critical`**       |
| Fallback and content **share one footprint**: the reservation is honest, and the swap moves nothing.                                 | **`React`**   | **`Critical`**       |
| List and table pages use the **flex-grow-and-scroll frame**: the page never changes height; growth happens inside the scroll region. | **`React`**   | **`Very important`** |
| **Media always declares its dimensions** (`next/image`, `aspect-ratio`); fonts load via `next/font`.                                 | **`Next.js`** | **`Critical`**       |
| Containers render **as high as their stability allows**: usually the layout, so navigation reuses them.                              | **`Next.js`** | **`Very important`** |

> **Where to go deeper**
>
> React 19 docs: [\<Suspense>](https://react.dev/reference/react/Suspense) (fallback semantics this
> chapter builds on). Next.js docs:
> [next/image](https://nextjs.org/docs/app/api-reference/components/image) ·
> [next/font](https://nextjs.org/docs/app/getting-started/fonts) ·
> [layout.js](https://nextjs.org/docs/app/api-reference/file-conventions/layout). Field metric:
> [Cumulative Layout Shift (web.dev)](https://web.dev/articles/cls). Full list in
> [§24](24-references.md).

[← Contents](index.md)

_Chapter 9 · Part A: Maximize the Known_

# Server-Resolvable State

_The first render is a function of the request. Nothing more. State the request carries (the URL,
route params, search params, cookies) is *known*; state living in a component's memory is invisible
to the server, and every pixel that depends on it is unknown. This chapter is about putting state
where the server can see it, which mostly means: use the URL more._

## <a id="principle"></a>9.1 The principle: state the server can see is content the server can finish

When a request arrives, the server knows exactly four kinds of state: the **path** (which page, and
its route params), the **search params** (the query string), the **cookies**, and the **headers**.
That's the complete list. Everything the first render shows must be derived from those, so every
piece of UI state you store anywhere else is a piece of UI the server cannot finish. **`Next.js`**
**`Critical`**

Watch what happens when a filtered table keeps its filter in `useState`. The server renders the page
with… which rows? It doesn't know the filter: the state won't exist until a client component mounts
and initializes it. So the table can't be server-rendered with real content; it becomes a client
component that fetches after hydration, and that buys the entire Part B problem set (spinners,
shifting, waterfalls; [§4.2](04-ssr.md#simplicity)) for a filter the URL could have carried. Move
the same state into the URL and the request _is_ the state: the server reads `?status=active`,
renders the right rows into HTML, and the "state management" is the platform's.

The bonus features come free, and they're not small. State in the URL is **shareable** (paste the
link, get the view), **refresh-proof** (F5 reproduces the page instead of resetting it),
**navigable** (back/forward walk through filter history), **deep-linkable** (dashboards, emails, and
docs can point at a specific view), and **supportable** ("send me the link" replaces "describe every
dropdown you touched"). A view that lives in component state has none of these; it dies with the
tab.

```mermaid
flowchart LR
  U1("/programs/42 · route param"):::blue -->|"resolves to"| P1("page header: Program 42 · Algebra I"):::neutral
  U2("/reports · route segment"):::blue -->|"resolves to"| P2("active tab: Reports"):::neutral
  U3("?q=algebra · search param"):::blue -->|"resolves to"| P3("search input: algebra"):::neutral
  U4("&page=3 · search param"):::blue -->|"resolves to"| P4("pagination: page 3"):::neutral
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
```

> One URL, `/programs/42/reports?q=algebra&page=3`, is a complete, serialized description of this
> view: the page, the active tab, the search text, and the pagination all resolve from it, on the
> server, into finished HTML. Anyone opening this link gets exactly this screen; nothing about it
> needs a client fetch or a `useState` to exist.

## <a id="url-state"></a>9.2 The URL is the state manager

What belongs in it: **filters, search text, sort column and direction, pagination, tabs, view modes
(table/grid), date ranges, expanded-group state on reports, selected item when it drives a panel**;
in short, anything that describes _which view of the data the user is looking at_. **`Next.js`**
**`Very important`** The reading side is a
[server page prop](https://nextjs.org/docs/app/api-reference/file-conventions/page); both are
Promises in [Next 16](https://nextjs.org/blog/next-16):

**`app/programs/[programId]/reports/page.tsx`** ✓

```tsx
export default async function ReportsPage({ params, searchParams }: PageProps) {
  const { programId } = await params;
  const { q = '', page = '1' } = await searchParams;

  /* The URL fully determines this render. The same link produces the same
     page for anyone, the rows arrive as HTML, and there is no client-side
     state to hydrate, restore, or lose. */
  const reports = await getReports(programId, { q, page: Number(page) });

  return <ReportTable reports={reports} />;
}
```

The writing side you've already seen: an interactive leaf updates the query string with
[`router.replace()`](https://nextjs.org/docs/app/api-reference/functions/use-router) inside a
transition, and the server page re-renders with fresh rows:
[§5.8](05-client-server-boundaries.md#refresh) has the search input,
[§11.5](11-suspense-streaming.md#refetch) builds the full table around it, and
[§5.6](05-client-server-boundaries.md#searchparams-boundary) covers the Suspense boundary the
reading leaf must carry. Two writing details worth pinning down:

- **`replace` vs `push` is a product decision about the back button.** Keystrokes and minor
  refinements should `replace` (back shouldn't step through every character typed); discrete view
  changes (a tab, a page number) can `push` so back walks the user's actual path.
- **Reading a search param makes that part of the render request-time**, which is exactly why it
  must sit behind a Suspense boundary under PPR
  ([§5.6](05-client-server-boundaries.md#searchparams-boundary)): the static shell prerenders, and
  the param-dependent region is a deliberate dynamic hole ([§4.4](04-ssr.md#page-cache)).

## <a id="tabs"></a>9.3 Tabs are routes in disguise

The clearest instance of the whole principle, and the instinct most worth unlearning, is **tabs held
in `useState`**. A tab bar is a set of views with identities. "Which view am I looking at?" is
precisely the kind of state the URL exists to answer, and holding it in memory forfeits everything
at once: the link can't say which tab it points at, refresh snaps back to the default, the server
can't render the active panel's content, and, since every panel must be reachable by a client-side
click, _all_ the panels ship to the client, rendered or not ([§7](07-first-render-js.md)).

**✕ Tabs in state: the smell**

**`ProgramView.tsx`** ✕

```tsx
'use client';
export function ProgramView() {
  const [tab, setTab] = useState('reports');

  return (
    <>
      <TabButton active={tab === 'reports'} onClick={() => setTab('reports')}>
        Reports
      </TabButton>
      {tab === 'reports' && <Reports />}
      {tab === 'roster' && <Roster />}
    </>
  );
}
```

> View identity held in memory: not shareable, not refresh-proof, invisible to the server, and every
> panel ships to the client whether shown or not.

**✓ Tabs as route segments**

**the route structure** ✓

```text
app/
└── programs/
    └── [programId]/
        ├── layout.tsx
        ├── reports/
        │   ├── page.tsx
        │   ├── loading.tsx
        │   └── error.tsx
        ├── roster/
        │   ├── page.tsx
        │   ├── loading.tsx
        │   └── error.tsx
        └── settings/
            ├── page.tsx
            ├── loading.tsx
            └── error.tsx
```

> The header and tab bar render once in `layout.tsx` and persist across tab changes
> ([§3.1](03-mental-model.md#rendering-model)). Each tab is a segment whose `page.tsx` is
> server-rendered, streamed, and prefetched by its Link, and each brings its own `loading.tsx` and
> `error.tsx` boundaries ([§11.2](11-suspense-streaming.md#streaming)).

With segments, each tab is a page: server-rendered with real content, prefetched by its `<Link>`
before the click ([§4.5](04-ssr.md#prefetching)), and addressable from anywhere. That leaves one
real decision: **where does the tab bar live, and how does it know which tab is active?** There are
four URL-backed approaches, and they are not equal. In order of preference:

### <a id="tabs-page"></a>Approach 1: segments, with the bar in each page

The page already knows which page it is. So let each sibling page render the tab bar and _tell it_
which tab is active, as a plain prop. The bar becomes a pure server component: no directive, no
hook, no hydration, nothing read back from the URL at runtime, because the active tab is a static
fact of the file it is rendered from. **`React`** **`Very important`**

**components/program/ProgramTabs.tsx - a server component; no directive, no hook** ✓

```tsx
export function ProgramTabs({ programId, active }: { programId: string; active: TabId }) {
  return (
    <TabList>
      {TABS.map(tab => (
        <TabLink
          key={tab.href}
          href={`/programs/${programId}/${tab.href}`}
          active={tab.href === active}
        >
          {tab.label}
        </TabLink>
      ))}
    </TabList>
  );
}
```

**app/programs/[programId]/reports/page.tsx - the page declares its own identity** ✓

```tsx
export default async function ReportsPage({ params }: Props) {
  const { programId } = await params;
  return (
    <div className='flex min-h-0 grow flex-col'>
      <ProgramTabs programId={programId} active='reports' />
      <Reports programId={programId} />
    </div>
  );
}
```

> The benefit is purity: zero client JavaScript for the strip, and the active state never has to be
> computed because it was never unknown. The costs are two. The bar lives at page level, so it
> re-renders on every tab change (cheaply: it is a row of links, and the swap is invisible when the
> markup is identical), and every sibling page must remember to render it, which a shared server
> wrapper mitigates but does not delete.

### <a id="tabs-layout"></a>Approach 2: segments, with the bar in the layout

If the bar should be written once and _never repaint_ across tab changes, it belongs in the (group)
layout ([§10.4](10-containers-content-shifting.md#layouts)). That buys the strongest stability the
router offers, and it costs exactly one small client boundary: layouts persist across navigations
without re-rendering ([§3.1](03-mental-model.md#rendering-model)), so a server-rendered active state
in a layout would go stale on the first click. Only a client component re-renders during navigation,
and the platform ships a purpose-built hook for precisely this: `useSelectedLayoutSegment`, which
reads the active route segment one level below the layout. Prefer it over `usePathname`
string-matching: it is semantic, and it doesn't break when routes nest. **`Next.js`**
**`Very important`**

**app/programs/[programId]/layout.tsx - the bar is written once, in the persistent frame** ✓

```tsx
export default async function ProgramLayout({ children, params }: LayoutProps) {
  const { programId } = await params;
  return (
    <div className='flex max-h-full flex-col overflow-hidden'>
      <ProgramHeader programId={programId} />
      <ProgramTabs programId={programId} />
      <main className='min-h-0 grow overflow-y-auto'>{children}</main>
    </div>
  );
}
```

> The layout owns the header and the bar; each tab's `page.tsx` swaps in as `children` beneath them.
> Because the layout persists across sibling navigations, this markup renders once per visit, not
> once per tab change.

**components/program/ProgramTabs.tsx - the one client leaf a layout-resident bar needs** ✓

```tsx
'use client';
import { useSelectedLayoutSegment } from 'next/navigation';

export function ProgramTabs({ programId }: { programId: string }) {
  /* The segment one level below the layout: "reports" | "roster" |
     "settings". Re-renders on navigation because this is a client leaf;
     the layout around it never does. */
  const segment = useSelectedLayoutSegment();

  return (
    <TabList>
      {TABS.map(tab => (
        <TabLink
          key={tab.href}
          href={`/programs/${programId}/${tab.href}`}
          active={tab.href === segment}
        >
          {tab.label}
        </TabLink>
      ))}
    </TabList>
  );
}
```

> Rendered once from the layout, persistent across every tab change, and the active indicator
> updates because this leaf (alone) re-renders. The trade against Approach 1 is one small client
> boundary and its hydration, purchased deliberately for the never-repaints guarantee. Between the
> two segment approaches the choice is taste and stakes: bar-in-page when zero client JS matters
> most, bar-in-layout when the persistent frame does.

### <a id="tabs-parallel"></a>Approach 3: a parallel-route slot, when tabs are one region among several

A third segment-based shape exists for a specific composition: the tabbed area is _part_ of the
page, sitting beside content that must not re-render when the tab changes. Make the tabbed region a
**[parallel-route slot](https://nextjs.org/docs/app/api-reference/file-conventions/parallel-routes)**
([§14.3](14-blocking-requests.md#parallel-routes)) with its own sub-routes: the tab links are
ordinary URLs, only the slot's subtree navigates, and every sibling region keeps its state untouched
([§14.3](14-blocking-requests.md#slot-subroutes)'s sub-navigation mechanics). Each tab is still a
real segment, so the per-tab splitting, `loading.tsx`/`error.tsx`, and prefetching all survive.

**app/programs/[programId]/ - the tabbed region is a slot beside the main content** ✓

```text
[programId]/
├── layout.tsx              renders children AND the view slot
├── page.tsx                the always-present summary
├── default.tsx             children's fallback on hard loads (§14.3)
└── @view/
    ├── reports/page.tsx    /programs/[id]/reports
    ├── roster/page.tsx     /programs/[id]/roster
    └── default.tsx
```

**app/programs/[programId]/layout.tsx - the slot renders alongside the page** ✓

```tsx
export default async function ProgramLayout({ children, view, params }: Props) {
  const { programId } = await params;
  return (
    <div className='flex max-h-full flex-col overflow-hidden'>
      {children}
      <ProgramTabs programId={programId} />
      {/* The frame clips; it's up to the slot's children to implement scroll. */}
      <section className='min-h-0 grow overflow-hidden'>{view}</section>
    </div>
  );
}
```

> A tab click navigates only the `@view` slot's subtree; the summary above it never re-renders and
> never loses state. Slots can also be rendered _conditionally_ by the layout
> (`{isAdmin ? adminView : view}`), which is how role-dependent tab sets stay server-decided. The
> cost is ceremony: slot folders, `default.tsx` files for hard loads, and a structure worth
> reserving for pages where independent regions genuinely coexist; when the page _is_ the tabs,
> Approaches 1 and 2 are simpler.

### <a id="tabs-param"></a>Approach 4: a query param (the last URL resort)

The fourth shape keeps one route and rides the tab on the query string: `?tab=roster`, with the
server page switching on `searchParams`. It is still the URL, so it keeps the non-negotiables
(shareable, refresh-proof, server-resolvable), which places it far above `useState`. But among the
URL options it should be the **deliberate last choice** for tabs, because it discards everything the
router grants to segments:

**app/programs/[programId]/page.tsx - one route; the tab rides the query string** ⚠︎

```tsx
import dynamic from 'next/dynamic';

/* Recover code splitting by hand: each panel is its own chunk, loaded
   only when its tab is active. Segments would have done this for free. */
const PANELS = {
  reports: dynamic(() => import('./panels/Reports').then(m => m.Reports)),
  roster: dynamic(() => import('./panels/Roster').then(m => m.Roster)),
  settings: dynamic(() => import('./panels/Settings').then(m => m.Settings)),
};

export default async function ProgramPage({ params, searchParams }: Props) {
  const { programId } = await params;
  const { tab = 'reports' } = await searchParams;
  const Panel = PANELS[tab] ?? PANELS.reports;

  return (
    <div className='flex min-h-0 grow flex-col'>
      <ViewTabs active={tab} />
      {/* Recover the loading boundary by hand: panels that fetch on the
          server suspend here instead of blocking the whole page. */}
      <Suspense fallback={<PanelSkeleton />}>
        <Panel programId={programId} />
      </Suspense>
    </div>
  );
}
```

> If you take this road, take all of it: the panels must be `dynamic()` imports (or the inactive
> tabs' code ships anyway, [§8](08-bundle-size-code-splitting.md)) and any panel that fetches
> server-side data must sit behind its own `Suspense` (or its fetch blocks the entire page's
> render). Notice what that adds up to: the page is hand-building the code loading, the boundary,
> and the switch that the file system provides for free, and it still has no per-tab `error.tsx` and
> no per-tab prefetch.

- **No per-tab code splitting.** The router splits by route segment, and it cannot split what the
  URL doesn't distinguish: all three panels' code belongs to one page module and loads together
  ([§8](08-bundle-size-code-splitting.md)). With segments, only the visited tab's panel ships.
- **No per-tab file conventions.** Segments get their own `loading.tsx` and `error.tsx` for free; a
  query-param page hand-builds every boundary, and an error in one panel is contained only as well
  as you remembered to contain it.
- **Coarser re-renders, weaker prefetch.** A tab change re-renders the entire page segment on the
  server rather than swapping one child segment beneath a persistent parent. And `<Link>` prefetches
  route segments: three tabs as segments are each prefetched before the click, while `?tab=`
  variants of one route are not prefetched apiece.
- **Wrong semantics.** Query parameters parameterize a view (sort, filter, page); tabs _are_ views.
  A thing with an identity deserves an address, and downstream machinery (caching, analytics, error
  reporting) all keys more usefully on paths than on params.

Where the param version is genuinely fine: toggle-like variations of one view that share the same
data and nearly the same code, where separate folders would be ceremony; and embedded sub-switches
too minor to deserve routes. When you do use it, [§9.4](#url-writes)'s transition-plus-optimistic
recipe is what keeps it feeling native.

```mermaid
flowchart LR
  subgraph T1["1 · bar in each page"]
    direction LR
    p1("layout: persists"):::neutral --> p2("bar: re-renders, cheap"):::amber
    p2 --> p3("panel: segment swaps in"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style T1 fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#525252
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

```mermaid
flowchart LR
  subgraph T2["2 · bar in the layout"]
    direction LR
    q1("layout: persists"):::neutral --> q2("bar: persists"):::neutral
    q2 --> q3("panel: segment swaps in"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style T2 fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#525252
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

```mermaid
flowchart LR
  subgraph T3["3 · a @view slot"]
    direction LR
    r1("layout + siblings: persist"):::neutral --> r2("bar: persists"):::neutral
    r2 --> r3("panel: slot swaps in"):::cyan
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style T3 fill:#ffffff,stroke:#e0e0e0,color:#0e7490,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#525252
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

```mermaid
flowchart LR
  subgraph T4["4 · ?tab= param"]
    direction LR
    s1("layout: persists"):::neutral --> s2("bar: re-renders"):::amber
    s2 --> s3("panel: re-renders with the page"):::amber
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style T4 fill:#ffffff,stroke:#e0e0e0,color:#8a5a00,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#525252
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

> The same tab click, four blast radii. Approaches 1 and 2 swap a route segment beneath a persistent
> layout (2 additionally never repaints the bar); Approach 3 confines the swap to one slot while
> sibling regions hold their state; Approach 4 re-renders the whole page segment, and is the only
> row where the panel loses per-tab splitting, loading/error files, and prefetching.

Two of the diagram's labels are worth unpacking. **Why the bar's re-render is cheap in Approach 1
but not in Approach 4:** in Approach 1 the bar is a small server-rendered row of links that swaps in
next to its sibling panel segment while the parent layout and the rest of the tree stay untouched,
so the work is bounded to the one segment that changed. In Approach 4 the tab is not a segment at
all, so the router has nothing to swap surgically: the entire page component re-executes on the
server as a single unit, bar and panel and every param-dependent branch together. Same word on the
row, a far larger blast radius.

**The difference between a segment swapping in and a slot swapping in:** a segment swap replaces the
single active child segment beneath a persistent layout, which is ordinary nested routing (a layout
has exactly one active child at each level, and that child is what changes). A slot swap navigates
one named parallel-route slot (Approach 3's `@view`) while the layout's other children and its
sibling slots keep their own state and do not re-render. That is precisely why Approach 3 can hold
sibling state the others cannot: slots let several regions sit side by side and navigate
independently, whereas a plain segment is the layout's one dynamic child.

| Approach                            | Client JS      | Bar persistence                     | Per-tab splitting + loading/error files | Prefetched per tab |
| ----------------------------------- | -------------- | ----------------------------------- | --------------------------------------- | ------------------ |
| **1 · Segments, bar in each page**  | None           | Re-renders per change (cheap)       | Yes                                     | Yes                |
| **2 · Segments, bar in the layout** | One small leaf | Never repaints                      | Yes                                     | Yes                |
| **3 · Parallel-route slot**         | One small leaf | Bar + sibling regions never repaint | Yes (slot sub-routes)                   | Yes                |
| **4 · Query param**                 | None required  | Re-renders with the page            | No: one module, hand-built boundaries   | No                 |

So the full ladder reads: **segments (bar in the page, or in the layout with the one-leaf
indicator), a parallel slot when the tabs share the page with regions that must hold state, then a
search param, then, for genuinely cosmetic switches only, state**. Each step down should be a
deliberate decision, not a habit. **`Next.js`** **`Very important`**

## <a id="url-writes"></a>9.4 Writing the URL: transitions, stale content, and optimistic tabs

Reading the URL is half the contract; the other half is writing it, because **writing the URL is how
a client leaf forces the server to re-render.** **`Next.js`** **`Critical`** When a leaf calls
`router.replace()` with a new query string, the router performs a client-side transition to the same
route: the server re-renders the page with the new `searchParams`, and the fresh RSC payload merges
into the tree in place ([§4.5](04-ssr.md#routing)). Watch the network tab while it happens: no
document reload, just a small RSC request carrying the re-rendered segments. The URL write _is_ the
refetch.

Three refinements turn that mechanic into UI that feels instant. First, **wrap the write in a
transition**: the App Router treats navigations as transitions, so an already-revealed Suspense
boundary keeps its current content instead of re-showing a fallback
([§11.5](11-suspense-streaming.md#refetch)), and your own `useTransition` gives you `isPending` as
the loading indicator. Second, **show the stale content while the new render is in flight**: dim it
against `isPending`, or reach for `useDeferredValue` when the results are client-rendered; both
worked examples live in [§11.5](11-suspense-streaming.md#refetch). Third, and this is the one that
makes tabs feel native: **update the selection optimistically.**

The problem with URL-derived tab state alone: the active highlight comes from `searchParams`, which
only changes when the server render lands. Click a tab and the highlight lags behind by the length
of the render. React 19's [`useOptimistic`](https://react.dev/reference/react/useOptimistic) closes
that gap: set the optimistic value immediately inside the transition, and React reconciles it with
the URL-derived value automatically when the new payload arrives (or reverts it if the navigation
fails):

**ViewTabs.tsx (inner; the baked-in Suspense wrapper of §5.6 is omitted)** ✓

```tsx
'use client';
export function ViewTabsInner() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const [isPending, startTransition] = useTransition();

  /* The URL is the source of truth; the optimistic value fronts for it
     while the server render is in flight. */
  const urlView = searchParams.get('view') ?? 'reports';
  const [view, setOptimisticView] = useOptimistic(urlView);

  return (
    <TabList data-pending={isPending}>
      {TABS.map(tab => (
        <TabButton
          key={tab.value}
          active={view === tab.value}
          onClick={() =>
            startTransition(() => {
              setOptimisticView(tab.value);
              const params = new URLSearchParams(searchParams);
              params.set('view', tab.value);
              router.replace(`?${params.toString()}`);
            })
          }
        >
          {tab.label}
        </TabButton>
      ))}
    </TabList>
  );
}
```

> The clicked tab highlights instantly: `setOptimisticView` applies before the server render starts,
> the transition carries the URL write, and when the fresh payload lands the optimistic value
> reconciles with the URL-derived one automatically. If the navigation fails, React reverts the
> highlight for free. The interaction is never blocked by the page render; only the panel content
> waits, dimmed, per [§11.5](11-suspense-streaming.md#refetch).

The result is the best of both worlds from [§9.3](#tabs)'s ladder: the URL stays the source of truth
(shareable, refresh-proof, server-rendered), and the interaction feels as immediate as any
`useState` tab bar. The same recipe applies to any URL-backed control: filters, sort toggles,
pagination, view switches.

## <a id="filter-table"></a>9.5 Worked example: a filterable data table

Everything so far in this chapter converges on one very common screen: a page with chrome (a nav, a
sidebar, a header), a **filters bar**, and a **data table** below it. **`Next.js`** **`Critical`**
The instinct from the old model is a single `"use client"` component that holds the filter values in
`useState` and refetches the rows in an effect whenever they change. The server-first version
inverts that: the only client code is the individual inputs, each writing one param to the URL, and
the table is a server component that reads those params and fetches. Nothing else on the page is
interactive, so nothing else ships JavaScript.

```mermaid
flowchart TB
  hdr("App chrome + page header · static"):::blue
  hdr --> fb("Filters bar")
  fb --> st("Status select · client leaf, writes ?status"):::cyan
  fb --> q("Search input · client leaf, writes ?q"):::cyan
  fb --> tbl("Programs table · server component<br/>reads searchParams, fetches, behind Suspense"):::green
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The same anatomy as everywhere else in the guide: the chrome and the page header are static, the
> two filter inputs are the page's only client leaves (each owns one control and writes one param),
> and the table is a server component that reads the params, fetches, and streams in behind a
> [Suspense](11-suspense-streaming.md#mechanism) boundary.

### <a id="filter-inputs"></a>One client leaf per input

Break the filters bar apart so that **each input is its own small `"use client"` component.** A
status dropdown and a text search are two leaves, not one filter panel; each reads only its own
current value (handed down from the server) and, on change, writes only its own param, in a
transition, preserving the others. This is the push-down instinct of
[§5.3](05-client-server-boundaries.md#push-down) applied to a toolbar: the boundary wraps the one
control that needs a handler, not the row it sits in.

**StatusFilter.tsx - one leaf, one control, one param** ✓

```tsx
'use client';
export function StatusFilter({ value }: { value: string }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [isPending, startTransition] = useTransition();

  function setStatus(next: string) {
    const params = new URLSearchParams(searchParams);
    next === 'all' ? params.delete('status') : params.set('status', next);
    params.delete('page'); // a new filter resets pagination
    startTransition(() => {
      router.replace(`?${params.toString()}`, { scroll: false });
    });
  }

  return (
    <select
      data-pending={isPending ? '' : undefined}
      value={value}
      onChange={e => setStatus(e.target.value)}
    >
      <option value='all'>All statuses</option>
      <option value='active'>Active</option>
      <option value='archived'>Archived</option>
    </select>
  );
}
```

> The leaf reads its current value from a prop (the server passes it), and its only side effect is
> writing `?status`. `scroll: false` stops the page from jumping to the top on every change;
> deleting `?page` is the "reset the dependent state" habit, so filtering never strands you on a
> page that no longer exists. The write is the refetch ([§9.4](#url-writes)).

The search input is the same shape, with one addition: **debounce the write** so a round trip fires
once the user pauses, not on every keystroke. The input stays uncontrolled (`defaultValue`) because
between writes its own keystrokes are the source of truth; the URL catches up a beat later.

**SearchFilter.tsx - same shape, debounced** ✓

```tsx
'use client';
export function SearchFilter({ value }: { value: string }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [isPending, startTransition] = useTransition();

  const write = useDebouncedCallback((q: string) => {
    const params = new URLSearchParams(searchParams);
    q ? params.set('q', q) : params.delete('q');
    params.delete('page');
    startTransition(() => {
      router.replace(`?${params.toString()}`, { scroll: false });
    });
  }, 300);

  return (
    <input
      type='search'
      data-pending={isPending ? '' : undefined}
      defaultValue={value}
      onChange={e => write(e.target.value)}
      placeholder='Search programs'
    />
  );
}
```

> Two independent leaves, two params, and neither clobbers the other: each rebuilds the query from
> the live
> [`useSearchParams()`](https://nextjs.org/docs/app/api-reference/functions/use-search-params) and
> changes only its own key. Add a sort control or a date range later and it is one more leaf, not a
> rewrite of a growing filter object.

### <a id="filter-server"></a>The server reads the params and refetches

The page is a server component. It reads the params once, hands each one to the input that renders
it (so the controls show the current state after a reload or a shared link), and hands them to the
table (so it fetches). The table sits behind a [Suspense](11-suspense-streaming.md#mechanism)
boundary so its data never blocks the chrome or the filters bar from painting.

**app/programs/page.tsx - reads params, feeds the inputs and the table** ✓

```tsx
export default async function ProgramsPage({ searchParams }: PageProps) {
  const { status = 'all', q = '' } = await searchParams;

  return (
    <div className='group flex min-h-0 grow flex-col'>
      <PageHeader title='Programs' />

      {/* Static bar; only its inputs are client leaves. */}
      <FiltersBar>
        <StatusFilter value={status} />
        <SearchFilter value={q} />
      </FiltersBar>

      {/* Fallback shows once, on first load. A filter change keeps the old
          rows on screen and dims them (below) instead of flashing this. */}
      <Suspense fallback={<TableSkeleton />}>
        <div className='transition-opacity group-has-[[data-pending]]:opacity-50'>
          <ProgramsTable status={status} q={q} />
        </div>
      </Suspense>
    </div>
  );
}
```

> There is deliberately no `key` on the Suspense boundary: keying it by the params would remount it
> and re-show the skeleton on every filter change, the exact flash you are trying to avoid. Leaving
> it stable lets the transition keep the old rows visible while the new ones stream in.

**ProgramsTable.tsx - the params ARE the function signature** ✓

```tsx
export async function ProgramsTable({ status, q }: Props) {
  /* The fetch lives at the leaf that needs it (§5.3), keyed by the params.
     Changing the URL re-runs this component on the server with new args. */
  const programs = await db.programs.findMany({
    where: {
      status: status === 'all' ? undefined : status,
      name: q ? { contains: q, mode: 'insensitive' } : undefined,
    },
    orderBy: { updatedAt: 'desc' },
  });

  if (programs.length === 0) return <EmptyState query={q} />;

  return (
    <table>
      <tbody>
        {programs.map(p => (
          <ProgramRow key={p.id} program={p} />
        ))}
      </tbody>
    </table>
  );
}
```

> No `"use client"`, no effect, no request-state machine: the component awaits its data while it
> renders, and its arguments are the URL params. This is the whole payoff of [§9.2](#url-state): the
> query string is the page's function signature, and the server is free to cache and dedupe the
> fetch ([§16](16-dedupe-caching.md)).

### <a id="filter-swap"></a>How the table swaps in without a reload

The cycle is the mechanic of [§9.4](#url-writes), made concrete. A leaf writes the URL inside a
transition; the router issues an RSC request for the same route; the server re-renders with the new
`searchParams` and refetches; the fresh RSC payload for the changed segment merges into the tree in
place ([§4.5](04-ssr.md#routing)). The document never reloads, and the parts that did not change
(the chrome, the sidebar, the filters bar and its focus, the scroll position) are never touched.

```mermaid
flowchart LR
  leaf("filter leaf writes ?status"):::cyan -->|"transition"| url("URL changes"):::blue
  url -->|"RSC request"| srv("server re-renders and refetches"):::blue
  srv -->|"RSC payload"| tbl("table region swaps in place"):::green
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> One filter change is one small RSC round trip, not a page load. Because the App Router runs the
> navigation as a transition, the already-revealed Suspense boundary keeps the old rows on screen
> rather than re-showing the skeleton ([§11.5](11-suspense-streaming.md#refetch)); only the table
> subtree re-renders when the payload arrives.

### <a id="filter-feedback"></a>Feedback while it reloads: dim, do not flash

Because the transition holds the old rows in place, the table would otherwise sit there looking
unchanged while the fetch runs. Give the user a signal by **dimming the stale rows.** Each leaf
already flips a `data-pending` attribute on itself during its transition; a single
`group-has-[[data-pending]]` selector on the table wrapper (in the page above) lets the
server-rendered table dim itself while any filter is in flight, with no shared client state and no
prop drilling. The rows fade to half opacity, then snap back to full when the new payload lands.

That `isPending`-driven dim is the right tool when the results come from the server. When the
filtering happens _on the client_ instead (a large in-memory list, no round trip),
`useDeferredValue` is the analog: it keeps the last committed list on screen while an expensive
re-filter is prepared, and comparing the current value to the deferred one tells you the list is
stale.

**ResultsView.tsx - client-side filtering: useDeferredValue for the same dim** ✓

```tsx
'use client';
export function ResultsView({ rows, query }: { rows: Row[]; query: string }) {
  /* Keep the last-rendered list on screen while a new one is prepared;
     compare the two values to know the visible list is stale. */
  const deferredQuery = useDeferredValue(query);
  const isStale = query !== deferredQuery;
  const visible = useMemo(() => filterRows(rows, deferredQuery), [rows, deferredQuery]);

  return (
    <ul className='transition-opacity' style={{ opacity: isStale ? 0.5 : 1 }}>
      {visible.map(r => (
        <ResultRow key={r.id} row={r} />
      ))}
    </ul>
  );
}
```

> Same shape as the server case, different engine: `deferredQuery` lags `query` by one render,
> `isStale` is the dim flag, and the old list stays visible until the re-filter commits. Rule of
> thumb: URL write plus `isPending` for server-fetched results, `useDeferredValue` when the work is
> client-side ([§11.5](11-suspense-streaming.md#refetch)).

## <a id="cookies"></a>9.6 Cookies: preferences that follow the user, not the URL

Some state should survive across pages and sessions but has no business in a link: the collapsed
sidebar, a table-density preference, the dismissed-announcement flag, theme. Put those in
**[cookies](https://nextjs.org/docs/app/api-reference/functions/cookies)** (the other channel the
request carries), and the server resolves them at first render, which is what kills the
flash-of-wrong-state that `localStorage` approaches are doomed to (the server can't read
`localStorage`, so it always renders the default first and corrects after hydration). **`Next.js`**
**`Very important`**

**`app/(dashboard)/layout.tsx`** ✓

```tsx
import { cookies } from 'next/headers';

export default async function DashboardLayout({ children }: LayoutProps) {
  /* A preference that must survive across pages and sessions, and that the
     server needs at first render to avoid a flash of the wrong layout:
     a cookie, not useState, not localStorage. */
  const store = await cookies();
  const collapsed = store.get('sidebar-collapsed')?.value === 'true';

  return <Shell sidebarCollapsed={collapsed}>{children}</Shell>;
}
```

The same caveat as search params applies: reading cookies makes that part of the tree request-time,
so under PPR it belongs inside a deliberate dynamic region ([§4.4](04-ssr.md#page-cache)). The rule
of thumb for choosing the channel: **the URL describes the view, cookies describe the viewer.** A
filter is the view: anyone with the link should get it. A collapsed sidebar is the viewer: it would
be bizarre in a shared link.

## <a id="client-state"></a>9.7 What genuinely stays client state

The point is not that `useState` is bad; it's that it should hold **interaction**, not **identity**.
Ephemeral, mid-gesture, this-tab-only state is exactly what it's for: the text in an input _before_
it's committed to the URL (the debounced draft in [§11.5](11-suspense-streaming.md#refetch)), the
open/closed flag of a dialog or menu living in its leaf
([§5.7](05-client-server-boundaries.md#self-contained)), hover and focus, an in-flight optimistic
value, a drag mid-drag. **`React`** **`Very important`**

Two questions sort every case. **Would the user expect it back after a refresh, or want it in a
shared link?** Then it's the URL (view) or a cookie (preference). **Does the server need it to
render real content?** Then it must be server-resolvable, full stop. Content the server can't finish
is Part B's territory, entered only deliberately. If both answers are no, it's interaction state:
keep it in the leaf, in memory, where it costs nothing.

## <a id="nuqs"></a>9.8 Less plumbing: typed search params with nuqs

Everything in this chapter works with nothing but the framework: `useSearchParams`,
`URLSearchParams`, `router.replace()`, a transition, and `useOptimistic` when the highlight must not
lag. But the wiring in [§9.4](#url-writes) is boilerplate you will rewrite once per control, and
there are packages that fold it into a single hook. The one worth knowing is
[nuqs](https://nuqs.dev): type-safe search-param state for the App Router (among others), with a
`useState`-shaped API. **`Next.js`** **`Important`** Setup is one provider (wrap the root layout in
its `NuqsAdapter`); after that, a query param reads like local state:

**`SearchInput.tsx`** ✓

```tsx
'use client';
import { useQueryState, parseAsString } from 'nuqs';

export function SearchInput() {
  /* Reads and writes ?q= like useState. shallow: false is the mechanic of
     §9.4: the URL write notifies the server, which re-renders the page
     with the new searchParams. */
  const [query, setQuery] = useQueryState(
    'q',
    parseAsString.withDefault('').withOptions({ shallow: false }),
  );

  return <SearchField value={query} onChange={v => setQuery(v)} />;
}
```

> One hook replaces the manual read-parse-write pipeline: the typed parser owns defaults and
> serialization, and setting the state writes the URL. Everything stays inspectable in the address
> bar; nothing moved into component memory.

The defaults deserve attention: nuqs updates the URL _shallowly_ (client-only) unless you pass
`shallow: false`, so opting into the server re-render stays a deliberate choice, exactly as this
chapter frames it. Beyond that it covers the refinements of [§9.4](#url-writes) for free: a
`startTransition` option surfaces `isPending` while the server render is in flight, a `history`
option chooses replace-vs-push per control ([§9.2](#url-state)), and built-in throttling and
debouncing tame high-frequency writers like search inputs. On the server, companion helpers
(`createSearchParamsCache`, `createLoader`) parse the same param definitions inside server
components, so client and server share one typed schema instead of two hand-rolled parsers. None of
this changes the doctrine: the URL is still the state manager; a library like nuqs just makes the
right pattern the ergonomic one.

## <a id="rules"></a>The rules

| Rule                                                                                                                                       | Scope         | Importance           |
| ------------------------------------------------------------------------------------------------------------------------------------------ | ------------- | -------------------- |
| State the first render depends on **must be server-resolvable**: the URL, route params, search params, or cookies; never component memory. | **`Next.js`** | **`Critical`**       |
| Filters, search, sort, pagination, tabs, view modes, date ranges: **the view lives in the URL**.                                           | **`Next.js`** | **`Very important`** |
| **Tabs are routes**: segments first, a search param second, `useState` only for cosmetic switches, deliberately.                           | **`Next.js`** | **`Very important`** |
| Cross-page, cross-session preferences go in **cookies, read on the server**: the URL describes the view; cookies describe the viewer.      | **`Next.js`** | **`Very important`** |
| `useState` holds **interaction, not identity**: drafts mid-edit, open leaf widgets, hover/focus, in-flight optimism.                       | **`React`**   | **`Very important`** |

> **Where to go deeper**
>
> React 19 docs:
> [Choosing the State Structure](https://react.dev/learn/choosing-the-state-structure) ·
> [Sharing State Between Components](https://react.dev/learn/sharing-state-between-components)
> (lifting state, and why the URL is the ultimate lift). Next.js docs:
> [page.js: `params` and `searchParams`](https://nextjs.org/docs/app/api-reference/file-conventions/page)
> · [useSearchParams](https://nextjs.org/docs/app/api-reference/functions/use-search-params) ·
> [cookies](https://nextjs.org/docs/app/api-reference/functions/cookies) ·
> [Linking and Navigating](https://nextjs.org/docs/app/getting-started/linking-and-navigating). Full
> list in [§24](24-references.md).

[← Contents](index.md)

_Chapter 11 · Part B: Contain the Unknown_

# Suspense & Streaming

_Loading is not a component concern. It's a structural one. Suspense moves "what shows while the
page waits" out of components and into the tree, where the framework can stream around it. This
chapter covers how suspension works, what triggers it, and the loading-state doctrine that follows
from it._

## <a id="mechanism"></a>11.1 How Suspense actually works

A [`<Suspense>`](https://react.dev/reference/react/Suspense) boundary is a declaration about the
tree: _"everything below this point may not be ready yet; here is what to show in its place."_ When
a component inside the boundary **suspends** (it's waiting on something asynchronous), React walks
_up_ the tree to the nearest boundary, renders its `fallback` there, and, when the wait resolves,
swaps the real content into the exact same slot. The component itself never knows any of this
happened. That's the entire point: the waiting is handled _above_ the component, by structure, not
_inside_ it, by state.

```mermaid
flowchart LR
  F0("t₀: shell paints<br/>header known · container reserves space · ⏳ fallback"):::amberdash
  F0 --> F1("t₁: data resolves<br/>content chunk streams down the wire · header untouched"):::blue
  F1 --> F2("t₂: swap in place<br/>real content in the same slot · zero layout shift"):::green
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The lifecycle of one suspended region. The boundary lives inside a known container that reserves
> space, so the fallback → content swap moves nothing around it; this is the mechanical link between
> Suspense and content shifting.

### <a id="under-the-hood"></a>Under the hood: rendering is speculative, committing is atomic

It's worth slowing down on what "suspends" mechanically means, because the mental model most of
React's guarantees hang on lives here. During render, a component that isn't ready **throws**:
historically a promise, today the thenable protocol behind
[`use()`](https://react.dev/reference/react/use) and the framework's data APIs. React catches it at
the nearest boundary. And here is the part that matters: that render was **an attempt, not a
commitment**. The suspended component was never mounted. No DOM was created for it, none of its
effects ran, no lifecycle happened, nothing it might have rendered reaches the screen. React
discards the attempt, commits the boundary's fallback instead, and when the thenable resolves,
**re-renders the subtree from scratch**. If the retry completes, the finished result is swapped in
whole. **`React`** **`Critical`**

That is the two-phase design underneath all of it: **rendering** is speculative work in memory
(interruptible, discardable, retryable), while **committing** is atomic (all or nothing, and the
only step that touches the DOM or fires effects). "Mounted" means _committed_, not rendered. This is
why a component can never observe its own suspension, why no effect ever fires for an attempt that
suspended, and why the user never sees a half-finished tree: half-finished trees exist only in
memory, and memory is cheap to throw away.

The React team's own explanation of this, from the talk that introduced Suspense, is **version
control**. The UI on screen is `main`: committed, stable, interactive. When React renders the next
UI, it works on a _branch_: if something suspends, the branch simply stays unmerged while the data
loads, and `main` is untouched. When the branch finally completes, it merges: one atomic commit,
never a half-finished merge. And note which git operation maps to which React phase: the _branch
work_ is rendering (speculative, in memory, free to take as long as the data takes), and the _merge_
is the commit. Because the commit is flat, the new UI appears all at once: not a header, then rows,
then a footer trickling onto the screen, but one instantaneous swap of finished work.

```mermaid
flowchart LR
  subgraph VC["Suspense as version control"]
    direction LR
    v1("the committed UI, on screen<br/>analog: the main branch"):::green
    v1 --> v2("the next UI renders in memory, suspends<br/>analog: a work branch forks"):::amberdash
    v2 --> v3("the current UI keeps working<br/>analog: main keeps moving"):::green
    v3 --> v4("the render completes in memory<br/>analog: HEAD at the finished branch"):::blue
    v4 --> v5("commit: it all appears at once<br/>analog: merge, history is flat"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style VC fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
```

> The analogy is the React team's own, from the talk that introduced Suspense:
> [Beyond React 16 (JSConf Iceland, 2018)](https://www.youtube.com/watch?v=nLF0n9SACd4&t=1740s), a
> little after the 29-minute mark, and it repays watching in full. Committed UI is `main`; a render
> attempt is an unmerged branch that can wait on data without touching the screen; resolution is two
> distinct moments: first the branch _completes_ (a finished tree exists in memory, and HEAD points
> at what the screen should become), then the merge flattens it into `main` in one atomic commit.
> One footnote the analogy needs: when there is no old screen worth keeping (a first load), the
> boundary commits its _fallback_ to `main` while the branch works, which is the streaming story of
> [§11.2](#streaming); on navigations, transitions ([§11.7](#transitions)) are what keep the old
> `main` checked out instead.

### <a id="triggers"></a>What triggers a Suspense boundary

These are framework mechanics, worth knowing precisely: **`Critical`**

- **An async server component awaiting** inside the boundary: the canonical App Router case. The
  server streams the fallback, keeps working, and streams the content when the await resolves.

  ```tsx
  {
    /* The await inside ReportRows suspends this boundary. */
  }
  <Suspense fallback={<RowsSkeleton />}>
    <ReportRows programId={id} />
  </Suspense>;

  async function ReportRows({ programId }) {
    const rows = await getRows(programId);
    return <TableBody rows={rows} />;
  }
  ```

- **`use(promise)`** in a client component: React 19's way to read a promise (often one passed down
  from a server component) with Suspense semantics.

  ```tsx
  'use client';
  function Comments({ commentsPromise }) {
    /* Suspends until the promise (started on the server) resolves. */
    const comments = use(commentsPromise);
    return <CommentList comments={comments} />;
  }
  ```

- **Suspense-enabled data hooks**: SWR with `suspense: true`, React Query's `useSuspenseQuery`.

  ```tsx
  'use client';
  function ProgramStats({ programId }) {
    /* No isLoading flag: the hook suspends, the boundary shows the fallback. */
    const { data } = useSWR(['stats', programId], fetcher, { suspense: true });
    return <StatsRow stats={data} />;
  }
  ```

- **`lazy()` components** and dynamic imports while their code loads ([§7](07-first-render-js.md)).

  ```tsx
  const EnrollmentChart = dynamic(() => import('./EnrollmentChart'));

  {
    /* While the chunk downloads, the boundary shows the fallback. */
  }
  <Suspense fallback={<ChartSkeleton />}>
    <EnrollmentChart />
  </Suspense>;
  ```

- **`useSearchParams()`** in a client component requires a boundary above it during prerendering: a
  mandatory, mechanical case with its own dedicated pattern in
  [§5.6](05-client-server-boundaries.md#searchparams-boundary).

  ```tsx
  'use client';
  function SearchInputInner() {
    /* Must render under a Suspense boundary; §5.6 bakes it into the component. */
    const params = useSearchParams();
    // …
  }
  ```

> **Suspense is not a server-only feature**
>
> Notice that three of those five triggers fire in the browser. It is a common blind spot to think
> of Suspense as a server-rendering mechanism: a client component that reads a promise with `use()`,
> a Suspense-enabled data hook, or a `lazy()` chunk all suspend and reveal through the same
> boundary. The boundary doesn't care which side of the network its child runs on; it cares only
> that the child is waiting. So the whole doctrine of this chapter, that the boundary owns the
> loading state and the component never rolls its own, applies to genuinely-client subtrees exactly
> as it does to server data.

Just as important is what does _not_ trigger suspension: **a fetch inside `useEffect` is invisible
to React.** Nothing suspends, no boundary activates, no streaming happens; the framework doesn't
even know the component is waiting. Most hand-rolled `isLoading` flags exist because the fetching
pattern opted out of the mechanism that would have made them unnecessary.

> **Boundaries don't re-trigger on updates**
>
> A boundary that has already revealed content will **not** revert to its fallback when an update
> inside it suspends during a _transition_: router navigations and `startTransition` updates keep
> the existing content visible while the new content prepares.
> [React 19.2](https://react.dev/blog/2025/10/01/react-19-2) further batches how server-streamed
> boundaries reveal. The fallback is a _first-render_ device; everything after first render should
> follow the stale-content rules in [§11.4](#skeletons).

## <a id="streaming"></a>11.2 Streaming: Suspense on the server

Without Suspense, server rendering is all-or-nothing: the response can't start until every fetch on
the page finishes, so the slowest request sets the time-to-first-byte for the entire page. With
Suspense boundaries, the server streams the page in order of readiness: the shell (layout,
containers, everything known) goes out immediately, and each suspended region follows as its data
resolves, injected into its reserved slot without re-rendering anything around it. (Making the waits
themselves small and parallel, rather than just
[streaming](https://nextjs.org/docs/app/guides/streaming) around them, is
[§14](14-blocking-requests.md)'s subject.)

```mermaid
flowchart LR
  subgraph BK["Blocking SSR"]
    direction LR
    BA("fetch program (fast)"):::amber
    BB("fetch report rows (slow)"):::amber
    BA --> BR("render all"):::blue
    BB --> BR
    BR --> BP("send: the whole page at once<br/>TTFB and FCP both wait on the slowest fetch"):::red
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style BK fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart LR
  subgraph ST["Streaming SSR"]
    direction LR
    SA("send: shell + fallbacks<br/>first paint too, but only the known: TTFB + FCP immediate"):::green
    SA --> SB("fetch program resolves<br/>header rendered on the server"):::blue
    SB --> SC("chunk streams: header swaps in<br/>rows skeleton still visible"):::bluesub
    SC --> SD("fetch rows resolves: table rendered,<br/>streamed, swapped into its slot"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style ST fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef bluesub fill:#d8e8fc,stroke:#0070f3,color:#23507f
```

> Recreated from the Next.js docs' streaming illustration: same fetches, same durations. Both lanes
> have a "first paint"; the difference is what it contains and when it happens. Blocking SSR paints
> once, the whole page, after the slowest fetch (TTFB and FCP both land at the far right). Streaming
> paints the shell and fallbacks immediately (TTFB and FCP at the far left), then each region
> follows the same pipeline: rendered on the server when its fetch resolves, streamed to the browser
> as a chunk, and swapped into its reserved slot, the fast header first (with the rows skeleton
> still showing), the slow table when it's ready. TTI is deliberately not marked: it depends on
> hydration, and [§4.3](04-ssr.md#tti) explains why it stopped being a useful milestone.

Two placement rules follow: **`Next.js`** **`Critical`**

- **[`loading.tsx`](https://nextjs.org/docs/app/api-reference/file-conventions/loading) is a
  route-level Suspense boundary** the framework wires up for you: it wraps the page, shows instantly
  on navigation, and is even _prefetched_ along with the route so the fallback can appear before the
  server responds at all. Use it for the route transition, but treat it as the coarsest tool: a
  whole-page skeleton is exactly the page-level skeleton to avoid ([§11.4](#skeletons)). Prefer a
  `loading.tsx` that renders the page's known scaffold, with granular boundaries inside the page
  doing the real work.
- **Granular boundaries around each data-dependent region**: one per self-fetching component
  ([§15.3](15-minimize-the-wires.md#streaming)), placed inside the known container
  ([§10](10-containers-content-shifting.md)). This is also what Partial Prerendering builds on: with
  [`cacheComponents`](https://nextjs.org/docs/app/api-reference/config/next-config-js/cacheComponents),
  everything outside your Suspense boundaries becomes the static shell served instantly, and the
  boundaries define exactly where dynamic content streams in.

It helps to see what these files literally _are_. You never write the wrappers; Next.js assembles
them around your page from the files' presence alone:

```mermaid
flowchart TB
  subgraph L["Layout: the known scaffold (§10)"]
    subgraph E["ErrorBoundary · error.tsx"]
      subgraph S["Suspense · loading.tsx"]
        PG("Page: your content,<br/>aware of neither"):::green
      end
    end
  end
  style L fill:#eaf3fe,stroke:#0070f3,color:#0757ba,rx:8px,ry:8px
  style E fill:#fdecea,stroke:#d93025,color:#b3261e,rx:8px,ry:8px
  style S fill:#fdf3e3,stroke:#b45309,color:#8a5a00,rx:8px,ry:8px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> loading.tsx and [error.tsx](https://nextjs.org/docs/app/api-reference/file-conventions/error) are
> sugar for boundaries Next.js wraps around your page (pattern from the Next.js docs). In
> contain-the-unknown terms: the Layout is the known scaffold and never unmounts; Suspense contains
> the waiting; the ErrorBoundary contains the failing; and the page itself knows about none of it.

### <a id="wire"></a>What actually travels down the wire

Two streams cooperate during an initial load, and knowing them makes the rest of this section
mechanical rather than magical. The **HTML stream** carries the page the user sees: the **static
shell** (layouts, navigation, containers, every Suspense fallback) goes out in the first chunk, and
as each suspended server component resolves, React streams its finished HTML in a hidden node along
with a tiny inline script that **swaps it into the fallback's slot immediately**, before the page's
JavaScript bundle has loaded and without waiting for hydration. Alongside it rides the **component
payload** ([§4.5](04-ssr.md#routing)'s RSC payload), the serialized tree React later hydrates from;
on client-side navigations, _only_ the payload travels, no HTML at all. One practical consequence is
worth having seen once: in DevTools, a streaming page shows an early time-to-first-byte followed by
a long content-download phase, and the raw response is literally the shell, then `<div hidden>`
chunks arriving one boundary at a time. If a page you expected to stream arrives as one late lump
instead, suspect the pipes: reverse proxies (nginx buffers by default), CDNs, serverless platforms
without response streaming, and even compression layers can buffer the chunks back into a single
delayed response.

```mermaid
flowchart LR
  c0("chunk 0 · static shell<br/>layout, nav, every fallback<br/>first paint; CSS/JS discovery starts"):::green
  c0 -->|"concurrent, any order"| c1("chunk · the header resolves<br/>hidden HTML + inline script swaps the fallback"):::blue
  c0 -->|"concurrent, any order"| c2("chunk · the table resolves<br/>whichever data finishes first arrives first"):::blue
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
```

> One response, arriving in pieces. The first chunk is the whole static shell, which is why TTFB and
> FCP stop depending on data; every later chunk is a resolved boundary's HTML plus the inline script
> that swaps it into place, no bundle or hydration required. The boundaries resolve concurrently and
> arrive in whatever order their data finishes. Alongside the HTML, each chunk also carries the RSC
> payload React hydrates from, and on a client-side navigation only that payload travels, with no
> HTML at all.

### <a id="pass-promises"></a>Keep the shell static: pass promises, not awaits

The size of that instantly-sent shell is decided by one habit. **`Next.js`** **`Critical`** Every
request-time access (`params`, `searchParams`, `cookies()`, `headers()`, a data fetch) that you
`await` at the top of a layout or page makes _everything below that point_ dynamic: it all leaves
the shell and waits with you. The fix is the same push-down instinct as
[§5.3](05-client-server-boundaries.md#push-down), applied to awaits: **start the work where it's
convenient, but resolve it only inside the boundary that needs it**. These APIs return promises
precisely so the promise can travel.

**app/(program)/layout.tsx - start the work, don't await it** ✓

```tsx
import { cookies } from 'next/headers';

export default function ProgramLayout({ children }: { children: ReactNode }) {
  /* Not awaited: the layout, nav, and children all stay in the static
     shell. Only UserMenu suspends, inside its own boundary. */
  const cookieStore = cookies();
  return (
    <div className='frame'>
      <Nav>
        <Suspense fallback={<UserMenuSkeleton />}>
          <UserMenu cookiePromise={cookieStore} />
        </Suspense>
      </Nav>
      {children}
    </div>
  );
}
```

> One `await cookies()` at the top of this layout would have pulled the entire route, children
> included, out of the static shell. Passing the promise down confines the dynamic access to the one
> component that genuinely needs it; the frame prerenders and ships instantly.

**app/programs/[programId]/page.tsx - unwrap the promise inline, inside the boundary** ✓

```tsx
export default function ProgramPage({ params }: { params: Promise<{ programId: string }> }) {
  return (
    <>
      <ProgramHero />
      <Suspense fallback={<StatsSkeleton />}>
        {params.then(({ programId }) => (
          <ProgramStats programId={programId} />
        ))}
      </Suspense>
    </>
  );
}
```

> The page never awaits `params`, so the hero paints in the shell; the inline `.then()` defers the
> access to inside the boundary while keeping `ProgramStats` simple: it receives a plain string, not
> a promise.

### <a id="promises-as-props"></a>Streaming across the boundary: promises as props

The same trick crosses into client components. A server component can **start** a fetch and hand the
unresolved promise to a client component as a prop; the promise can pass through as many layers as
needed, and only the component that finally reads it with `use()` ([§23](23-new-primitives.md))
needs a Suspense boundary above it. This is the right shape when the _rendering_ genuinely needs the
client (a chart library, a canvas) but the _data_ has no business being fetched from the browser:

**app/reports/page.tsx - the fetch starts on the server; the client only reads it** ✓

```tsx
export default function ReportsPage() {
  /* Started during server render, not awaited: the page doesn't block. */
  const statsPromise = getStats();
  return (
    <Suspense fallback={<ChartSkeleton />}>
      <StatsChart dataPromise={statsPromise} />
    </Suspense>
  );
}
```

**StatsChart.tsx - a client leaf that suspends on a server-started fetch** ✓

```tsx
'use client';
import { use } from 'react';

export function StatsChart({ dataPromise }: { dataPromise: Promise<Stats> }) {
  const stats = use(dataPromise);
  return <Chart data={stats} />;
}
```

> The fallback ships with the shell; when the server-side fetch resolves, the finished result
> streams in and the chart hydrates with its data already present. No client fetch, no client
> loading state, no waterfall. When several components across a subtree need the same promise, hand
> it to a context provider once and let each of them `use()` it from context.

### <a id="progressive-reveal"></a>Progressive reveal with nested boundaries

Sibling boundaries resolve independently; **nested** boundaries resolve in layers, and that ordering
is a design tool. Put the reviews boundary _inside_ the product-details boundary and the page
reveals itself outside-in: details first, reviews after, never reviews-before-details no matter
which fetch wins the race. Use nesting when one region's content is meaningless without another's (a
comments list before the post it belongs to reads as broken); use siblings
([§14](14-blocking-requests.md)) everywhere else, so independent regions never wait on each other.

**nesting as an ordering tool - details always reveal before notes** ✓

```tsx
<Suspense fallback={<DetailsSkeleton />}>
  <ProgramDetails programId={programId} />
  {/* Nested: this boundary isn't even visible until details resolve. */}
  <Suspense fallback={<NotesSkeleton />}>
    <ProgramNotes programId={programId} />
  </Suspense>
</Suspense>
```

> If the notes resolve first, they wait: the outer boundary holds both until the details are in,
> then the inner boundary takes over for the notes alone. The reveal order is guaranteed by
> structure, not by racing fetches.

### <a id="http-contract"></a>The HTTP contract: the status code ships with the first chunk

Streaming has one hard constraint worth internalizing. **`Next.js`** **`Very important`** The moment
the first chunk is sent, the response's status code and headers are committed: the server said
`200 OK` and cannot take it back. A `notFound()` that fires mid-stream can't become a real 404 (Next
injects a `noindex` meta tag into the stream instead), and a `redirect()` mid-stream degrades to a
client-side redirect rather than an HTTP one. The practical rule: anything that should produce a
_real_ status code (a 404 for a record that doesn't exist, an auth redirect) belongs **before the
first boundary**, as a fast check ahead of the slow work:

**app/programs/[programId]/page.tsx - real 404s happen before the stream starts** ✓

```tsx
export default async function ProgramPage({ params }: Props) {
  const { programId } = await params;

  /* A fast existence check, before any Suspense boundary: this can
     still be a real HTTP 404. */
  if (!(await programExists(programId))) notFound();

  return (
    <Suspense fallback={<ProgramSkeleton />}>
      <ProgramContent programId={programId} />
    </Suspense>
  );
}
```

> The cheap question (does this exist?) is answered before streaming begins, so crawlers and caches
> see an honest status code; the expensive question (what's in it?) streams behind the boundary.
> Errors thrown _after_ streaming starts are still contained: the nearest `error.tsx` renders in
> place of the failed region and the rest of the page stands.

### <a id="streaming-vitals"></a>Streaming and the vitals

The vitals story rounds this out, because boundary placement moves real numbers. TTFB and FCP
decouple from data (the [lane diagram above](#streaming)); CLS is
[§10](10-containers-content-shifting.md)'s territory (fallback and content share one honest
footprint). Two more deserve a sentence each. **LCP:** if the page's largest element (a hero, the
main heading) sits inside a Suspense boundary, it cannot paint until that boundary resolves; keep
LCP elements in the shell, above the boundaries, and preload LCP images so the browser starts
fetching them from the first chunk. **INP:** each boundary is also a _hydration unit_. React
hydrates streamed regions independently and prioritizes whatever the user is touching, so granular
boundaries break hydration into small tasks that keep the main thread responsive, where a
boundary-less page hydrates as one long blocking pass. And the shell's first chunk carries the
page's `<link>` and `<script>` tags, so CSS, fonts, and JS start downloading during server think
time instead of after it: streaming buys back the network idle that blocking rendering wastes.

**the LCP element lives in the shell, above the boundaries** ✓

```tsx
<main>
  {/* Preloaded from the first chunk; painted with the shell. */}
  <Image src={hero} preload alt='Program cover' />
  <h1>Program overview</h1>

  {/* Only the data-dependent region streams. */}
  <Suspense fallback={<StatsSkeleton />}>
    <ProgramStats programId={programId} />
  </Suspense>
</main>
```

> The hero image and heading are the page's largest paint, so they sit in the shell where the first
> chunk delivers them; `preload` puts a `<link rel="preload">` in the head so the browser starts
> fetching the image before its tag even streams by. Wrap the same hero in the stats' boundary and
> LCP would inherit the stats query's latency for no reason.

### <a id="fallback-trade"></a>Every boundary is a decision: an unblocked paint, for a fallback

A Suspense boundary is not free structure; it is a trade, and it helps to name both sides of it.

1. **What you buy:** the page stops waiting for that region's data. The server ships the shell the
   moment it is ready, the browser paints it, and the slow region streams into its slot later;
   without the boundary, that one fetch holds the entire response hostage (the
   [first diagram above](#streaming)).
2. **What you pay:** something must now occupy that region's space in the meantime. A boundary
   forces a fallback into existence, and the fallback is real UI: it has to reserve honest
   dimensions ([§10](10-containers-content-shifting.md)), look intentional next to finished content,
   and hand off to the real thing in a seamless swap.

That makes "should this suspend?" a per-region judgment call, not a rule you can apply mechanically.
Most of the time the answer is yes: suspend and stream, because one slow fetch must not set the
time-to-first-paint for content that was ready. But the trade tilts the other way when a good
fallback cannot be authored. If the region's height is genuinely unknowable in advance, the swap
will shift content no matter how careful the skeleton is; if the data resolves in a handful of
milliseconds, the fallback is a flash of noise that was never worth painting. In those cases it is
legitimate to let the server block on the fetch, provided the wait is kept small and parallel
([§14](14-blocking-requests.md)).

> **The two questions to ask per region**
>
> First: is this data slow enough, often enough, that the rest of the page should not wait for it?
> If no, block and render it finished. If yes: can I draw a fallback that reserves this region's
> true shape? If yes, suspend. If no, fix the container until the answer is yes
> ([§10](10-containers-content-shifting.md)); shipping the shift is not one of the options.

## <a id="no-own-loading"></a>11.3 Components must not define their own loading states

**`React`** **`Critical`** A component that owns its own loading indicator, whether that's a
spinner, a skeleton, or any other placeholder, has made three decisions it has no business making:
_that_ it is worth waiting for (its parent's composition decides that), _where_ the waiting UI
appears (the boundary above decides that), and _what the rest of the page does meanwhile_ (it can't
know). The costs show up immediately:

- **Loading becomes un-composable.** Compose three self-spinning components and you get three
  spinners resolving at different moments: spinner cascades, each swap shifting layout. With
  boundaries, the composing parent decides: one boundary around all three, or one each, without
  touching any of them.
- **The loading UI is welded to the data mechanism.** Move the fetch from client to server, add a
  cache, wrap it in a transition, and the hand-rolled `isLoading` plumbing has to be rewritten every
  time. A fallback on a boundary survives all of those changes.
- **It's invisible to the framework.** Streaming, PPR, and transition semantics all operate on
  boundaries. A component-owned spinner opts out of every one of them.

**✕ Component owns its loading state**

**`ProgramStats.tsx`** ✕

```tsx
'use client';
export function ProgramStats({ programId }) {
  const { data, isLoading } = useProgram(programId);

  /* This component just decided that the page
     shows a spinner here. Nobody composing it
     gets a say. */
  if (isLoading) return <Spinner />;
  return <StatsRow stats={data.stats} />;
}
```

**✓ Boundary owns it: component just renders**

**`ProgramStats.tsx`** ✓

```tsx
export async function ProgramStats({ programId }) {
  const program = await getProgram(programId);
  return <StatsRow stats={program.stats} />;
}
```

**page.tsx - the composer decides** ✓

```tsx
<StatsContainer>
  <Suspense fallback={<StatsSkeleton />}>
    <ProgramStats programId={id} />
  </Suspense>
</StatsContainer>
```

## <a id="skeletons"></a>11.4 Skeletons: scoped, colocated, structural

The container doctrine is [§10](10-containers-content-shifting.md)'s subject: containers known and
immediate, fallback and content swapped inside them, one shared footprint, and neither occupant
bringing its own chrome. All of it applies verbatim to fallbacks: **the fallback is simply the
container's first occupant.** **`React`** **`Critical`** What belongs to this chapter is the
fallback itself, the skeleton:

- **Scope skeletons per server component (or per client component when needed), never per page.**
  **`Very important`** A page-level skeleton is a second, shadow implementation of the entire page
  layout. It drifts the moment anyone changes the real page, and nobody remembers to update it; the
  maintainability cost compounds with every route. A per-component skeleton is small, sits next to
  the component it mirrors (`StatsRow.tsx` / `StatsSkeleton.tsx`), and changes in the same PR when
  the component changes.
- **Keep skeletons structural, not photorealistic.** They exist to hold reserved space and signal
  "coming": a few bars matching the content's rough geometry. The more detailed the skeleton, the
  faster it drifts.
- **Skeletons appear exactly once per region: on first load.** Never on refetch; that's the next
  section.
- **A skeleton stands in for the unknown, and only the unknown.** **`Critical`** If a region
  contains anything knowable on first render (form inputs, buttons, headings, filter controls:
  everything that does not depend on the data), that content belongs on screen from the first paint,
  not buried under a region-wide skeleton along with the parts that genuinely wait. A search input
  the user could already be typing into, hidden behind gray bars, is known content held hostage by
  unknown content: the same fusion mistake as [§8.2](08-bundle-size-code-splitting.md#wholesale),
  drawn in fallback form. Draw the boundary tightly around the data; everything outside it renders
  real and interactive immediately. (This is one of [§21](21-signs-doing-it-wrong.md)'s signs.)

### <a id="skeletons-example"></a>Worked example: known chrome held hostage by a closed dialog's data

Here is the shape where that last rule gets violated most often: a panel with a heading, an action
button, and a data-backed list, where the button opens a dialog (adding, inviting, connecting
something) whose dropdown needs its own lookup. The tempting arrangement wraps one boundary around
the whole panel and fetches everything the panel might ever need in one place:

**✕ One boundary over the whole panel**

**`MembersSection.tsx`** ✕

```tsx
import { Suspense } from 'react';
import { MembersLoader } from './MembersLoader';
import { MembersSkeleton } from './MembersSkeleton';

export function MembersSection({ programId }) {
  /* One boundary over the whole panel: the
     fallback covers everything below it, even
     the parts that never needed data. */
  return (
    <Suspense fallback={<MembersSkeleton />}>
      <MembersLoader programId={programId} />
    </Suspense>
  );
}
```

**✕ Two fetches, one gate**

**`MembersLoader.tsx`** ✕

```tsx
import { getMembers, getInvitablePeople } from '@/server/members';
import { MembersPanel } from './MembersPanel';

export async function MembersLoader({ programId }) {
  /* The rows need members on first paint; the
     invitable people are for a dialog nobody
     has opened. The slower fetch paces both. */
  const [members, invitable] = await Promise.all([
    getMembers(programId),
    getInvitablePeople(programId),
  ]);

  return <MembersPanel members={members} invitable={invitable} />;
}
```

**`MembersPanel.tsx`** ✕

```tsx
'use client';
import { useState } from 'react';

export function MembersPanel({ members, invitable }: MembersPanelProps) {
  const [open, setOpen] = useState(false);

  /* The heading and the invite button depend on nothing, yet they live
     below the loader, so the skeleton covers them too. */
  return (
    <section>
      <header>
        <h3>Members</h3>
        <Button onClick={() => setOpen(true)}>Invite member</Button>
      </header>
      <MemberList members={members} />
      {open && <InviteMemberDialog people={invitable} onClose={() => setOpen(false)} />}
    </section>
  );
}
```

> Three separate mistakes share this tree. The heading and button are known content held behind the
> fallback. The dialog's dropdown data gates the first paint of a dialog that is not open. And the
> `Promise.all` fuses two fetches with different lifetimes, so the slower one paces the section.
> None of this is a data problem; it is component architecture: what is static and what waits were
> never separated.

### <a id="skeletons-example-fix"></a>The fix: separate the known, and re-home the dialog's data

For the dialog's data there are exactly two good options, and both take it off the first paint's
critical path. Either the dialog **fetches its own data client-side when it opens** (a key-based
fetch that fires on mount, [§16.3](16-dedupe-caching.md#client)), or the server **starts the fetch
without awaiting it and passes the promise down**, letting the dialog resolve it with `use()` once
it is open ([§11.2](#pass-promises)). The rest of the fix is structural, and it is the same
separation this guide keeps returning to: decide **which parts of the component are known and which
genuinely wait**, and give each its own home. The section owns the chrome and renders it
immediately; a small server child owns the one await the rows actually need; and the dialog lives in
the button that opens it ([§5.7](05-client-server-boundaries.md#self-contained)). Here is the
rewrite, using the promise; the fetch-on-open variant follows it:

**`MembersSection.tsx`** ✓

```tsx
import { Suspense } from 'react';
import { getInvitablePeople } from '@/server/members';
import { InviteMemberButton } from './InviteMemberButton';
import { MemberRows } from './MemberRows';
import { MemberRowsSkeleton } from './MemberRowsSkeleton';

export function MembersSection({ programId }: MembersSectionProps) {
  /* Start the dialog's fetch WITHOUT awaiting it. The promise streams to
     the client as a prop; nothing on this page waits for it. */
  const invitablePromise = getInvitablePeople(programId);

  /* The chrome is known, so it paints immediately. The boundary wraps
     only the rows: the one region that depends on data. */
  return (
    <section>
      <header>
        <h3>Members</h3>
        <InviteMemberButton peoplePromise={invitablePromise} />
      </header>
      <Suspense fallback={<MemberRowsSkeleton />}>
        <MemberRows programId={programId} />
      </Suspense>
    </section>
  );
}
```

**`MemberRows.tsx`** ✓

```tsx
import { getMembers } from '@/server/members';
import { MemberList } from './MemberList';

export async function MemberRows({ programId }: MemberRowsProps) {
  /* Awaits only what the rows themselves need. */
  const members = await getMembers(programId);
  return <MemberList members={members} />;
}
```

**`InviteMemberButton.tsx`** ✓

```tsx
'use client';
import { useState } from 'react';
import dynamic from 'next/dynamic';

/* The dialog's chunk loads on demand, when it first opens. */
const InviteMemberDialog = dynamic(() =>
  import('./InviteMemberDialog').then(m => m.InviteMemberDialog),
);

export function InviteMemberButton({ peoplePromise }: InviteMemberButtonProps) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <Button onClick={() => setOpen(true)}>Invite member</Button>
      {open && <InviteMemberDialog peoplePromise={peoplePromise} onClose={() => setOpen(false)} />}
    </>
  );
}
```

**✓ The frame: known, opens instantly**

**`InviteMemberDialog.tsx`** ✓

```tsx
'use client';
import { Suspense } from 'react';

export function InviteMemberDialog({ peoplePromise, onClose }) {
  /* The frame, title, and close affordance
     are known: the dialog opens the instant
     the user clicks. Only the interior waits,
     behind its own boundary. */
  return (
    <Dialog title='Invite member' onClose={onClose}>
      <Suspense fallback={<InviteRowsSkeleton />}>
        <InviteMemberDialogContent peoplePromise={peoplePromise} />
      </Suspense>
    </Dialog>
  );
}
```

**✓ The content: the only part that waits**

**`InviteMemberDialogContent.tsx`** ✓

```tsx
'use client';
import { use } from 'react';

export function InviteMemberDialogContent({ peoplePromise }) {
  /* Resolves the promise the server started.
     If it settled while the dialog was
     closed, this never suspends at all. */
  const people = use(peoplePromise);

  /* The picker of invitable people, the
     form, and the submit action render here
     as usual. */
  return <DialogContent>{/* … */}</DialogContent>;
}
```

> Known and unknown stay separated at every level of the tree, all the way into the dialog: the
> frame paints on click, the interior shows row skeletons only until the promise
> ([§11.2](#pass-promises)) settles, and opening late costs nothing because it settled in the
> background.

The promise-as-prop version warms the data ahead of need, which is the right call when opening the
dialog is likely and the lookup is cheap. When it is rare or expensive, go one step further: don't
fetch until the dialog exists. A client-side key-based fetch inside the dialog
([§16.3](16-dedupe-caching.md#client)) fires on first open, caches for the next one, and the server
never runs the lookup for visits that never open the dialog:

**InviteMemberDialog.tsx (fetch-on-open variant)** ✓

```tsx
'use client';
import useSWR from 'swr';

export function InviteMemberDialog({ programId, onClose }: InviteMemberDialogProps) {
  /* No lookup happens until the dialog mounts, and it mounts on open.
     The key caches the result for the next open. */
  const { data: people, isLoading } = useSWR(['invitable-people', programId], () =>
    fetchInvitablePeople(programId),
  );

  return <Dialog onClose={onClose}>{/* … */}</Dialog>;
}
```

Either way, the section's first paint carries the real heading, a working invite button, and one
tightly-scoped skeleton where the rows will land. The skeleton stands in for the unknown, and _only_
the unknown; everything else was known all along, and now it shows up that way. The conceptual
version of this rule, and what the misplaced await costs on the server, is
[§14.5](14-blocking-requests.md#no-bystanders); the encapsulation pattern that lets a dialog carry
its own state, data, and mutation is [§15.6](15-minimize-the-wires.md#dialogs).

```mermaid
flowchart TD
  gm("getMembers()"):::amber
  gi("getInvitablePeople()"):::amber
  pa("await Promise.all([…])"):::amberline
  subgraph SB["Suspense: whole panel"]
    hd("Heading (known)"):::skel
    bt("Invite button (known)"):::skel
    rw("Member rows (waiting)"):::skel
  end
  gm --> pa
  gi --> pa
  pa --> SB
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef amberline fill:#ffffff,stroke:#b45309,color:#8a5a00
  classDef skel fill:#f0f0f0,stroke:#c9c9c9,color:#737373
  style SB fill:#ffffff,stroke:#b45309,stroke-dasharray:4 3,rx:8px,ry:8px
  linkStyle default stroke:#737373,stroke-width:1.5px
```

```mermaid
flowchart TD
  hd2("Heading"):::blue
  bt2("Invite button"):::blue
  gm2("getMembers()"):::amber
  gi2("getInvitablePeople()"):::amber
  subgraph SR["Suspense: rows"]
    rw2("Member rows"):::skel
  end
  dg("Dialog (on open)"):::teal
  bt2 --- dg
  gm2 --> SR
  gi2 -. "unawaited promise, resolved on open" .-> dg
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef skel fill:#f0f0f0,stroke:#c9c9c9,color:#737373
  classDef teal fill:#e0f5f9,stroke:#0891b2,color:#0e7490
  style SR fill:#ffffff,stroke:#b45309,stroke-dasharray:4 3,rx:8px,ry:8px
  linkStyle default stroke:#737373,stroke-width:1.5px
```

> The blocking relationships, both ways. Left: two fetches with different lifetimes meet in one
> `Promise.all`, and one panel-wide boundary suspends everything beneath it, so the known heading
> and button render as skeleton alongside the rows that genuinely wait. Right: the chrome renders at
> first paint with no gate at all; `getMembers()` gates exactly one region (the rows); and
> `getInvitablePeople()` gates nothing on screen: it rides an unawaited promise that only the
> dialog's interior resolves, when it opens. See [the rewrite above](#skeletons-example-fix).

## <a id="refetch"></a>11.5 Refetches show stale content, never fallbacks

**`React`** **`Critical`** A skeleton answers the question "what goes here?", a question that's only
ever open _once_. On a refetch, the answer is already on screen. Replacing real content with a
skeleton destroys information the user was looking at, resets their scroll and reading position, and
shifts layout twice for zero benefit. The rule, in stale-while-revalidate terms: **existing content
is never replaced while new content loads; loading is only ever _indicated_, alongside the stale
content.**

```mermaid
flowchart LR
  subgraph FL["First load: the only fallback"]
    direction LR
    A1("⏳ skeleton (unknown)"):::amberdash --> A2("content"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style FL fill:#ffffff,stroke:#e0e0e0,color:#8a5a00,rx:8px,ry:8px
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

```mermaid
flowchart LR
  subgraph AF["Every load after that"]
    direction LR
    B1("stale content: visible, usable<br/>+ subtle indicator (corner spinner, dimmed rows)"):::green
    B1 --> B2("fresh content, swapped when ready<br/>nothing unmounts, nothing shifts"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style AF fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The stale-while-revalidate presentation rule. The fallback answers "what goes here?", asked once.
> Refetch, revalidation, filter change, pagination: stale + indicator, always: loading is a status
> you indicate, not a state you swap to.

The tools, by situation:

- **URL-driven server UI (the default case)**: _transitions_. The App Router performs navigations
  inside `startTransition`, so when a filter changes the URL, the already-revealed table stays on
  screen while the server re-renders with the new `searchParams`; the Suspense boundary does _not_
  revert to its fallback. Wrap the `router.replace()` in your own `useTransition` and `isPending` is
  your indicator. Assembled end to end in [the first example below](#example-url-transition).
- **Client-fetched data**: SWR / React Query already behave this way: `data` keeps its previous
  value while `isValidating`/`isFetching` is true (use `keepPreviousData` when the key changes).
  Bind your indicator to `isValidating`; never gate the content on it.
- **Client-rendered results of a fast-changing value**:
  [`useDeferredValue`](https://react.dev/reference/react/useDeferredValue). When the value drives
  client-side rendering or client-fetched queries (an autocomplete, search-as-you-type against the
  client cache), render against the deferred value; `value !== deferredValue` drives the dimmed
  opacity. Same presentation rule, client-side mechanism. Shown in
  [the second example below](#example-deferred).

### <a id="example-url-transition"></a>Example: URL-driven server UI, kept stale through a transition

The first bullet, the default case, assembled end to end. Notice it's the whole guide in one
example: the URL is the state ([§9](09-server-resolvable-state.md)), the input and the dim-wrapper
are client leaves ([§5](05-client-server-boundaries.md)), the rows are a server component fetching
by `searchParams`, and the fallback appears exactly once:

**app/reports/page.tsx - server: the URL is the input** ✓

```tsx
export default async function Page({ searchParams }) {
  const { q = '' } = await searchParams;
  return (
    // One shared, thin client provider gives the input and the table a single isPending.
    <QueryTransitionProvider>
      {/* This boundary is required because SearchInput reads the URL with
          useSearchParams (§5.6). It is necessary so that: (1) the static shell
          can prerender and stream without knowing the request's search params;
          (2) the client-side-rendering bailout stays scoped to this leaf instead
          of climbing to the nearest ancestor boundary and taking the whole page
          with it; and (3) the build passes under cacheComponents/PPR, which
          requires every request-time read to sit inside a Suspense boundary. */}
      <Suspense fallback={<SearchInputSkeleton />}>
        <SearchInput />
      </Suspense>
      {/* The known container reserves the table's space (§10). */}
      <TableContainer>
        {/* A client shell that dims; the server-rendered rows pass through as children. */}
        <StaleContent>
          {/* The fallback appears exactly once, on first load. */}
          <Suspense fallback={<TableSkeleton />}>
            {/* A server component that fetches based on the query in the URL. */}
            <ReportRows query={q} />
          </Suspense>
        </StaleContent>
      </TableContainer>
    </QueryTransitionProvider>
  );
}
```

**ReportRows.tsx - server: only ever renders finished knowledge** ✓

```tsx
export async function ReportRows({ query }) {
  // The data layer call is cached and deduped (§16).
  const rows = await getReportRows(query);

  /* The await above has finished by the time this renders, so "empty" here can
     only mean finished-and-empty; the unknown case cannot reach this component (§11.6). */
  if (rows.length === 0) return <EmptyState query={query} />;

  return <Rows rows={rows} />;
}
```

**QueryTransition.tsx - client: one transition, shared by the leaves** ✓

```tsx
'use client';
const Ctx = createContext({ isPending: false, update: (fn: () => void) => {} });
export const useQueryTransition = () => use(Ctx);

export function QueryTransitionProvider({ children }) {
  const [isPending, startTransition] = useTransition();
  return <Ctx value={{ isPending, update: startTransition }}>{children}</Ctx>;
}
```

**✓ SearchInput: client leaf, owns the URL**

**`SearchInput.tsx`** ✓

```tsx
'use client';
export function SearchInput() {
  const params = useSearchParams();
  const router = useRouter();
  const { isPending, update } = useQueryTransition();

  /* The change handler is debounced upstream;
     each accepted change rewrites the URL inside
     the shared transition, which keeps the stale
     rows visible. */
  return (
    <Input
      defaultValue={params.get('q') ?? ''}
      isLoading={isPending}
      onValueChange={q =>
        update(() => {
          const next = withParam(params, 'q', q);
          router.replace(`?${next}`);
        })
      }
    />
  );
}
```

**✓ StaleContent: client shell, dims what passes through**

**`StaleContent.tsx`** ✓

```tsx
'use client';
export function StaleContent({ children }) {
  const { isPending } = useQueryTransition();

  /* The children are the server-rendered rows,
     passing through the boundary (§5.4). This
     shell only indicates loading; it never
     replaces them. */
  return <div style={{ opacity: isPending ? 0.6 : 1 }}>{children}</div>;
}
```

The flow on a filter change: the input calls `router.replace()` inside the shared transition → the
server re-renders `ReportRows` with the new query → because it's a transition and the boundary has
already revealed, **the stale rows never leave the screen**; they just dim until the fresh server
render streams in and swaps. The skeleton appeared exactly once, at first load. And note what
`ReportRows` gets for free by being a server component: it only ever runs when the data is
_finished_, so the unknown-vs-empty question ([§11.6](#orthogonal)) collapses: `undefined` can't
reach it, and the empty check is honestly just "finished and empty." One caveat to keep it honest:
don't put a `key` tied to the query on the Suspense boundary: a remounted boundary is "new content"
and _will_ re-show its fallback.

### <a id="example-deferred"></a>Example: client-rendered results of a fast-changing value

The third bullet. Here nothing touches the server or the URL: the data is already on the client, and
the fast-changing value is each keystroke. `useDeferredValue` gives the same stale-content behavior
with a purely client mechanism: the input re-renders instantly with the fresh value, while the
expensive results below are allowed to lag one render behind and dim until they catch up:

**ProgramFilter.tsx - client: search-as-you-type over client data** ✓

```tsx
'use client';
export function ProgramFilter({ programs }) {
  const [query, setQuery] = useState('');

  /* deferredQuery lags behind query while React re-renders the heavy list.
     The input stays instantly responsive; the results are allowed to be one
     keystroke stale. */
  const deferredQuery = useDeferredValue(query);
  const isStale = query !== deferredQuery;

  const matches = useMemo(
    () => programs.filter(p => p.name.toLowerCase().includes(deferredQuery.toLowerCase())),
    [programs, deferredQuery],
  );

  return (
    <>
      <Input value={query} onValueChange={setQuery} />

      {/* Same presentation rule as the server case: stale results stay
          visible and dim; they are never swapped for a spinner. */}
      <div style={{ opacity: isStale ? 0.6 : 1 }}>
        <ProgramList programs={matches} />
      </div>
    </>
  );
}
```

Two mechanisms, one rule. The transition example indicates with `isPending`; this one indicates with
`query !== deferredQuery`. In both, the existing results never leave the screen, and nothing below
the input ever collapses into a spinner. (The middle bullet, client-fetched data, needs no example
of its own: SWR and React Query give you this behavior out of the box; just bind your indicator to
`isValidating` and never gate content on it.)

## <a id="orthogonal"></a>11.6 Loading, data, and empty are three separate questions

The deepest of the loading-state mistakes is structural: the
`if (isLoading) … else if (!data) … else …` chain. It welds three independent questions into one
sequence, and every branch is wrong in some state:

- **"Is a request in flight?"** A _status_, true on first load and on every refetch. It decorates
  the UI (indicator, dimming); it must never decide _which_ UI renders; that's how refetches turn
  into skeletons.
- **"Do we have data?"** A question about _knowledge_: `undefined` means _we don't know yet_ (no
  request has finished). It's answered by the presence of a value, not by the loading flag.
- **"Is the data empty?"** Only askable _after_ we have knowledge: the request finished and returned
  nothing. Empty state visibility has exactly one condition: **finished, and empty.** It has nothing
  to do with loading.

This is also why the data layer must never default missing data to an empty array. **`React`**
**`Critical`** `data ?? []` feels like defensive convenience, but it _erases the distinction between
"unknown" and "known-empty"_; downstream code can no longer tell whether to show a skeleton or an
empty state, and the classic bug appears: an "No results" flash on every first load, before the data
arrives. `undefined` is information. Preserve it end to end, and let the leaf that renders decide.

```mermaid
flowchart LR
  subgraph DF["data defaulted to an empty array"]
    direction LR
    E1("t₀: shows 'No results found'<br/>the request is still in flight"):::red
    E1 -->|"t₁: response, 12 rows"| E2("the rows contradict the empty state<br/>a false flash on every first load"):::red
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style DF fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart LR
  subgraph UD["undefined preserved: unknown stays unknown"]
    direction LR
    G1("t₀: ⏳ skeleton (unknown)"):::amberdash
    G1 -->|"t₁: response, 12 rows"| G2("rows render; an empty state could only<br/>appear after a finished, empty response"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style UD fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The empty-state flash, frame by frame. Same request, same 12 rows; the only difference is whether
> the data layer erased `undefined`. Defaulting to `[]` makes the component answer "is it empty?"
> before "do we know?" has resolved, so every first load flashes a false "No results".

**✕ One chain, three welded questions**

**the classic: every branch misbehaves** ✕

```tsx
const { data = [], isLoading } = useReportRows(q);

/* On every refetch, real content is replaced
   by a skeleton. */
if (isLoading) return <TableSkeleton />;

/* This flashes an empty state before the first
   response arrives, because [] can no longer
   say "not loaded yet". */
if (data.length === 0) return <EmptyState />;

return <Rows rows={data} />;
```

> Defaulting data to [] makes unknown and known-empty identical.

**✓ Three independent decisions**

**status decorates; knowledge decides** ✓

```tsx
const { data, isValidating } = useReportRows(q);
const hasData = data !== undefined;

/* Loading is indicated independently of what
   renders inside; the container shows a subtle
   indicator whenever a refetch is in flight. */
return (
  <TableContainer isRefreshing={isValidating && hasData}>
    {!hasData ? (
      /* Unknown: the request has not
         finished. First load only. */
      <TableSkeleton />
    ) : data.length === 0 ? (
      /* Finished and empty: the only
         condition that shows an empty state. */
      <EmptyState />
    ) : (
      <Rows rows={data} />
    )}
  </TableContainer>
);
```

> The data stays `Row[] | undefined` and is never defaulted.

The full state space, made explicit. Every cell reachable, every cell deliberate:

| Knowledge (`data`)    | Status (request)       | Render                                                                                 |
| --------------------- | ---------------------- | -------------------------------------------------------------------------------------- |
| `undefined` (unknown) | in flight (first load) | Fallback/skeleton, inside the reserved container. **The only skeleton case.**          |
| `undefined` (unknown) | failed                 | Error state via the boundary (`error.tsx` / error boundary), **never an empty state**. |
| `Row[]`, n > 0        | revalidating           | Stale rows + indicator. **Content never unmounts.**                                    |
| `[]` (known-empty)    | finished               | Empty state. **The _only_ condition that shows it: finished and empty.**               |
| `[]` (known-empty)    | revalidating           | Empty state + indicator: an empty result being refreshed is **still known-empty**.     |
| `Row[]`, n > 0        | idle                   | Rows. **The happy path.**                                                              |

### <a id="one-skeleton"></a>One container, one skeleton, ever

The table reads row by row; watched as one container over its lifetime, it collapses to a single
rule: **the skeleton appears exactly once, on first load, while the answer is unknown.** The moment
the first response lands, the container has something honest to show forever after: rows if there
are rows, a real empty state if there are none. Every fetch from then on (revalidation, filter
change, a mutation's refresh) _decorates_ that content instead of replacing it: same UI, dimmed or
badged while the request is in flight. And the treatment does not depend on what the content is. A
known-empty list being refreshed keeps its empty state and gains the indicator, exactly like a
populated list keeps its rows; the skeleton does not get to come back just because the container
happens to be empty.

```mermaid
flowchart LR
  SK("⏳ skeleton<br/>first load only"):::amberdash
  SK -->|"finished: 0 rows"| EM("No programs yet<br/>known-empty: a real state, not a gap"):::neutral
  EM -->|refetch| ER("same empty state, dimmed<br/>↻ refreshing · no skeleton"):::neutral
  SK -->|"finished: 12 rows"| RW("rows"):::green
  RW -->|refetch| RR("rows, dimmed<br/>↻ refreshing · content never unmounts"):::green
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> One container's whole life. The skeleton exists only in the first frame, while the answer is
> unknown; after that the container always shows its truth (rows or a real empty state) and every
> subsequent fetch decorates it with a non-destructive indicator, identically for empty and
> populated content.

## <a id="transitions"></a>11.7 Transitions

Every state update in React is _urgent_ by default: React drops what it is doing and re-renders to
reflect it as fast as it can. **`React`** **`Very important`**
[`useTransition`](https://react.dev/reference/react/useTransition) (and its standalone form
`startTransition`) marks an update as **non-urgent**: React prepares the resulting UI _in the
background_ while the current one stays visible and interactive, and if a genuinely urgent update (a
keystroke) lands mid-render, React abandons the background work, handles the keystroke, and
restarts. One flag, and three behaviors fall out of it, each a distinct tool.

### <a id="transitions-stale"></a>Transitions keep the old UI alive

The callout in [§11.1](#mechanism) noted that a boundary already showing content will not fall back
to its skeleton when an update inside it suspends during a transition. That behavior is how you get
updates that don't flash, and it is the same doctrine as [§11.5](#refetch), one level up: don't
blank what you already have just because something newer is on the way. This is the reason writes to
router-owned state, a navigation or a `searchParams` update
([§9.2](09-server-resolvable-state.md#url-state)), belong in a transition: the current page stays
live while the next view prepares, and the `isPending` flag from `useTransition` shows progress
_alongside_ the old content instead of replacing it.

**SortSelect.tsx - client leaf: a router write that keeps the table alive** ✓

```tsx
'use client';
export function SortSelect({ current }: { current: string }) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();

  return (
    <Select
      value={current}
      disabled={isPending}
      onChange={sort =>
        startTransition(() => {
          /* A router write: the server re-renders the page.
             Inside a transition, the table's boundary keeps
             its revealed rows instead of falling back. */
          router.push(`/programs?sort=${sort}`);
        })
      }
    />
  );
}
```

> While the server prepares the new rows, `isPending` is true: dim the table, disable the select,
> badge the header; the old UI never blanks. The end-to-end version of this pattern is the
> [§11.5 example](#example-url-transition).

### <a id="transitions-defer"></a>Transitions defer expensive work

The second use has nothing to do with data: a state update whose _re-render_ is expensive.
Re-filtering a large list, re-laying-out a chart, switching a heavy tab: wrap the update in
`startTransition` and the typing, clicking, and scrolling stay responsive while the heavy render
runs at low priority, restarted rather than blocking whenever the user does something urgent. Two
caveats from the React docs are worth knowing. A transition cannot drive a controlled text input:
the input's own value is urgent by definition (the user must see their keystroke), so the transition
carries the expensive _derived_ state and the input updates normally. And when the value whose
update you would defer is not yours to wrap (it arrives through props or a store),
`useDeferredValue` is the same mechanism applied to a value instead of an update: the type-to-filter
example in [§11.5](#example-deferred).

**ProgramSearch.tsx - client: urgent keystroke, non-urgent filter** ✓

```tsx
'use client';
export function ProgramSearch({ all }: { all: Program[] }) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState(all);
  const [isPending, startTransition] = useTransition();

  function onInput(next: string) {
    // Urgent: the keystroke must paint immediately.
    setQuery(next);
    startTransition(() => {
      // Non-urgent: rendered in the background, restarted
      // if another keystroke lands mid-render.
      setResults(filterPrograms(all, next));
    });
  }

  return (
    <>
      <Input value={query} onChange={onInput} />
      <ResultsList items={results} dimmed={isPending} />
    </>
  );
}
```

> Two updates from one keystroke. The input's own value is the urgent one and paints at once; the
> expensive re-filter of `results` runs at low priority and never blocks typing.

### <a id="transitions-async"></a>Async transitions: actions and pending state

React 19 extended transitions to _async_ functions, which the docs call **actions**:
`startTransition(async () => { … })`. `isPending` flips to true at the first call and stays true
until every update the action scheduled has landed, which is exactly the lifecycle a submit button
needs; this is the machinery behind firing a server action from a leaf
([§5.7](05-client-server-boundaries.md#self-contained)), where `isPending` drives the button and the
result object carries the failure ([§5.8](05-client-server-boundaries.md#server-actions)). Errors
thrown inside an action surface to the nearest error boundary, and optimistic UI (`useOptimistic`,
[§9.2](09-server-resolvable-state.md#url-state)) reverts automatically when the action fails. One
sharp edge from the docs: after an `await`, further state updates inside the action must be wrapped
in `startTransition` again, or they lose their transition marking.

**ArchiveButton.tsx - client leaf: an async action** ✓

```tsx
'use client';
export function ArchiveButton({ programId }: { programId: number }) {
  const [isPending, startTransition] = useTransition();

  return (
    <Button
      disabled={isPending}
      onClick={() =>
        startTransition(async () => {
          /* The action: awaited inside the transition, so
             isPending covers the server round trip AND the
             re-render its revalidation triggers. */
          const { error } = await archiveProgram(programId);
          if (error) toast.error(error);
        })
      }
    >
      {isPending ? 'Archiving…' : 'Archive'}
    </Button>
  );
}
```

> The same machinery as the publish button in [§5.7](05-client-server-boundaries.md#self-contained):
> `isPending` flips at the first line and holds until every update the action scheduled has landed,
> so the button cannot double-fire and the label is honest.

The API reference for `useTransition` and `useDeferredValue` is in
[§23.3](23-new-primitives.md#use-transition); the caveat list lives in the
[React docs](https://react.dev/reference/react/startTransition).

## <a id="static-shell"></a>11.8 Static vs dynamic is per hole, not per route

A common way to lose most of this chapter at once is to treat "static or dynamic" as a switch on the
whole route. **`Next.js`** **`Very important`** A route group gets `force-dynamic` at its root
because one layout reads a cookie; the layouts above every page await the session, the user and
remote configuration with no Suspense around them; there are only a handful of `loading.tsx` files.
The whole tree is now rendered per request and blocks on its slowest await. Teams that notice the
cost often respond by carving out a separate, client-only route group just to get something
cacheable, which moves authorization and data loading into the browser and starts the problems of
[§19](19-network-boundary.md) all over again.

The model to aim for is a **static shell with dynamic holes**. With `cacheComponents`, everything
that doesn't read request data (or reads it from `"use cache"` functions) prerenders into a shell
that is served instantly, and each part that does depend on the request (the account menu, the
personal dashboard numbers) sits inside its own Suspense boundary and streams in. Shared data is
cached and tagged at the data layer ([§16.8](16-dedupe-caching.md#cache-config)); personal data is
dynamic, but only inside its hole.

**`app/(app)/layout.tsx`** ✓

```tsx
export default function AppLayout({ children }) {
  return (
    <Shell
      nav={<MainNav />}
      account={
        <Suspense fallback={<AccountMenuSkeleton />}>
          <AccountMenu />
        </Suspense>
      }
    >
      {children}
    </Shell>
  );
}
```

> The layout awaits nothing. `MainNav` reads cached, shared data and lands in the static shell;
> `AccountMenu` reads the session and streams into its reserved slot. No segment-level switch
> decides for the whole tree.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                                                                            | Scope         | Importance           |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| Components **never define their own loading states**; boundaries above them do.                                                                                                                                 | **`React`**   | **`Critical`**       |
| Fallbacks live **inside known containers**; neither fallback nor suspended component includes the container.                                                                                                    | **`React`**   | **`Critical`**       |
| Skeletons are **scoped per component, colocated with it**, never page-level.                                                                                                                                    | **`React`**   | **`Very important`** |
| Refetches never replace content: **stale stays visible, loading is indicated** (`isValidating`, `useDeferredValue`, `isPending`).                                                                               | **`React`**   | **`Critical`**       |
| Loading status, data presence, and emptiness are **decided independently**: no if/else chains across them.                                                                                                      | **`React`**   | **`Critical`**       |
| The data layer never defaults `undefined` to `[]`; **unknown and known-empty are different facts**.                                                                                                             | **`React`**   | **`Critical`**       |
| Use **granular Suspense boundaries per data region**; `loading.tsx` renders scaffold, not a page skeleton.                                                                                                      | **`Next.js`** | **`Very important`** |
| **Never block or suspend statically known content.** Chrome, headings, buttons, and inputs render at first paint unless there is an intentional reason to hold them back.                                       | **`React`**   | **`Critical`**       |
| **Fetch where the data is needed, when it is needed**: push fetches down to the component that renders from them, or delay them behind the interaction that needs them ([the dialog rule](#skeletons-example)). | **`React`**   | **`Critical`**       |
| A boundary **suspends only on fetches its own subtree renders from**, never on data for somewhere else in the tree or for some later interaction.                                                               | **`React`**   | **`Critical`**       |
| **Static shell, dynamic holes**: no route-wide `force-dynamic`, no layouts awaiting request data outside Suspense; per-request parts stream into their own boundaries.                                          | **`Next.js`** | **`Very important`** |

> **Where to go deeper**
>
> [Next.js: Streaming](https://nextjs.org/docs/app/guides/streaming) (the two streams, the HTTP
> contract, vitals, and infra buffering, with a
> [live companion demo](https://streaming-demo.labs.vercel.dev/)) · React 19 docs:
> [\<Suspense>](https://react.dev/reference/react/Suspense) ·
> [useDeferredValue](https://react.dev/reference/react/useDeferredValue) ·
> [useTransition](https://react.dev/reference/react/useTransition) ·
> [use](https://react.dev/reference/react/use). Next.js docs:
> [loading.js](https://nextjs.org/docs/app/api-reference/file-conventions/loading) ·
> [Fetching Data & Streaming](https://nextjs.org/docs/app/getting-started/fetching-data) ·
> [cacheComponents / PPR](https://nextjs.org/docs/app/api-reference/config/next-config-js/cacheComponents).
> Full list in [§24](24-references.md).

[← Contents](index.md)

_Chapter 14 · Part B: Contain the Unknown_

# Blocking Requests

_Every await is a gate, and everything rendered behind it waits. The goal: make the region behind
any single blocking request as small as possible, and make independent requests run at the same
time, on the server and on the client alike._

## <a id="scope"></a>14.1 What sits behind a request

When a component awaits, everything it renders waits with it. That's the **blocking scope** of the
request, and it's determined entirely by _where in the tree the await happens_. An await at the top
of the page puts the whole page behind one gate: header, navigation, static text, all of it held
hostage by the slowest fetch. The same await, pushed down into the component that actually uses the
data, holds only that region: the rest of the page renders and streams immediately
([§11.2](11-suspense-streaming.md#streaming)).

So the rule is positional: **await where the data is used, not where it's convenient to write.**
**`React`** **`Critical`** This is the same force behind [§15](15-minimize-the-wires.md)'s
independence argument: self-fetching children don't just decouple the code, they shrink each
request's blast radius to the component that needed it.

```mermaid
flowchart LR
  subgraph TG["Await at the top: one gate"]
    direction TB
    T1("header: static, but waiting"):::amber
    T2("nav: static, but waiting"):::amber
    T3("stats: needs fetch A (fast)<br/>ready long ago; held by fetch B"):::amber
    T4("table: needs fetch B (slow)<br/>the one honest wait"):::amberdash
  end
  TG --> TP("first paint: after fetch B,<br/>for everything"):::red
  linkStyle default stroke:#737373,stroke-width:1.5px
  style TG fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart LR
  subgraph PD["Awaits pushed down: three small gates"]
    direction TB
    D1("header: painted at t₀"):::green
    D2("nav: painted at t₀"):::green
    D3("⏳ stats: waits for fetch A only<br/>streams in when A resolves"):::amberdash
    D4("⏳ table: waits for fetch B only<br/>streams in when B resolves"):::amberdash
  end
  PD --> DP("first paint at t₀<br/>each region pays only its own fetch"):::green
  linkStyle default stroke:#737373,stroke-width:1.5px
  style PD fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

> The same page, same two fetches. Blocking scope is positional: an await at the page level gates
> everything behind the slowest request; awaits pushed into the regions that use the data gate only
> themselves.

## <a id="parallel"></a>14.2 Parallel by default

The second half of the discipline: independent requests must not wait for _each other_. Sequential
awaits in one component are the classic server-side waterfall - each fetch starts only after the
previous one finishes, and the region's wait is the _sum_ of its requests instead of the _max_:
**`React`** **`Critical`**

**✕ Serialized: wait is the sum**

**`page.tsx`** ✕

```tsx
export default async function Page({ params }) {
  const { id } = await params;

  /* Each await gates the next. Three
     independent questions, asked one
     at a time: 300 + 400 + 500 ms. */
  const program = await getProgram(id);
  const stats = await getStats(id);
  const rows = await getRows(id);
  // …render everything from here
}
```

**✓ Parallel: wait is the max**

**page.tsx: siblings parallelize naturally** ✓

```tsx
export default async function Page({ params }) {
  const { id } = await params;

  /* Three self-fetching server components
     (§15). The server renders siblings
     concurrently: all fetches start at t₀. */
  return (
    <>
      <ProgramHeader programId={id} />
      <ProgramStats programId={id} />
      <ReportRows programId={id} />
    </>
  );
}
```

**when one component needs several answers** ✓

```tsx
const [program, stats] = await Promise.all([getProgram(id), getStats(id)]);
```

> Inside a single component: start all the requests first, then await them together.

Two mechanics worth knowing precisely. **Sibling async server components render concurrently** -
composing self-fetching components ([§15](15-minimize-the-wires.md)) gives you parallelism for free,
which is another reason independence beats drilling. **`React`** **`Critical`** And **a call into
the deduped data layer starts the request** whether or not you await it - so when a fetch is
genuinely slow and needed below, you can kick it off early (`const p = getRows(id)` with no await)
and let the component that needs it await the same deduped promise later. Start early, await late,
and only where needed.

Genuinely _dependent_ requests - B needs A's answer - are the one honest waterfall. The discipline
there: **confine the chain to the smallest region that needs its result.** **`React`**
**`Very important`**

**ProgramManagerCard.tsx - the chain waits here, not at the page** ✓

```tsx
export async function ProgramManagerCard({ programId }) {
  /* getUser genuinely depends on the program's answer. Because the chain
     lives in this leaf, only this card pays for two round trips - the page,
     the stats, and the table never knew. Both calls are deduped (§16). */
  const program = await getProgram(programId);
  const manager = await getUser(program.managerId);
  return <ContactCard person={manager} />;
}
```

## <a id="parallel-routes"></a>14.3 Parallel routes: independence with a file address

[§10.4](10-containers-content-shifting.md#layouts) put the containers in the layout;
[§15](15-minimize-the-wires.md) made the regions self-fetching; [§11](11-suspense-streaming.md) gave
each one a boundary.
**[Parallel routes](https://nextjs.org/docs/app/api-reference/file-conventions/parallel-routes)**
are the framework formalizing that whole pattern as filesystem structure: a layout declares named
_slots_ (`@header`, `@summary`, `@table`), each slot is its own mini-page, and the framework fills
them **independently - each with its own
[`loading.tsx`](https://nextjs.org/docs/app/api-reference/file-conventions/loading), its own
[`error.tsx`](https://nextjs.org/docs/app/api-reference/file-conventions/error), its own streaming
lifecycle.** **`Next.js`** **`Very important`**

```mermaid
flowchart LR
  subgraph FS["app/programs/[id]/"]
    direction TB
    N1("layout.tsx"):::blue
    N2("@header/page.tsx · H"):::blue
    N3("@summary/page.tsx · S"):::amber
    N4("page.tsx · C, the children"):::green
  end
  FS -->|"slots arrive as layout props"| LO("ProgramLayout receives<br/>children, header, summary<br/>and places each in the page"):::blue
  linkStyle default stroke:#737373,stroke-width:1.5px
  style FS fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> Slots are filesystem convention becoming layout props (redrawn from the Next.js parallel-routes
> docs). Each `@folder` is a mini-page; the layout receives it as a prop and places it - H, S, and C
> mark the same slot in the tree, the rendered page, and the code.

**app/programs/[id]/layout.tsx - slots arrive as props** ✓

```tsx
export default function ProgramLayout({ children, header, summary }) {
  return (
    <div className='flex h-full flex-col'>
      {header}
      <div className='grid grid-cols-[1fr_320px] gap-6 min-h-0 grow'>
        <main className='overflow-y-auto'>{children}</main>
        <aside>{summary}</aside>
      </div>
    </div>
  );
}
```

When to reach for a slot instead of a plain component: when the region deserves **route-level
independence** - its own `loading.tsx`/`error.tsx` files, participation in navigation, or different
content per sub-route. A canonical example: a page header. If the header is _static_, it's just
layout markup - no slot needed. If the header _depends on server data_ (program name, status badge,
owner), a `@header` slot gives it an error and loading lifecycle that can't take the table down with
it, and vice versa. One convention matters in practice: **`default.tsx`** is what a slot renders
when the current URL doesn't match anything inside it (typically: re-render nothing-specific, or
return `null`) - omit it and navigation into unmatched states 404s the whole route. Define it for
every slot. **`Next.js`** **`Critical`**

```mermaid
flowchart LR
  subgraph LD["@summary still loading"]
    direction TB
    L1("header slot: rendered"):::green
    L2("children: rendered"):::green
    L3("⏳ summary: behind its own loading.tsx"):::amberdash
  end
  style LD fill:#ffffff,stroke:#e0e0e0,color:#8a5a00,rx:8px,ry:8px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

```mermaid
flowchart LR
  subgraph ER["@summary throws"]
    direction TB
    M1("header slot: rendered"):::green
    M2("children: rendered"):::green
    M3("summary: its own error.tsx<br/>scoped to the slot"):::red
  end
  style ER fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

> Route-level independence in practice. Left: the summary slot streams behind its own `loading.tsx`
> while the header and children shipped at first paint. Right: the same slot throwing renders its
> own `error.tsx` - the rest of the page never finds out.

One more capability rounds out the picture: **conditional slots**. Because slots arrive as props,
the layout can _choose_ which one to render - which means one URL can serve fully separated
experiences. The canonical case is role-based UI: `@admin` and `@user` are two complete page trees
with their own data, loading, and error lifecycles, and the layout picks per request. No client-side
role branching, and - because the choice happens on the server - **the admin code never ships to
non-admin users**. **`Next.js`** **`Very important`**

```mermaid
flowchart LR
  LO("layout.tsx<br/>const role = await checkUserRole()"):::blue
  LO --> Q{"role === 'admin' ?"}:::neutral
  Q -->|admin| AA("@admin/page.tsx"):::green
  Q -->|user| UU("@user/page.tsx"):::cyan
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> Conditional slots (redrawn from the Next.js parallel-routes docs): the layout picks a slot per
> request, so one URL serves two fully separated code trees - and the unchosen one never reaches the
> browser.

### <a id="slot-subroutes"></a>Nested routes inside a slot

Slots don't stop at one page. A slot folder can contain a **full nested route tree** of its own:
give `@summary` an `archived/page.tsx` and the summary region now has two views, recent and
archived, each with a file address. **`Next.js`** **`Very important`** Because slots are not URL
segments, the sub-route grafts onto the _page's_ URL: navigating to `/programs/42/archived` means
"render the slot subtree that matches `archived`", and the slot that matches is `@summary/archived`.

The interesting part is what happens to everybody else. On a **soft navigation** (a `<Link>` click),
Next.js performs a partial render: the slot whose subtree matches the new URL re-renders, and
**every other slot keeps its previously active state**, even though the new URL no longer says
anything about them. The header and the main content don't re-render, don't refetch, and don't
flicker; one pane changes view. On a **hard navigation** (a reload, or a shared deep link), the
router has only the URL to go on and cannot reconstruct what the unmatched slots were showing, so
each of them renders its `default.tsx` instead (the implicit `children` slot included). This is
exactly why the rule below insists every slot defines one: a missing `default.tsx` turns a reload of
a perfectly valid URL into a 404.

```mermaid
flowchart LR
  subgraph U1["/programs/42"]
    direction TB
    a1("@summary · page.tsx, recent"):::amber
    a2("header + children rendered"):::green
  end
  subgraph U2["/programs/42/archived"]
    direction TB
    b1("@summary · archived/page.tsx"):::amber
    b2("header + children: state kept,<br/>not re-rendered"):::green
  end
  U1 -->|"Link: soft navigation"| U2
  linkStyle default stroke:#737373,stroke-width:1.5px
  style U1 fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  style U2 fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> A nested route inside the `@summary` slot gives one pane its own sub-navigation. Following the
> link is a soft navigation: the summary pane re-renders against its `archived` subtree while the
> header and main content keep their state untouched. Reloading that same URL is a hard navigation:
> the router can't know what the unmatched slots were showing, so each one falls back to its
> `default.tsx`, which is why every slot must define one. The sub-view lives in the URL, so it is
> shareable and back-button-friendly ([§9](09-server-resolvable-state.md)).

## <a id="client"></a>14.4 The client has waterfalls too

Everything above has a client-side mirror, and it's the expensive one - each client-side gate is a
full network round trip _plus_ a render cycle. The patterns to hunt: **dependent query chains**
(`useQuery`/`useSWR` hooks gated on each other's results - profile → organization id → dashboard
data, each hop serialized after hydration), and **fetch-after-mount cascades**, where a component
fetches, renders children, and the children then begin _their_ fetches. It is common to find dozens
of `enabled:`-gated dependent queries in one app ([§22](22-anatomy-client-first-app.md#pattern-6)):
dozens of serialized round trips that a server component tree would have resolved in one pass.
**`React`** **`Critical`**

The fixes, in order: **move the chain to the server**, where the dependency is an in-datacenter hop
inside one request ([§14.2](#parallel)'s dependent-chain pattern) - this is the structural fix and
it's usually available; **collapse the chain's key**, so the client asks one question ("dashboard
for current user") and the server resolves the intermediate steps; and where client fetching is
legitimate ([§16.3](16-dedupe-caching.md#client)), **make sibling queries independent** - two hooks
with no `enabled:` coupling fire in parallel.

```mermaid
flowchart LR
  subgraph CW["Client waterfall: 3 serial round trips"]
    direction LR
    p1("profile"):::amber --> p2("org id"):::amber --> p3("dashboard"):::amber
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style CW fill:#ffffff,stroke:#e0e0e0,color:#8a5a00,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

```mermaid
flowchart LR
  subgraph SV["On the server: 1 round trip"]
    q1("all three: dependencies become<br/>in-datacenter hops in one request"):::blue
  end
  style SV fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
```

```mermaid
flowchart LR
  subgraph PV["Parallel server: 1 round trip"]
    r1("query A · own Suspense · next to the data"):::blue
    r2("query B · own Suspense · next to the data"):::blue
    r3("query C · own Suspense · next to the data"):::blue
  end
  style PV fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
```

```mermaid
flowchart LR
  subgraph PC["Parallel client (when unavoidable)"]
    s0("JS + hydrate first"):::neutral
    s0 --> s1("query A · browser round trip"):::cyan
    s0 --> s2("query B · browser round trip"):::cyan
    s0 --> s3("query C · browser round trip"):::cyan
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style PC fill:#ffffff,stroke:#e0e0e0,color:#0e7490,rx:8px,ry:8px
  classDef neutral fill:#f5f5f5,stroke:#c9c9c9,color:#525252
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> The same three reads, four ways. Chained on the client, each one waits for the last, so latency
> stacks. Moved to the server, the dependency chain becomes in-datacenter hops inside a single round
> trip. Independent reads on the server go one better: they start the moment the request arrives,
> they run next to the data (short bars), and each region streams into its reserved space as it
> resolves ([§11](11-suspense-streaming.md)). The parallel _client_ version is not the same thing
> wearing a different color: nothing can start until the bundle downloads and hydrates (the gray
> segment), and every read is then a full browser-to-server round trip (long bars). Decoupling the
> queries is still worth it there (the user waits for the slowest, not the sum), but the whole lane
> starts late and travels farther.

### <a id="csr-depth"></a>When CSR runs deep: the tree serializes the network

The waterfall diagrams above show the network cost. There is a structural cost that appears the
moment client-side rendering owns _layers_ of content, and it's worse: the top layer cannot finish
rendering until its API response lands, and a few layers beneath it sit components with data
dependencies of their own, fetched with their own hooks, whose requests **have not even started**,
because a component that isn't mounted can't fetch. Depth in the tree becomes serialization on the
network, automatically, with nobody ever choosing it. Each layer resolves, renders, and thereby
_begins_ the next layer's wait: the user watches one spinner resolve only to reveal the next.
**`React`** **`Critical`**

TypeScript makes the trap explicit. When a child's props are typed non-optional (`stats: Stats`, not
`Stats | undefined`), the child _literally cannot render_ until the data exists, so the parent has
exactly two options, and both are bad. **Gate at the top**: one `if (!data) return <Skeleton />` and
everything beneath waits, including children whose own fetches now serialize behind the gate. Or
**thread `undefined` down** and let each element decide: now "can this render yet?" is smeared
across every leaf in the region, ten scattered checks with ten fallbacks to size and maintain,
instead of one. That entire decision space (gate or smear, and where, and with what fallback) exists
_only because the data might not be there yet_. It is the concrete form of
[§4.2](04-ssr.md#simplicity)'s argument: on the server the question is unaskable, because by the
time anything renders, the data is a value.

**ProgramSection.tsx - a gate at every depth** ✕

```tsx
'use client';
export function ProgramSection({ programId }: { programId: string }) {
  const { data: program } = useProgram(programId);

  /* Nothing below exists until this resolves. The children's own
     fetches haven't started, because the children don't exist yet. */
  if (!program) return <SectionSkeleton />;

  return (
    <section>
      <ProgramHeader program={program} />
      {/* Mounts only now; only now does its useProgramStats begin. */}
      <ProgramStats programId={program.id} />
    </section>
  );
}
```

> Every layer that repeats this shape adds a full round trip _plus_ a render cycle to the path.
> Three such layers and the region's time-to-content is the sum of three sequential requests, none
> of which needed the others' data. The typed props made the gate feel mandatory; the gate made the
> waterfall.

**ProgramSection.tsx - when CSR is required: both questions asked at mount** ✓

```tsx
'use client';
export function ProgramSection({ programId }: { programId: string }) {
  /* Sibling hooks, no coupling: both requests start immediately,
     keyed by the id the component already has. */
  const { data: program } = useProgram(programId);
  const { data: stats } = useProgramStats(programId);

  return (
    <section>
      {program ? <ProgramHeader program={program} /> : <HeaderSkeleton />}
      {stats ? <StatRow stats={stats} /> : <StatsSkeleton />}
    </section>
  );
}
```

> One change de-serialized it: the stats hook is keyed by `programId` (already known) instead of
> `program.id` (born from the first response). And note what even the fixed version still pays: two
> render-or-fallback decisions instead of zero. That residual tax is permanent wherever CSR owns
> layered content, which is the deeper argument for putting the chain on the server in the first
> place.

```mermaid
flowchart LR
  subgraph SD["Serial by structure"]
    direction LR
    d0("JS + hydrate"):::neutral
    d0 --> d1("page fetch"):::amber
    d1 --> d2("section fetch · starts when page renders"):::amber
    d2 --> d3("widget fetch · third spinner generation"):::amber
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SD fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef neutral fill:#f5f5f5,stroke:#c9c9c9,color:#525252
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

```mermaid
flowchart LR
  subgraph PD2["Parallel by design"]
    direction LR
    e0("JS + hydrate"):::neutral
    e0 --> e1("page fetch · key known up front"):::cyan
    e0 --> e2("section fetch · key known up front"):::cyan
    e0 --> e3("widget fetch · key known up front"):::cyan
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style PD2 fill:#ffffff,stroke:#e0e0e0,color:#0e7490,rx:8px,ry:8px
  classDef neutral fill:#f5f5f5,stroke:#c9c9c9,color:#525252
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> The same three reads, decided by component structure. In the serial lane nobody wrote "wait for
> the previous request"; the nesting wrote it, because each layer's hook can't run until the layer
> above renders it. In the parallel lane the keys were known up front, so every request starts the
> moment hydration finishes, and the region resolves on the slowest request instead of the sum.

So the standing rule for the cases where client fetching is genuinely required
([§16.7](16-dedupe-caching.md#when-client)): **the client data flow must never be serial.** If you
find a request that can't start until another finishes, that is not a fact of life to be styled
around with spinners; it is a signal that something upstream is shaped wrong. Either the earlier
request should **fetch more** (return what the children need, so one response feeds the region), or
the requests should be **re-keyed to what is already known** so they run in parallel, or the chain
never belonged on the client at all and moves to the server. Serial client data flow is a design
bug, not a constraint.

## <a id="no-bystanders"></a>14.5 Nothing waits that could already be on screen

Everything so far in this chapter is about requests waiting on requests. This section is about
requests making _content_ wait: the bystander cost of a misplaced await. **`React`** **`Critical`**
An await is a positional gate ([§14.1](#scope)), and its blast radius is positional too: it holds up
everything rendered after it, not just the content that renders _from_ the data. **Blocking is never
neutral, even on the server.** Server-side blocking feels free because nobody sees a spinner, but
the stream ([§11.2](11-suspense-streaming.md#streaming)) makes the cost concrete: every byte of HTML
positioned after the gate ships later, including markup that is purely static. A heading, a toolbar,
or a form frame waiting behind someone else's fetch is not "loading"; it is finished work being
withheld.

The rule has no soft edges. **A fetch may gate only the content that renders from it**, and **a
server suspension must never gate static content**: the known parts of the page belong to the shell,
ship in the first chunk, and are on screen before any data resolves. If something could be on screen
earlier, put it on screen earlier; hold it back only as a deliberate design decision (a reveal you
chose on purpose), never as a side effect of where an await happens to sit. The fallback-shaped
version of this failure is drawn out in full in
[§11.4's worked example](11-suspense-streaming.md#skeletons-example): one panel-wide boundary and
one `Promise.all` fused a closed dialog's lookup to the rows' data and buried the panel's own chrome
beneath both, three bystanders behind one gate.

```mermaid
flowchart LR
  g("await getRows(): 500 ms"):::amber --> p("Header, Toolbar, Rows, Footer: one paint, at 500 ms"):::blue
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  linkStyle default stroke:#737373,stroke-width:1.5px
```

```mermaid
flowchart LR
  s("Header, Toolbar, Footer: painted at 0 ms"):::blue
  k("Rows: skeleton in a reserved container"):::skel --> r("Rows: painted at 500 ms"):::blue
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef skel fill:#f0f0f0,stroke:#c9c9c9,color:#737373
  linkStyle default stroke:#737373,stroke-width:1.5px
```

> The bystander cost, drawn as paint times. Both lanes run the same 500 ms fetch; the only thing
> that moves is the gate. Top: the await sits above everything, so header, toolbar, and footer, none
> of which render from the data, paint at 500 ms alongside the rows: three bystanders and one
> legitimate dependent, all late. Bottom: the static shell streams at 0 ms
> ([§11.2](11-suspense-streaming.md#streaming)), the rows suspend alone in a reserved container, and
> the fetch gates exactly one region. The data was never the problem; the position of the await was.

The way out is worth restating conceptually, because it generalizes past that example. **Starting a
fetch costs nothing; awaiting it is what blocks.** Kick the request off high, where its inputs are
known; pass the _promise_ down unawaited ([§11.2](11-suspense-streaming.md#pass-promises)); and let
the one component that renders from the data resolve it, inside its own boundary. The gate then sits
exactly where the data lands, at exactly the moment it is needed, and nothing else in the tree ever
learns the fetch happened. One caveat, also from the example: an unawaited promise still starts the
work. When the data may never be needed at all (a dialog that may never open), deferral beats
de-blocking: fetch on the interaction itself ([§16.3](16-dedupe-caching.md#client)). The
encapsulation pattern that packages all of this into self-contained components is
[§15.6](15-minimize-the-wires.md#dialogs).

## <a id="rules"></a>The rules

| Rule                                                                                                                                                                   | Scope         | Importance           |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| **Await where the data is used** - the blocking scope of a request is exactly the subtree behind the await.                                                            | **`React`**   | **`Critical`**       |
| Independent requests run **in parallel** - sibling self-fetching components, or `Promise.all` within one component. Never serialized awaits for unrelated data.        | **`React`**   | **`Critical`**       |
| Dependent chains are **confined to the smallest region** that needs their result.                                                                                      | **`React`**   | **`Very important`** |
| Regions deserving route-level independence become **parallel-route slots** - own loading, own error, own stream.                                                       | **`Next.js`** | **`Very important`** |
| Parallel routes: every slot defines **`default.tsx`** - a hard navigation to a URL the slot doesn't match must not 404 the route.                                      | **`Next.js`** | **`Critical`**       |
| No client-side dependent query chains - **resolve dependencies on the server**, or collapse them into one key.                                                         | **`React`**   | **`Critical`**       |
| **A fetch gates only the content that renders from it.** An await above bystander content is misplaced, even on the server: it delays the stream.                      | **`React`**   | **`Critical`**       |
| **Server suspension never gates static content.** The known parts ship in the shell, on screen before any data resolves; if it could be on screen earlier, it must be. | **`React`**   | **`Critical`**       |

> **Where to go deeper**
>
> React 19 docs: [Server Components](https://react.dev/reference/rsc/server-components) (async
> components and composition) · [\<Suspense>](https://react.dev/reference/react/Suspense). Next.js
> docs: [Fetching Data](https://nextjs.org/docs/app/getting-started/fetching-data) (sequential vs
> parallel, preloading) ·
> [Parallel Routes](https://nextjs.org/docs/app/api-reference/file-conventions/parallel-routes).
> Full list in [§24](24-references.md).

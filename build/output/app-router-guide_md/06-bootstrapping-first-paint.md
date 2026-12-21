[← Contents](index.md)

_Chapter 6 · Part A: Maximize the Known_

# Bootstrapping the First Paint

_Some views hinge on state that doesn't fit in a URL. That is not a license to client-fetch them
behind a skeleton: the server can still source the data and paint the page complete, with the
client's own fetching deferred until the browser is idle. This chapter is that pattern, where it
came from, and the honest caveat about when the App Router has a better answer._

## <a id="problem"></a>6.1 The gap this fills

Part A's preferred shape is simple: put the view's inputs in the URL, resolve them on the server,
render finished HTML ([§9](09-server-resolvable-state.md)). But every real application has a few
views where that gets hard. Think of a large data table wearing every feature at once: composite
filters, free-text search, multi-column ordering, cursor-based pagination, per-user view
preferences. Some of that state is expressible in a URL and should be; some of it is genuinely
awkward there, whether because the state is too rich to serialize cleanly, too transient to deserve
history entries, or owned by client machinery (a grid library, a saved-views system) that was never
going to read `searchParams`.

The common fallback at that point is to hand the whole view to the client: fetch in a hook, paint a
skeleton first, content later. And that fallback gives up the one thing this entire part of the
guide exists to protect, the complete first paint. There is a middle path, and it predates the App
Router: **bootstrap the view from the server, and defer the client's own fetching until after the
paint**.

## <a id="pattern"></a>6.2 The pattern: server seeds, client validates on idle

The pattern has three moves, and the order is the point. **`React`****`Very important`**

1. **The server sources the data during the request.** In the pages router this was
   `getServerSideProps`; in the App Router it is simply a server component awaiting the query.
   Either way, the initial view's data arrives as a prop, and the page renders _everything_ on the
   first paint: the table, its rows, its controls. No spinners, no skeletons, nothing to swap.
2. **The client's twin query exists but starts paused.** The same data has a client hook (SWR,
   TanStack Query, urql), because interactions will need it later, but on load it is gated behind an
   idle signal: `requestIdleCallback` with a timeout fallback. The second fetch never competes with
   the main thread while the page renders and hydrates; it fires a few seconds later, quietly,
   because nothing needs it immediately.
3. **Once awake, the client copy takes over.** The component renders
   `clientData ?? bootstrappedData`: the deferred fetch self-validates against the server copy
   (catching accidental mismatches), and from then on the data is a live citizen of the client
   cache. When state changes (a filter, a mutation, an invalidation), the hook refires on its own,
   so everything born from an interaction refreshes client-side without ceremony.

```mermaid
flowchart LR
  subgraph CO["Client-owned view"]
    direction LR
    c1("JS + hydrate"):::neutral --> c2("fetch the view's data"):::amber
    c2 --> c3("content replaces the skeleton"):::blue
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style CO fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef neutral fill:#f5f5f5,stroke:#c9c9c9,color:#525252
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
```

```mermaid
flowchart LR
  subgraph BS["Bootstrapped view"]
    direction LR
    b1("server: fetch + render the view"):::blue
    b1 --> b2("paint: complete<br/>zero spinners, zero skeletons"):::green
    b2 -->|"browser idle"| b3("client query unpauses<br/>validates against the server copy"):::cyan
    b3 -->|"an interaction"| b4("client refetch: just this data<br/>the live hook refires on its own"):::cyan
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style BS fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> The trade the bootstrap makes. The client-owned lane pays for its flexibility at the worst moment:
> the first paint. The bootstrapped lane pays later and off the critical path: the server sources
> the data and paints the view complete, the client's twin query wakes only when the browser is idle
> (validating against the copy it was seeded with), and from then on interaction-driven changes
> refetch client-side like any live query.

## <a id="mechanics"></a>6.3 The mechanics, in code

The idle gate is a few lines. The browser's own scheduler says when the main thread has settled; a
timeout guarantees it fires even on a busy page:

**hooks/use-is-idle.ts - "the browser has settled down"** ✓

```tsx
'use client';
export function useIsIdle({ timeout = 2000 } = {}) {
  const [isIdle, setIsIdle] = useState(false);
  useEffect(() => {
    const handle = window.requestIdleCallback(() => setIsIdle(true), { timeout });
    return () => window.cancelIdleCallback(handle);
  }, [timeout]);
  return isIdle;
}
```

> The production version adds a `setTimeout` fallback for browsers without `requestIdleCallback` and
> a cancellation guard, but this is the whole idea: a boolean that flips once the browser has
> nothing better to do (or the timeout passes), used to hold a query back from the critical path.

The provider is where the three moves meet. This is the shape a production app might use for both
the authenticated user and the program model: seeded from a server prop, refreshed by an
idle-deferred query, live thereafter:

**ProgramProvider.tsx - seeded by the server, validated on idle, live afterward** ✓

```tsx
'use client';
export function ProgramProvider({ bootstrappedProgram, programId, children }: Props) {
  const isIdle = useIsIdle();

  /* Paused until idle: this request never competes with the first render.
     Once it runs it stays live, so cache invalidation and state changes
     refresh the program for the whole subtree. */
  const { data } = useProgram({ programId }, { pause: !isIdle });

  /* The client copy wins once it exists; until then, the server copy
     already painted everything. */
  const program = data ?? bootstrappedProgram;

  return <ProgramContext value={program}>{children}</ProgramContext>;
}
```

> Straight from the real pattern: the authenticated-user version defers five seconds and relies on
> the query staying subscribed so profile edits during the session refresh the user in context
> automatically. One practical detail worth copying: compare the two copies with a deep-equality
> memo before swapping, so a byte-identical client response doesn't re-render the subtree for
> nothing.

## <a id="auth-chain"></a>6.4 Case study: the auth chain that blocked every page

The clearest real instance of this pattern isn't a table at all; it's authentication. Every hard
navigation in one production app used to render _nothing_ until a serial chain of client-side
providers resolved: first the Auth0 client asked `/api/auth/me` who the user was; only after that
resolved did the authenticated-user GraphQL query fire; only after _that_ (plus a client-environment
fetch) did the feature-flag provider initialize against its CDN. Each gate rendered a full-page
loading screen while it waited, and each waited on the previous, so a cold load spent seconds inside
the chain before the page shell appeared: hard-navigation TTI ran seconds long while soft
navigations took a few hundred milliseconds, a split that averages quietly hide. It is
[§14.5](14-blocking-requests.md#csr-depth)'s serial-by-structure waterfall, applied to auth.

The tell, and the reason this is a bootstrap case study, is that **every fact in that chain was
already known to the server.** The session is validated server-side before the page is even allowed
to render; the authenticated user (role, permissions, identity) falls out of the same session parse;
and the feature-flag service can run as a server-side singleton whose rulesets stay fresh in memory,
making per-request flag state a synchronous, CPU-only computation. The waterfall existed purely
because those questions were being asked _from the browser_. So the fix was to stop asking: parse
the session once per request, compute the flag state against the in-memory rules, and hand all three
(Auth0 user, authenticated user, flag state) to the providers as props. Each provider initializes
synchronously from its prop and renders its children immediately: no auth round trip, no blocking
query, no CDN init, no loading screen. The page pre-renders completely, and hard-navigation TTI
collapses to the soft-navigation number.

```mermaid
flowchart LR
  subgraph GC["The gate chain (before)"]
    direction LR
    a1("JS + hydrate"):::neutral --> a2("auth0 session"):::amber
    a2 --> a3("user query (GraphQL)"):::amber
    a3 --> a4("flags init (CDN)"):::amber
    a4 --> a5("page renders · seconds of TTI"):::blue
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style GC fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef neutral fill:#f5f5f5,stroke:#c9c9c9,color:#525252
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
```

```mermaid
flowchart LR
  subgraph BC["Bootstrapped (after)"]
    direction LR
    b1("server: session + user + flags<br/>one pass, already known"):::blue
    b1 --> b2("paint: complete<br/>the loader is gone"):::green
    b2 -->|"idle"| b3("twins wake:<br/>validate + subscribe"):::cyan
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style BC fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> The real chain from that app's auth and page-loading work, condensed. Before: four serialized
> client-side gates, each showing a full-page loading screen, all resolving facts the server had
> already established. After: one server pass computes the session, the authenticated user, and the
> feature-flag state; providers initialize synchronously from props; the page pre-renders whole. The
> client twins wake on idle to validate and subscribe, exactly the shape of [§6.2](#pattern).

And here the "why keep the client query at all?" question gets its sharpest answer: **liveness.**
**`React`** **`Very important`** The bootstrapped user provider's GraphQL query wakes on idle and
then _stays subscribed_. Because it is a live citizen of the GraphQL cache, automatic invalidation
does the refreshing: when any mutation during the session touches the user's profile, the cache
invalidates the relevant typename, the subscribed query refires on its own, and the user in context
updates everywhere, with no callback, no manual refetch, no wiring
([§15.4](15-minimize-the-wires.md#callbacks)). The same holds for any bootstrapped GraphQL hook: the
server seed buys the complete paint, and the idle-woken subscription buys automatic refetch whenever
the data changes on the server or as a result of a client action. Drop the client query and the
bootstrap goes stale; drop the bootstrap and the paint goes back behind the loader. The pattern
needs both halves.

## <a id="worked"></a>6.5 Worked example: the table that outgrew its URL

Now the case this pattern earns its keep on. A reports table renders a lot of data and carries
complex filters, free-text search, pagination, and multi-column ordering, a query shape that is at
times genuinely difficult to capture in a URL. The goal is unchanged from the rest of Part A: **a
complete first paint**, while still letting everything that depends on an interaction refetch after
that interaction occurs.

**app/reports/page.tsx - the server sources the default view** ✓

```tsx
export default async function ReportsPage() {
  /* The default view's rows, fetched where the data lives (§4). The page
     paints complete: toolbar, filters, rows, pagination, all real. */
  const rows = await getReportRows(DEFAULT_QUERY);
  return <ReportsTable bootstrappedRows={rows} defaultQuery={DEFAULT_QUERY} />;
}
```

> In the pages router this exact move was `getServerSideProps` handing props to the page, which is
> where the pattern grew up; the App Router version is just a server component awaiting the same
> query. Either way the client component below receives a fully-known first view.

**ReportsTable.tsx - complete on first paint, client-owned after interactions** ✓

```tsx
'use client';
export function ReportsTable({ bootstrappedRows, defaultQuery }: Props) {
  /* Filters, search, sort, page: the rich state that outgrew the URL. */
  const [query, setQuery] = useState(defaultQuery);
  const isIdle = useIsIdle();
  const interacted = query !== defaultQuery;

  /* Paused until the browser is idle OR the user changes the query,
     whichever comes first. Keyed by the query, so every interaction
     refetches exactly this data and nothing else. */
  const { data, isValidating } = useReportRows(query, {
    pause: !isIdle && !interacted,
  });
  const rows = data ?? bootstrappedRows;

  return (
    <TableContainer isRefreshing={isValidating}>
      <TableToolbar query={query} onChange={setQuery} />
      <Rows rows={rows} />
    </TableContainer>
  );
}
```

> Count the states the user never sees: no first-load skeleton (the bootstrap painted real rows), no
> empty-state flash, no toolbar waiting on data it doesn't need. After the first interaction the
> component behaves like any live client table: stale rows stay visible under a refresh indicator
> ([§11.5](11-suspense-streaming.md#refetch)) while the keyed query fetches the new page.

```mermaid
flowchart LR
  subgraph FP["/reports · first paint"]
    direction TB
    f1("filters, search, sort, pagination:<br/>real controls"):::blue
    f1 --> f2("real rows, bootstrapped by the server<br/>no skeletons anywhere"):::green
  end
  subgraph AI["after a filter is applied"]
    direction TB
    g1("controls: changed by the user"):::blue
    g1 --> g2("stale rows under a refresh indicator<br/>only the keyed client query refetches"):::cyan
  end
  FP -->|"interaction"| AI
  linkStyle default stroke:#737373,stroke-width:1.5px
  style FP fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  style AI fill:#ffffff,stroke:#e0e0e0,color:#0e7490,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> Both halves of the bargain. At t₀ the page is complete because the server sourced the default
> view: controls, rows, and pagination all real, nothing waiting on the client. After an
> interaction, the already-live client query refetches exactly the keyed data while the stale rows
> hold their ground under an indicator ([§11.5](11-suspense-streaming.md#refetch)); the frame, the
> controls, and the rest of the page are untouched.

## <a id="caveat"></a>6.6 The honest caveat: more applicable in the pages-router era

Be clear-eyed about the era this comes from. **`Next.js`** **`Critical`** Bootstrapping was _the_
tool of the pages-router era, when `getServerSideProps` was the only way to put server data in the
first paint and the client cache was the only thing that could react to an interaction. It remains
fully applicable in the App Router (nothing about it broke), and plenty of production apps still run
on it well; it is simply _needed less often_ now, because the App Router covers more of its old
territory natively. But the App Router's _native_ answer to "the view changed" is better when you
can use it: put the state in the URL ([§9](09-server-resolvable-state.md)), and a change re-renders
**only the affected region on the server**, streaming a fresh RSC payload for just what changed
([§4.5](04-ssr.md#routing)) instead of re-running a whole page or maintaining a duplicate client
data layer. One copy of the data, one place it is fetched, shareable URLs, and no twin query to keep
honest.

So the decision comes in this order. **Default to URL state**; most filter, sort, and pagination
state fits a URL more comfortably than the old instinct assumes, and it buys shareability and
back-button behavior for free. **Reach for the bootstrap** when the state genuinely won't fit: too
rich to serialize, too transient for history, or owned by client machinery that can't read the URL.
And when you do reach for it, keep the whole pattern: server seed, idle-deferred twin, client
ownership only after the first interaction. The bootstrap without the idle gate is just a page that
pays for its data twice at the worst moment; the idle gate without the seed is just a slower
skeleton.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                             | Scope         | Importance           |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| **URL state first.** Bootstrapping is for state that genuinely won't fit the URL, not an alternative to trying.                                                  | **`Next.js`** | **`Critical`**       |
| When bootstrapping, **the server sources the initial view** and the page paints complete: no spinners, no skeletons, nothing waiting on the client.              | **`React`**   | **`Critical`**       |
| The client's twin query **starts paused and wakes on idle**; it never competes with the first render, and it validates against the server copy when it runs.     | **`React`**   | **`Very important`** |
| After the first interaction, **the data is client-owned**: the keyed, live query refetches in response to state changes; the bootstrap is never consulted again. | **`React`**   | **`Very important`** |
| Compare server and client copies with **deep equality before swapping**, so an identical response doesn't re-render the subtree.                                 | **`React`**   | **`Important`**      |

> **Where to go deeper**
>
> [MDN: requestIdleCallback](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestIdleCallback)
> · [§9](09-server-resolvable-state.md) for the URL-state default this pattern is the exception to ·
> [§16.3](16-dedupe-caching.md#client) for the client data layer the twin query lives in ·
> [§4.5](04-ssr.md#routing) for the RSC-payload re-rendering that makes URL state the App Router's
> native answer.

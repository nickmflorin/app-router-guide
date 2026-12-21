[← Contents](index.md)

_Chapter 16 · Part C: Decouple the Parts_

# Dedupe & Caching

_[§15](15-minimize-the-wires.md) argued that components should ask for their own data instead of
being wired together, and that the repetition is free. This chapter is the receipts: the layers that
collapse many identical questions into one real request, on the server and on the client._

## <a id="layers"></a>16.1 The layers

Think of every data access as a question (`getProgram(42)`) asked by whichever components need it,
however many times they like. Between the question and the origin (your API, your database) sit
deduplication and caching layers. Each layer has a different _lifetime_, and the lifetimes are the
whole game:

| Layer                                                                | Lifetime        | What it does                                                                                                                                                                                                                                                                                          | Importance           |
| -------------------------------------------------------------------- | --------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------- |
| `fetch()` dedupe                                                     | One render pass | Identical `fetch(url, options)` calls during a single server render **share one request**. Automatic.                                                                                                                                                                                                 | **`Critical`**       |
| [`React.cache()`](https://react.dev/reference/react/cache)           | One request     | Memoizes any server function per request: DB queries, SDK calls, computations. **Same args → one execution.**                                                                                                                                                                                         | **`Critical`**       |
| [`"use cache"`](https://nextjs.org/docs/app/getting-started/caching) | Cross-request   | Caches a function/component's output **_across_ requests and users**; `cacheLife` sets duration, `cacheTag` enables targeted invalidation. Opt-in ([Next 16](https://nextjs.org/blog/next-16), [`cacheComponents`](https://nextjs.org/docs/app/api-reference/config/next-config-js/cacheComponents)). | **`Very important`** |
| SWR / React Query                                                    | Client session  | Key-based client cache: components sharing a key **share one entry and one request**; stale-while-revalidate keeps it fresh.                                                                                                                                                                          | **`Critical`**       |

```mermaid
flowchart TB
  subgraph SR["Server: during one request"]
    direction TB
    Hd("Header"):::neutral
    St("Stats"):::neutral
    Bc("Breadcrumbs"):::neutral
    RC("React.cache(): per-request memo<br/>getProgram(42) ×3 in, 1 execution out"):::blue
    UC("'use cache': cross-request<br/>cacheLife · cacheTag('program-42') · opt-in"):::amberdash
    OR("Origin: upstream API / database"):::amber
    Hd --> RC
    St --> RC
    Bc --> RC
    RC --> UC
    UC -->|"0 or 1 requests"| OR
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SR fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

```mermaid
flowchart TB
  subgraph CL["Client: during one session"]
    direction TB
    FB("FilterBar"):::neutral
    RB("ResultsBadge"):::neutral
    SW("SWR cache, key 'programs/42'<br/>useProgram(42) ×2 in, 1 shared entry<br/>revalidates on focus / interval / mutate()"):::cyan
    NW("Network: route handler / API"):::amber
    FB --> SW
    RB --> SW
    SW -->|"1 request"| NW
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style CL fill:#ffffff,stroke:#e0e0e0,color:#0e7490,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

> Both sides of the boundary have a dedupe stack. Server: any number of components call the same
> cached function during a request: one execution, and with `"use cache"` possibly zero origin hits.
> Client: components sharing an SWR key share one cache entry and one request.

## <a id="server"></a>16.2 The server data layer

The pattern that makes all of Part C work: **every server data access lives in one module, and every
function in it is wrapped in `cache()`**. **`Next.js`** **`Critical`** Components never call `fetch`
or the database directly: they call the data layer, from anywhere in the tree, as many times as
composition requires.

**`data/programs.ts`** ✓

```tsx
import { cache } from 'react';
// This import turns any leak into a client bundle into a build error.
import 'server-only';

/* This is a per-request memo: any component may call it with the same id,
   and it executes once per request, no matter who asks or how often. */
export const getProgram = cache(async (id: string) => {
  const res = await fetch(`${API_URL}/programs/${id}`, { headers: await authHeaders() });
  if (!res.ok) throw new ProgramError(res);
  return res.json() as Promise<Program>;
});
```

Two subtleties worth knowing. First, `fetch` itself dedupes identical calls within a render pass
**`Critical`**, but `cache()` is the habit to build, because it also covers database clients, SDKs,
and computed values, and it gives the function a single authoritative home. Second, `cache()`'s
lifetime is _one request_: it is a dedupe mechanism, not a performance cache. User A's request never
sees user B's data through it, which is exactly what you want for anything personalized.

When data is _not_ personalized and survives across requests (templates, org lists, filter options,
reference data), promote it one layer up with `"use cache"`: **`Next.js`** **`Very important`**

**`data/templates.ts`** ✓

```tsx
import { cacheLife, cacheTag } from 'next/cache';

export async function getFormTemplates() {
  // The output is cached across requests AND users.
  'use cache';
  // The acceptable staleness is declared, not implied.
  cacheLife('hours');
  // The tag is a handle for targeted invalidation.
  cacheTag('form-templates');
  return api.templates.list();
}
```

**`actions/templates.ts`** ✓

```tsx
'use server';
import { revalidateTag } from 'next/cache';

export async function createTemplate(input: TemplateInput) {
  await api.templates.create(input);
  // Every reader updates: no callbacks up the tree, no refetchAll().
  revalidateTag('form-templates');
}
```

Note what the mutation does _not_ do: it doesn't call a callback up to some parent, doesn't set a
consistency token in the URL, doesn't orchestrate a `refetchAll()`. It invalidates the tag, and
every component that reads `getFormTemplates()`, wherever it sits in the tree, gets fresh data on
the next render. That's [§15.4](15-minimize-the-wires.md#callbacks)'s "communicate through the
cache" made concrete.

## <a id="client"></a>16.3 The client data layer

Some data genuinely must load from the client: it only exists after an interaction, or it polls, or
it's driven by rapidly-changing client state. For that: **one shared hook per question, built on SWR
(or React Query), keyed canonically. Never raw `fetch` in a component, never fetch-in-effect.**
**`React`** **`Critical`**

**✕ Hand-rolled: no dedupe layer exists**

**every component, separately** ✕

```tsx
'use client';
const [program, setProgram] = useState(null);
const [isLoading, setIsLoading] = useState(true);
useEffect(() => {
  fetch(`/api/proxy/programs/${id}`)
    .then(r => r.json())
    .then(setProgram)
    .finally(() => setIsLoading(false));
}, [id]);
```

> Two components asking this way means two requests, two loading states, and two error paths, with
> zero sharing between them.

**✓ Shared hook: the key IS the dedupe**

**`hooks/useProgram.ts`** ✓

```tsx
'use client';
import useSWR from 'swr';

export function useProgram(id: string) {
  return useSWR<Program>(`programs/${id}`, fetcher);
}
```

> Any number of components can call this hook with the same id: one cache entry, one request,
> revalidated on focus and updated by `mutate()`.

> **Client cache is a complement, not the architecture**
>
> SWR's cache lives in browser memory: it evaporates on a hard navigation and starts empty for every
> visitor. It cannot make first render fast; only the server layers can (that's Part A). The
> division of labor: **server cache for what the page is born with; client cache for what it learns
> afterwards.** If you find most of a page's data flowing through SWR, the problem isn't the
> caching: the fetching is on the wrong side of the boundary. It is also a second cache with its own
> invalidation: `revalidateTag`, `revalidatePath` and
> [`router.refresh()`](https://nextjs.org/docs/app/api-reference/functions/use-router) re-render
> server components and merge a fresh RSC payload, keeping client-side state as it was, so none of
> them reaches SWR's entries. Only `mutate()` or SWR's own revalidation refreshes those, and a page
> split across both caches has to invalidate both.

## <a id="choosing"></a>16.4 Choosing the layer

| The data is…                                    | Use                                                                                                                          | Example                                              |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| **Needed at first render, personalized**        | `cache()` in the server data layer                                                                                           | program detail, user profile, permissions            |
| **Needed at first render, shared across users** | `"use cache"` + `cacheLife`/`cacheTag`                                                                                       | templates, org lists, filter options, reference data |
| **Born from an interaction**                    | SWR / React Query shared hook                                                                                                | search-as-you-type results, autocomplete             |
| **Live / polling**                              | SWR with `refreshInterval`                                                                                                   | job status, notifications badge                      |
| **Changed by a mutation**                       | Action + [`revalidateTag`](https://nextjs.org/docs/app/api-reference/functions/revalidateTag) (server) / `mutate()` (client) | everything above, after a write                      |

## <a id="extends-fetch"></a>16.5 How Next.js extends fetch

One thing that trips people up: `fetch` on the server does not behave like `fetch` in the browser.
Next.js replaces the global `fetch` with an extended version that adds two of the layers above
directly to the call. **`Next.js`** **`Critical`** First, it **deduplicates identical requests
within a single render**: two components that `fetch` the same URL with the same options during one
pass share one request. Second, it wires the call into the **Data Cache**, a persistent,
cross-request store you control through the `cache` and `next` options.

**`data/stats.ts`** ✓

```tsx
export async function getPublicStats() {
  const res = await fetch(`${API_URL}/stats`, {
    // Cache the result and treat it as fresh for an hour.
    next: { revalidate: 3600, tags: ['stats'] },
  });
  return res.json();
}

// Personalized or always-fresh reads opt out explicitly.
export async function getLiveQueue() {
  const res = await fetch(`${API_URL}/queue`, { cache: 'no-store' });
  return res.json();
}
```

> Next reads the options off `fetch` itself: this response is cached across requests and tagged, so
> a mutation can invalidate exactly this data later.

This is why a blanket `export const dynamic = "force-dynamic"` plus `no-store` everywhere
([§22](22-anatomy-client-first-app.md#pattern-7)) is so costly: it tells this extended `fetch` to
skip the Data Cache on every call, throwing away a layer the framework hands you for free. The habit
to build is the inverse: cache by default with a declared `revalidate` and `tags`, and reach for
`no-store` only where the data is genuinely per-request. When you call through the database or an
SDK instead of `fetch`, you don't get this automatically, which is exactly why [§16.2](#server)'s
`cache()` and `"use cache"` exist to fill the gap.

## <a id="swr-depth"></a>16.6 SWR, in more depth

On the client, the whole model rests on one idea: **the key is the identity of the data.** Two
components that pass the same key read the same cache entry; a component that passes `null` as its
key makes no request at all. Everything else (deduplication, revalidation, mutation) hangs off that
key.

**`hooks/useJobStatus.ts`** ✓

```tsx
'use client';
import useSWR from 'swr';

export function useJobStatus(jobId: string | null) {
  return useSWR(
    // A null key disables the request until we actually have an id.
    jobId ? `jobs/${jobId}` : null,
    fetcher,
    {
      // Poll while the job runs; the last value stays visible between polls.
      refreshInterval: 3000,
      // Collapse duplicate requests for this key inside a 2s window.
      dedupingInterval: 2000,
    },
  );
}
```

The revalidation triggers are the reason SWR feels alive without any manual wiring: by default it
refetches on window focus and on network reconnect, plus on whatever `refreshInterval` you set.
Crucially, **it never blanks the existing content to do so.** The stale value stays on screen while
the new one loads, and swaps in when it arrives. That is the stale-while-revalidate contract, and it
is the client-side echo of the loading doctrine in [§11](11-suspense-streaming.md#refetch):
revalidation is shown alongside content, never in place of it.

Writes go through `mutate`, which is the client mirror of `revalidateTag`: instead of calling a
parent back to refetch, you tell the cache that a key is stale and every reader of that key updates
itself. Passing new data to `mutate` paints it optimistically and revalidates in the background,
which pairs naturally with [§23's `useOptimistic`](23-new-primitives.md#use-optimistic) for
action-driven writes.

### <a id="swr-vs-query"></a>SWR vs TanStack Query

Both libraries are excellent, and it's worth being plain about that before stating a preference.
[TanStack Query](https://tanstack.com/query/latest) is the more popular one (roughly 12 million
weekly downloads to SWR's 5 as of this writing, and growing faster) and the more _powerful_ one: a
dedicated `useMutation` hook with built-in optimistic updates and rollback, query invalidation
primitives, infinite-query and pagination helpers, and first-class devtools. It is fully App Router
compatible (its hydration setup takes a little more ceremony than SWR's), and for a client-heavy app
where the browser cache _is_ the data layer, it is the stronger tool and the one general-audience
comparisons rightly recommend.

But notice that the question here is narrower than "SWR vs TanStack Query" in the abstract, because
in this architecture **neither library is the primary way data gets fetched**. **`Next.js`**
**`Very important`** The server owns first-paint data, mutations flow through server actions with
`revalidateTag` ([§5.8](05-client-server-boundaries.md#server-actions)), and optimism is
`useOptimistic`. Client fetching is reserved for the cases where server rendering is genuinely
impossible ([§16.7](#when-client): data born from an interaction, opened on demand, or polled live).
So the two libraries should be judged against that deliberately small job, not against the needs of
an app they'd be carrying alone.

Judged that way, [SWR](https://swr.vercel.app) gets the nod, mildly, for fit and alignment rather
than quality. Its small surface matches the small job (the §16.7 cases are exactly what it covers,
with little machinery left unused), it costs about 4 KB gzipped against TanStack Query's ~13 KB
([§8](08-bundle-size-code-splitting.md)'s budget thinking), and it is built by Vercel with Next in
mind: its defaults are designed against the App Router's behavior, its releases track Next's, and
the Next.js docs use it in their own client-fetching examples. None of that makes SWR fundamentally
better suited; both work well here, and a team that already knows TanStack Query deeply, or
genuinely needs its client-side mutation machinery, loses little by choosing it. The preference is
architectural: a small library for a small, deliberate role.

## <a id="when-client"></a>16.7 When client fetching is the right tool

Server-first does not mean the client never fetches. It means client fetching is a _deliberate_
choice for the cases that genuinely call for it, not the default for everything. **`React`**
**`Very important`** Those cases have a clear signature: the data is **not needed at first paint**,
and it is **born from an interaction, a poll, or rapidly-changing client state.**

- **Data that only exists after an interaction:** search-as-you-type results, autocomplete
  suggestions, a filter applied in the browser. There is nothing to render on the server because the
  input hasn't happened yet.
- **Content inside a dialog, drawer, or sheet** that isn't part of the main page and is opened on
  demand. It isn't in the first paint, so loading it when the panel opens is correct, not a smell.
- **Live or polling data:** a job status, a notifications badge, anything that changes while the
  user watches it.

The dialog case is the one worth showing, because it is the clean inverse of the God component: the
panel and its data are both loaded only when needed.

**`components/programs/RowActions.tsx`** ✓

```tsx
'use client';
import { useState } from 'react';
import dynamic from 'next/dynamic';

// The drawer and its data are both born from the interaction: loaded on open.
const DetailsDrawer = dynamic(() => import('./DetailsDrawer').then(m => m.DetailsDrawer));

export function RowActions({ id }: { id: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button onClick={() => setOpen(true)}>Details</Button>
      {/* DetailsDrawer calls useDetails(id), a shared SWR hook, once mounted. */}
      {open && <DetailsDrawer id={id} onClose={() => setOpen(false)} />}
    </>
  );
}
```

And the drawer itself, stubbed to the shape that matters:

**components/programs/DetailsDrawer.tsx - born from the click, fetches for itself** ✓

```tsx
'use client';
import { useDetails } from '@/hooks/useDetails';

export function DetailsDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  // The shared SWR hook (§16.3): useSWR(`programs/${id}/details`, fetcher).
  const { data, error, isLoading } = useDetails(id);
  return (
    <Drawer onClose={onClose}>
      <DrawerTitle>Program details</DrawerTitle>
      {isLoading && <DetailsSkeleton />}
      {error && <DrawerError message="Couldn't load the details." />}
      {data && <DetailsBody details={data} />}
    </Drawer>
  );
}
```

> The component mounts only after the click, so the SWR request starts at the exact moment the user
> asks for the content: nothing about it touches the first paint. Loading, error, and data states
> all live inside the panel, and because the hook is the shared one from [§16.3](#client), a second
> open (or any other component asking the same question) hits the cache instead of the network. This
> drawer showing its own skeleton is fine by [§11](11-suspense-streaming.md)'s rules: the panel is
> the container, and the content was never known.

The test is the one from [§9.7](09-server-resolvable-state.md#client-state), applied to data: if the
content is part of what the page _is_, the server should fetch it; if it is something the page
_does_ in response to the user, a client hook is the right home. The failure mode client-first apps
fall into is the first kind masquerading as the second: a whole page's primary data loaded
client-side as if it were interaction-born, when it was the page all along.

## <a id="cache-config"></a>16.8 Cache configuration that can't apply

The most frustrating caching bug is the configuration that looks right and does nothing.
**`Next.js`** **`Very important`** Three versions recur. A page exports `revalidate = 3600` while a
parent segment forces dynamic rendering, so the page is rendered per request regardless. A custom
HTTP client (an SDK, an axios instance, a hand-rolled wrapper) is used for every call, so the
extended `fetch` from [§16.5](#extends-fetch) never runs and none of its options mean anything. And
whole trees are forced dynamic because one leaf reads a cookie, so data that is identical for every
user is fetched again for each of them.

The fix is to make the decision **per data source**, at the data layer, instead of per route. Shared
data that changes on known events gets `"use cache"` with a `cacheTag` and a `cacheLife`, whatever
client library fetches it underneath; per-user data stays uncached and is rendered inside a Suspense
boundary ([§11.8](11-suspense-streaming.md#static-shell)). With `cacheComponents` enabled, the
segment-level switches (`dynamic`, `revalidate`, `fetchCache`) are replaced by exactly this model,
which removes the possibility of the two disagreeing.

## <a id="cache-keys"></a>16.9 Let the cache build the key

Hand-built cache keys are a quiet source of wrong data. **`Next.js`** **`Critical`** With
`unstable_cache` the arguments are part of the key, but a value the cached function reads from its
closure is not, so per-user data can end up cached under a key shared by everyone. The same query
also tends to get cached under several different keys by different callers, so invalidating one
leaves the others stale.

**✕ A closure the key never sees**

**`lib/dashboard.ts`** ✕

```tsx
export async function getDashboard() {
  const { userId } = await verifySession();
  return unstable_cache(
    // userId is captured, not an argument:
    // every user shares one cache entry
    () => db.dashboard.forUser(userId),
    ['dashboard'],
  )();
}
```

> The first user to load the page decides what everyone sees.

**✓ Arguments are the key**

**`lib/dal/dashboard.ts`** ✓

```tsx
async function dashboardFor(userId: string) {
  'use cache';
  cacheTag(`dashboard-${userId}`);
  cacheLife('minutes');
  return db.dashboard.forUser(userId);
}

export async function getDashboard() {
  const { userId } = await verifySession();
  return dashboardFor(userId);
}
```

> The session is read outside the cache; the cached function receives the user as an argument, so
> the key includes it by construction.

Tag by entity rather than by caller ([§18.3](18-state-management.md#mutations)), keep one data-layer
function per resource so there is one key per query ([§19.4](19-network-boundary.md#dal)), and use
React's `cache()` when all you want is per-request dedupe, since it shares nothing across requests
and so can't leak.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                  | Scope         | Importance           |
| ----------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| All server data access lives in **a dedicated data layer, wrapped in `cache()`**, marked `server-only`.                                               | **`Next.js`** | **`Critical`**       |
| Shared, non-personalized data is **cached cross-request with `"use cache"`** and tagged for invalidation.                                             | **`Next.js`** | **`Very important`** |
| Client fetching goes through **shared SWR/React Query hooks with canonical keys**; never raw fetch in components or effects.                          | **`React`**   | **`Critical`**       |
| Mutations **invalidate rather than orchestrate**: tags and `mutate()`, not callbacks and refetchAll.                                                  | **`Next.js`** | **`Critical`**       |
| **Decide caching per data source**, at the data layer; never rely on segment config a parent can override or on options a custom HTTP client ignores. | **`Next.js`** | **`Very important`** |
| **Let `"use cache"` build the key from arguments**; read the session outside the cached function and pass the user in.                                | **`Next.js`** | **`Critical`**       |

> **Where to go deeper**
>
> [React: `cache()`](https://react.dev/reference/react/cache) ·
> [Next.js: Caching](https://nextjs.org/docs/app/getting-started/caching) ·
> [Next.js: Migrating to Cache Components](https://nextjs.org/docs/app/guides/migrating-to-cache-components)
> · [Next.js: `router.refresh()`](https://nextjs.org/docs/app/api-reference/functions/use-router) ·
> [SWR docs](https://swr.vercel.app). Full list in [§24](24-references.md).

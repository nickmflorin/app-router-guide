[← Contents](index.md)

_Chapter 22 · Part E: Applied_

# Anatomy of a Client-First App

_Everything before this chapter was the model. This chapter is the mirror: the composite portrait of
an App Router codebase that is really a client-side SPA, the eight patterns that define it, how to
measure them in your own repo, and where in this guide each fix lives._

## <a id="why"></a>22.1 Why look at the anti-pattern whole

The question worth answering about any App Router codebase is how far its actual usage diverges from
the model React 19 and the App Router require in order to work well. Not the model this guide
prefers; the model the platform is built on. Deviating from it does not produce a
different-but-valid architecture, it produces an application the framework cannot help: no
streaming, no caching, no stability, with the costs compounding page by page
([§1](01-introduction.md#direction)). The patterns below are drawn from real production codebases,
and they almost never appear alone. Seeing them together, as one recognizable shape, is what makes
them diagnosable: once you can name the shape, you can measure how much of it your repo has and
prioritize the fixes by impact instead of by vibes. Every pattern points back at the chapter that
covers the correct approach.

> **Read this in the spirit it's written**
>
> This chapter is deliberately not bashful, and it is just as deliberately not a critique of
> anyone's work. Every pattern it documents was the industry-default way React was written for a
> decade, and all of it "works": pages render, demos pass, sprints close. The reason to write it
> down anyway is that these problems do not stay the same size. Every new page copies the patterns
> of the page before it, and every hook built around a client-side fetch becomes a dependency of the
> next feature. The gaps compound the longer they go unaddressed, and the cost of fixing them is the
> cheapest it will ever be right now. The focus is on the gaps because the gaps are the work.

## <a id="verdict"></a>22.2 The shape: an SPA wearing the App Router

**The app uses the App Router, but it runs as a client-side SPA.** The Next server is used almost
exclusively to serve an empty shell and proxy API calls; nearly all data fetching, authorization,
and loading-state management happens client-side, after hydration. In the vocabulary of
[§2](02-goals.md): almost nothing is treated as knowable at first render, so nearly everything a
page shows is delivered as the unknown, with all the machinery (spinners, effects, hand-rolled
loading flags) that [§3](03-mental-model.md) describes as the old model's tax.

```mermaid
flowchart TB
  subgraph TD["Today: the browser assembles the page"]
    direction TB
    t1("Browser requests /programs/42<br/>the user is waiting from here · round trip 1"):::neutral
    t1 --> t2("Server returns an empty shell<br/>no content in the HTML, just a bundle"):::amber
    t2 --> t3("Bundle downloads, React hydrates<br/>effects fire only after mount"):::amber
    t3 --> t4("fetch('/api/proxy/programs/42')<br/>route handler adds a hop upstream · round trips 2 + 3"):::amber
    t4 --> t5("Data arrives, content renders<br/>first content: after 3 round trips + hydration"):::red
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style TD fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart TB
  subgraph MO["The model: the server sends the page"]
    direction TB
    m1("Browser requests /programs/42<br/>one round trip, one hop"):::neutral
    m1 --> m2("Async server component runs<br/>calls the upstream API directly"):::blue
    m2 --> m3("HTML streams, content included<br/>client JS only for interactive leaves"):::green
    m3 --> m4("First content: in the first response"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style MO fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The representative trace: a 5-line server `page.tsx` hands off to a `"use client"` page whose
> children fetch through a proxy route after hydration. The same request, made by an async server
> component ([§4](04-ssr.md)), is one hop and arrives as HTML.

Importantly, none of this is usually imposed by the infrastructure. Whatever the proxy does to
authenticate (turning a session cookie into a Bearer header, say) works identically inside a server
component, because the server component receives the same cookie. The client-fetch architecture is
**a choice, not a constraint**, which is exactly why it is fixable.

## <a id="numbers"></a>22.3 Measuring it in your own codebase

The shape is easy to quantify, and quantifying it is the fastest way to turn a vague sense that "the
app feels slow" into a prioritized list. Most of these counts are a single search away. The
right-hand column is what the same count tends to look like in a codebase that follows the model.

| Signal                       | How to count it                                         | Client-first app                       | Server-first app                         |
| ---------------------------- | ------------------------------------------------------- | -------------------------------------- | ---------------------------------------- |
| **Client pages**             | `page.tsx` files that start with `"use client"`         | most of them                           | almost none                              |
| **Async server pages**       | `export default async function` in `page.tsx`           | zero, or only ones that await `params` | most pages that read data                |
| **"use client" share**       | directive files / total source files                    | above half                             | a minority, mostly leaves                |
| **useEffect**                | call sites, especially ones that call `fetch` or `set*` | hundreds                               | a handful (subscriptions, DOM sync)      |
| **Proxy route handlers**     | `route.ts` files that only forward to another API       | one per upstream endpoint              | webhooks and third-party callbacks only  |
| **loading / error files**    | `loading.tsx` and `error.tsx` per route segment         | rare or absent                         | every segment that awaits data           |
| **Suspense**                 | `<Suspense>` boundaries, and what they wrap             | only around `useSearchParams`          | around streamed server data              |
| **Server actions / caching** | `"use server"`, `"use cache"`, `cache()`, `revalidate`  | zero                                   | present wherever data is read or mutated |

> **The zeroes are the headline**
>
> The most telling numbers are the ones that come back empty: **zero server actions**
> ([`"use server"`](https://react.dev/reference/rsc/use-server)), **zero caching primitives**
> ([`"use cache"`](https://nextjs.org/docs/app/getting-started/caching), `revalidate`,
> [`React.cache()`](https://react.dev/reference/react/cache)), and every `<Suspense>` present only
> to silence the
> [`useSearchParams`](https://nextjs.org/docs/app/api-reference/functions/use-search-params) build
> error ([§5.6](05-client-server-boundaries.md#searchparams-boundary)), not to stream. When those
> come back empty, the server side of the stack, Part A and Part B of this guide in their entirety,
> is essentially unused.

## <a id="findings"></a>22.4 The eight patterns

Eight patterns, each with what it looks like in practice and a pointer to the chapter that covers
the correct approach. They are listed roughly in the order they cause each other.

### <a id="pattern-1"></a>✕ Pattern 1: All data fetching is client-side, through a self-hosted proxy

The app has dozens of route handlers under `app/api/`, all pass-through proxies that forward to an
upstream API, typically converting an auth cookie to a Bearer header. Every service call points at
`/api/proxy`, so every read travels browser to Next server to upstream API: an extra network hop per
request, and the server never uses any of that data to render. The hand-rolled variant is no better:
a dozen hooks, each duplicating `useState` + `useEffect` + manual `isLoading`/`error`/`refetch`,
with no dedupe layer, so remounting any page refetches everything.

**app/api/proxy/[...path]/route.ts + a client hook** ✕

```tsx
/* The route handler only forwards. The server
   never renders with what passes through it. */
export async function GET(req, { params }) {
  const token = (await cookies()).get('session')?.value;
  return fetch(`${API_URL}/${params.path.join('/')}`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: 'no-store',
  });
}

('use client');
export function usePrograms() {
  const [data, setData] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // browser → Next server → upstream API, after hydration
  useEffect(() => {
    fetch('/api/proxy/programs')
      .then(res => res.json())
      .then(setData)
      .catch(setError)
      .finally(() => setIsLoading(false));
  }, []);

  return { data, isLoading, error };
}
```

> One extra hop per read, and the same three pieces of state re-declared in every hook.

**Where the fix lives:** page-level reads become async server components calling the upstream API
directly ([§4](04-ssr.md)), through a `server-only` data access layer
([§19.4](19-network-boundary.md#dal)) with request-level dedupe
([§16.2](16-dedupe-caching.md#server)). Handlers survive only for fetches that are genuinely born in
the browser ([§19.7](19-network-boundary.md#client-fetching)).

### <a id="pattern-2"></a>✕ Pattern 2: "use client" pulls whole subtrees across the boundary instead of leaves

The directive sits at page and layout level, usually just to call
`useParams`/`useSearchParams`/`useRouter`: values a server page receives as props
([§9.2](09-server-resolvable-state.md#url-state)). The worst cases are **client layouts**, which
force everything below them client-side; a typical one fetches `/users/me` after hydration just to
render a first name the server already has via the auth cookie. Read-mostly views of several hundred
lines ship as client JS end to end, when only their filter strips and buttons need interactivity.

**`app/(app)/layout.tsx`** ✕

```tsx
'use client';

/* A client layout: every page below it now
   ships as client JS, whatever it contains. */
export default function AppLayout({ children }) {
  const params = useParams();
  const [user, setUser] = useState(null);

  // fetched after hydration, for a first name the
  // server could read from the session cookie
  useEffect(() => {
    fetch('/api/proxy/users/me')
      .then(res => res.json())
      .then(setUser);
  }, []);

  return (
    <Shell orgId={params.orgId} userName={user?.firstName}>
      {children}
    </Shell>
  );
}
```

> The directive is here for one hook and one fetch; the cost is the whole subtree.

**Where the fix lives:** pages and layouts stay server, interactivity is isolated into leaf client
components ([§5](05-client-server-boundaries.md)), and treating every `"use client"` as a cost to
justify is the habit that keeps it that way ([§1](01-introduction.md#stakes)).

### <a id="pattern-3"></a>✕ Pattern 3: useEffect used for fetching, mutations, and prop-syncing

The usual suspects: fetch-in-effect with hand-rolled state _next to an installed React Query_; a
hand-written React Query (a `useState`+`useEffect` fetch with a module-level in-flight-promise
dedupe workaround); a **mutation fired from an effect** (a verify-email POST, say, with a `useRef`
guard against StrictMode double-invoke, for a token that should be verified server-side and rendered
as plain HTML); and prop-to-state sync effects across sibling dialogs, often carrying an
eslint-disable to permit them. The reset-key pattern tends to appear in exactly one file: the team
knows the right tool and applies it inconsistently.

**verify-email/page.tsx + edit-dialog.tsx** ✕

```tsx
'use client';
export default function VerifyEmailPage() {
  const token = useSearchParams().get('token');
  const hasFired = useRef(false);

  // a mutation fired from an effect, with a ref
  // guard against the StrictMode double-invoke
  useEffect(() => {
    if (hasFired.current) return;
    hasFired.current = true;
    fetch('/api/proxy/verify-email', {
      method: 'POST',
      body: JSON.stringify({ token }),
    });
  }, [token]);

  return <Spinner />;
}

export function EditDialog({ program }) {
  const [name, setName] = useState(program.name);

  // prop-to-state sync: the dialog shows stale
  // state for a render, then corrects itself
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => setName(program.name), [program.id]);
}
```

> Two different jobs, neither of which is what an effect is for.

**Where the fix lives:** initial data moves to server components ([§4](04-ssr.md)), client-side
needs go through one shared data layer ([§16.3](16-dedupe-caching.md#client)), mutations become
server actions ([§5.7](05-client-server-boundaries.md#self-contained)), and React's own
[You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect) is the canon
for everything else.

### <a id="pattern-4"></a>✕ Pattern 4: Authorization decided in the browser

An admin subtree is gated by a client component that fetches `/users/me/status` in an effect and
toggles state, showing a spinner while deciding, per mount, with a round trip. There is no
`middleware.ts`; auth lives in the proxy handlers, so unauthenticated users get a full page render
before any 401. Authorization is server-resolvable state in the purest sense: the request carries
the cookie, so the server can decide before anything renders.

**`components/admin-gate.tsx`** ✕

```tsx
'use client';

export function AdminGate({ children }) {
  const [isAllowed, setIsAllowed] = useState(null);
  const router = useRouter();

  // The page has already rendered and shipped.
  // Only now does the browser ask whether this
  // user was allowed to see it.
  useEffect(() => {
    fetch('/api/proxy/users/me/status')
      .then(res => res.json())
      .then(status => {
        if (!status.isAdmin) router.replace('/');
        setIsAllowed(status.isAdmin);
      });
  }, [router]);

  if (isAllowed === null) return <Spinner />;
  return isAllowed ? children : null;
}
```

> A spinner and a round trip on every mount, to answer a question the request cookie already
> answers.

**Where the fix lives:** authorization in the data access layer, checked next to every read and
mutation, with `redirect()`/`notFound()`/`forbidden()` on the server
([§19.4](19-network-boundary.md#dal)), plus a thin proxy for the coarse "signed in at all?" redirect
([§19.8](19-network-boundary.md#proxy)).

### <a id="pattern-5"></a>✕ Pattern 5: No streaming, no route-level loading or error boundaries

Most routes, often including the highest-traffic surfaces, have **no
[loading.tsx](https://nextjs.org/docs/app/api-reference/file-conventions/loading) or
[error.tsx](https://nextjs.org/docs/app/api-reference/file-conventions/error)**. Every loading state
is a hand-rolled `isLoading` conditional; every error path falls through to `global-error.tsx` or a
blank crash. No `<Suspense>` streams server data anywhere, and the odd one that exists may render
with no fallback at all.

**app/programs/page.tsx (no loading.tsx, no error.tsx beside it)** ✕

```tsx
'use client';

export default function ProgramsPage() {
  const { data, isLoading, error } = usePrograms();

  /* Hand-rolled loading and error states, written
     again on every page. Nothing streams, and
     anything thrown lands in global-error.tsx. */
  if (isLoading) return <Spinner />;
  if (error) return <p>Something went wrong.</p>;

  return <ProgramTable programs={data} />;
}
```

> The framework has a file for each of these branches; the page re-implements both.

**Where the fix lives:** containers reserve the space ([§10](10-containers-content-shifting.md)),
Suspense boundaries and route-level `loading`/`error` files own every loading state
([§11](11-suspense-streaming.md)).

### <a id="pattern-6"></a>✕ Pattern 6: Structural waterfalls

Dependency chains are serialized on the client: fetch the profile, read an organization id out of
it, then enable the dashboard query. Count the **`enabled:`-gated dependent queries** in a
client-first app and the number is routinely in the dozens, each one a client round trip that a
server component would resolve in a single pass with `Promise.all`. Workarounds accumulate around
them, such as a `consistencyToken` search param to get read-your-writes after a create: a problem
[`revalidatePath`](https://nextjs.org/docs/app/api-reference/functions/revalidatePath) plus server
actions solve natively.

**`dashboard/page.tsx`** ✕

```tsx
'use client';

export default function DashboardPage() {
  /* Three round trips, each one waiting for the
     one before it to land in the browser. */
  const { data: profile } = useQuery({
    queryKey: ['profile'],
    queryFn: getProfile,
  });

  const orgId = profile?.organizationId;
  const { data: org } = useQuery({
    queryKey: ['org', orgId],
    queryFn: () => getOrganization(orgId),
    enabled: !!orgId,
  });

  const { data: stats } = useQuery({
    queryKey: ['stats', org?.planId],
    queryFn: () => getStats(org.planId),
    enabled: !!org,
  });
}
```

> Every enabled: is a dependency resolved over the network instead of on the server.

**Where the fix lives:** parallel fetching and minimized fetch dependencies
([§14.2](14-blocking-requests.md#parallel)); invalidate-don't-orchestrate for the post-mutation
refresh ([§16.2](16-dedupe-caching.md#server)).

### <a id="pattern-7"></a>✕ Pattern 7: Caching opted out globally, then never replaced

The root layout sets `export const dynamic = "force-dynamic"` (often just to read boot-time env),
and every fetch is `no-store`. That opts the app out of static rendering, partial prerendering, and
the data cache, while the server also fetches nothing. The only cache anywhere is a client library's
in-memory `staleTime`, which evaporates on every full page load.

**app/layout.tsx + lib/api.ts** ✕

```tsx
// app/layout.tsx: one line, and no route in the
// app can be static or partially prerendered
export const dynamic = 'force-dynamic';

// lib/api.ts: every request skips the data cache
export function api(path) {
  return fetch(`${API_URL}${path}`, { cache: 'no-store' });
}

// the only cache left lives in browser memory and
// is gone on the next full page load
const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 60_000 } },
});
```

> Every server-side cache layer switched off, with nothing put in its place.

**Where the fix lives:** scope `force-dynamic` to what needs it and restore the layers deliberately:
`cache()` per request, `"use cache"` across requests ([§16](16-dedupe-caching.md)).

### <a id="pattern-8"></a>✕ Pattern 8: App Router features missing entirely

No [parallel routes](https://nextjs.org/docs/app/api-reference/file-conventions/parallel-routes), no
[intercepting routes](https://nextjs.org/docs/app/api-reference/file-conventions/intercepting-routes),
anywhere, despite many drawer and sheet flows that are pure client state and not URL-addressable
([§9.3](09-server-resolvable-state.md#tabs)). No server actions despite dozens of form mutations. No
`not-found.tsx` outside the roots. These are not exotic extras; they are the primitives Part B and
[§23](23-new-primitives.md) are about, and their absence is why the app re-implements what the
framework provides.

**`programs/program-list.tsx`** ✕

```tsx
'use client';

export function ProgramList({ programs }) {
  /* The drawer is client state: no URL, so no
     deep link, no back button, gone on refresh. */
  const [openId, setOpenId] = useState(null);

  // a form mutation by hand, where a server
  // action would do
  async function handleSubmit(event) {
    event.preventDefault();
    await fetch('/api/proxy/programs', {
      method: 'POST',
      body: JSON.stringify(readForm(event.target)),
    });
    router.refresh();
  }

  return (
    <>
      <Rows programs={programs} onOpen={setOpenId} />
      {openId && <ProgramDrawer id={openId} onSubmit={handleSubmit} />}
    </>
  );
}
```

> An intercepting route and a server action, both rebuilt from useState and fetch.

**Where the fix lives:** parallel routes and `default.tsx`
([§14.3](14-blocking-requests.md#parallel-routes)), server actions
([§5.7](05-client-server-boundaries.md#self-contained), [§23](23-new-primitives.md)).

## <a id="chain"></a>22.5 How the patterns cause each other

The eight patterns read like a list, but in a real codebase they are usually one chain, and seeing
the chain is what makes the fix order obvious. It starts with a single decision: **the browser is
made the API client**. Everything after follows.

1. Because the browser calls the API, **the access token has to live in the browser**
   ([§19.3](19-network-boundary.md#credentials)).
2. Because data arrives in the browser, it is kept in **client stores**, usually several of them
   ([§18.1](18-state-management.md#copies)).
3. Because there are copies, **every mutation must patch every store by hand**, and
   `router.refresh()` and reloads fill the gaps ([§18.3](18-state-management.md#mutations)).
4. Because the stores and their providers are client-side, **pages and layouts go client** (Pattern
   2).
5. Because rendering happens in the browser, **caching and streaming have nothing to work on**
   (Patterns 5 and 7).
6. Because callers are already client components, **shared UI is designed around callbacks and
   `router.push`** ([§20.2](20-component-library-design.md#links)), which pushes the client boundary
   higher still.

Read in reverse, the chain is the path out. Move the first link (reads and writes onto the server,
behind a data layer that holds the credentials) and each later link loses its reason to exist: there
is nothing to copy into a store, nothing to patch after a mutation, no reason for a page to be a
client component, and no caller that needs a callback.

## <a id="path"></a>22.6 The path out

The fixes are ordered so that each one makes the next cheaper: server reads make leaf boundaries
natural, leaf boundaries make streaming possible, streaming makes the hand-rolled state deletable.

| #   | Fix                                                                                                                                                                                                                                                                                                                | Chapter                                                                   |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------- |
| 1   | **Convert page-level reads to async server components**, starting with the highest-traffic detail pages and dashboards. Fetch upstream APIs directly with the cookie, `Promise.all` for parallel loads.                                                                                                            | [§4](04-ssr.md), [§14](14-blocking-requests.md)                           |
| 2   | **Push "use client" to the leaves.** Pages and layouts server by default; params and searchParams via props, not hooks. De-clientify client layouts first: they drag everything below them to the client.                                                                                                          | [§5](05-client-server-boundaries.md), [§9](09-server-resolvable-state.md) |
| 3   | **Add loading.tsx and error.tsx per segment** and stream with `<Suspense>`, then delete the hand-rolled `isLoading`/`error` state they replace.                                                                                                                                                                    | [§10](10-containers-content-shifting.md), [§11](11-suspense-streaming.md) |
| 4   | **Move authorization and credentials server-side:** guard components become checks in the data access layer, tokens stay behind an opaque session, and the proxy only does the coarse sign-in redirect.                                                                                                            | [§19](19-network-boundary.md)                                             |
| 5   | **Kill fetch-in-useEffect.** Server components for initial data; one client data paradigm (not three) for what genuinely loads client-side; the `key` prop instead of prop-sync effects; server actions plus `updateTag` instead of the `consistencyToken` workaround; retire client stores that hold server data. | [§18](18-state-management.md), [§16.3](16-dedupe-caching.md#client)       |
| 6   | **Restore caching deliberately:** scope `force-dynamic` to what needs it, `cache()` for per-request dedupe, `"use cache"` with tags for shared reference data.                                                                                                                                                     | [§16](16-dedupe-caching.md)                                               |
| 7   | **Fix the shared components** so the boundary stays low: navigation as links, data and elements instead of callbacks, CSS instead of viewport hooks.                                                                                                                                                               | [§20](20-component-library-design.md)                                     |

The most useful fact about this list: nothing on it requires new infrastructure. The same cookie,
the same upstream API, and the same auth setup work from a server component. It requires the
mental-model shift this guide exists to make, applied one page at a time, starting with the pages
users feel the most.

> **Where to go deeper**
>
> [Next.js: Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)
> · [Next.js: Fetching Data](https://nextjs.org/docs/app/getting-started/fetching-data) ·
> [React: You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect) ·
> [React: "use client"](https://react.dev/reference/rsc/use-client). Full list in
> [§24](24-references.md).

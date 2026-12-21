[← Contents](index.md)

_Chapter 19 · Part D: Own the Data_

# The Network Boundary

_One rule organizes everything about data access in the App Router: **the browser only ever talks to
your app.** Reads happen in server components, writes happen in server actions, and the rare fetch
that truly must start in the browser goes through a route handler you own. The external services
behind your app, and the credentials to reach them, never meet the browser at all._

## <a id="one-rule"></a>19.1 The browser only ever talks to your app

A client-first app treats the browser as the API client. Components call the backend directly:
GraphQL hooks, `fetch` in effects, cross-origin requests with a "public" key, while the server
renders an empty shell around them. **`Next.js`** **`Critical`** Everything this guide has built
(server rendering, streaming, the data cache, tag invalidation, request dedupe) sits on the server
side of the wire. A request that goes from the browser straight to someone else's server goes
_around_ all of it.

```mermaid
flowchart LR
  B1("browser:<br/>token + API client"):::amber
  E1("external API"):::amber
  S1("your server:<br/>an empty shell"):::gray
  B1 -->|"calls directly"| E1
  B1 -.-|"bypassed"| S1
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef gray fill:#f2f2f2,stroke:#c9c9c9,color:#666666
```

```mermaid
flowchart LR
  B2("browser"):::blue
  A2("your app:<br/>RSC · actions · route handlers"):::green
  E2("external API"):::teal
  B2 -->|"same origin"| A2
  A2 -->|"credentials"| E2
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef teal fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> Above, the server renders a shell and the browser does the data work itself, carrying the
> credentials to do it. Below, the browser makes same-origin requests only; your app holds the
> credentials and calls the external service from the server, where every caching and invalidation
> layer can see the request.

## <a id="what-it-costs"></a>19.2 What a browser-to-API call gives up

It is easy to think of client-side fetching as "the same data, fetched later". It is not the same
data path at all. Each layer below exists only on the server, and a request that never touches your
server can't use any of them. **`Next.js`** **`Critical`**

| Server-side layer               | What it does                                                                                                | Browser calling the API directly                     |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Server rendering                | Puts the data in the first byte of HTML ([§4](04-ssr.md)).                                                  | Spinner, then data after hydration.                  |
| Static shell and page cache     | Serves prerendered output, with dynamic holes streamed in ([§11.8](11-suspense-streaming.md#static-shell)). | Nothing to cache: the HTML has no data.              |
| Data cache, `"use cache"`       | Shares one result across requests and users ([§16](16-dedupe-caching.md)).                                  | Every browser asks the API again.                    |
| Tag invalidation                | Lets a mutation refresh every reader at once ([§18.3](18-state-management.md#mutations)).                   | Each client cache needs its own manual refetch.      |
| Request dedupe                  | Ten components asking the same question cost one request ([§16.2](16-dedupe-caching.md#server)).            | Only as good as the client library's key discipline. |
| Streaming and parallel fetching | Starts every read at once, at request time ([§14](14-blocking-requests.md)).                                | A waterfall that starts after hydration.             |
| Secrets and authorization       | Credentials and access checks stay where users can't read them.                                             | The token must live in the browser.                  |

The bundle pays too: the API client, the query documents and the cache runtime all ship to every
user. And because nothing above happened, the app usually ends up adding client stores to hold the
results, which is where [§18](18-state-management.md)'s drift problems begin.

## <a id="credentials"></a>19.3 Credentials stay on the server

If the browser calls the API, the browser needs the credentials. **`Next.js`** **`Critical`** That
one consequence is how upstream bearer tokens end up copied into the client-visible session object,
serialized into props, refreshed by client-side timers, and readable by any script on the page. With
one cross-site scripting bug, a stolen session cookie expires with the session; a stolen upstream
token works from anywhere until it expires.

**✕ The token travels to the browser**

**auth callback + a client hook** ✕

```tsx
// the upstream token is copied into the
// session the browser can read
session({ session, token }) {
  session.accessToken = token.accessToken;
  return session;
}

"use client";
export function useLearners() {
  const { data: session } = useSession();
  const auth = `Bearer ${session.accessToken}`;
  return useQuery(["learners"], () =>
    fetch(`${PUBLIC_API_URL}/learners`, {
      headers: { Authorization: auth },
    }).then((r) => r.json())
  );
}
```

> The credential is now application state in the browser, alongside everything that can read it.

**✓ An opaque session; the server attaches**

**`lib/dal/learners.ts`** ✓

```tsx
import 'server-only';

export async function getLearners() {
  const s = await verifySession();
  const res = await fetch(`${API_URL}/learners`, {
    headers: { Authorization: await bearer(s) },
  });
  if (!res.ok) throw new Error('learners failed');
  return (await res.json()).map(toLearnerDTO);
}
```

> The browser holds an HttpOnly session cookie that means nothing outside your app. The server
> resolves it to the upstream credential and returns a minimal DTO, not the raw upstream record.

This is the backend-for-frontend shape, and the App Router gives it to you for free: your Next.js
server _is_ the backend for your frontend. The same discipline applies to configuration. Anything
prefixed `NEXT_PUBLIC_`, and anything in the `env` block of `next.config`, is inlined into client
bundles at build time, so it is public by definition: never put a key there and call it a secret.
Keep server configuration in a module that starts with `import "server-only"`, read at runtime, and
keep the public configuration in a separate module so the two can't be mixed by accident.

**lib/config.server.ts and lib/config.public.ts** ✓

```tsx
// lib/config.server.ts: importing this from a client component is a build error
import 'server-only';
export const apiUrl = requireEnv('UPSTREAM_API_URL');
export const apiKey = requireEnv('UPSTREAM_API_KEY');

// lib/config.public.ts: safe anywhere, by construction
export const appName = process.env.NEXT_PUBLIC_APP_NAME;
```

> `server-only` turns "this must never reach the browser" from a code-review hope into a
> compile-time fact ([§5.5](05-client-server-boundaries.md#third-party)). A missing server variable
> should fail loudly at startup, never fall back to a hard-coded value in source.

## <a id="dal"></a>19.4 The data access layer: one function per resource

Once every read and write starts on the server, give them one home. **`Next.js`** **`Critical`** A
**data access layer** is a set of `server-only` modules with one function per resource that every
server component, action and route handler calls. It is where the session is verified, where
authorization is checked, where credentials are attached, where caching is declared, and where
upstream records are reduced to the DTOs the UI is allowed to see. The failure it prevents is the
one where the same entity is reachable through a GraphQL hook, a REST client, two route handlers and
a store, each with its own cache, its own error handling and its own idea of who may see it.

**`lib/dal/session.ts`** ✓

```tsx
import 'server-only';
import { cache } from 'react';

// Memoized per request: call it everywhere, pay once.
export const verifySession = cache(async () => {
  const id = (await cookies()).get('session')?.value;
  const session = id ? await sessions.lookup(id) : null;
  if (!session) redirect('/login');
  return { userId: session.userId, role: session.role };
});
```

**`lib/dal/programs.ts`** ✓

```tsx
import 'server-only';

// Shared by every user: cached, keyed by its arguments, tagged by entity.
export async function getCatalog(term: string) {
  'use cache';
  cacheTag('catalog');
  cacheLife('hours');
  return db.program.search(term);
}

// Per-user: verify first, and never cache under a shared key.
export const getMyEnrollments = cache(async () => {
  const { userId } = await verifySession();
  return db.enrollment.forLearner(userId);
});

// Authorize outside the cache, read inside it.
export async function getProgramForAdmin(id: string) {
  const { userId } = await verifySession();
  if (!(await canManage(userId, id))) forbidden();
  return toAdminDTO(await getProgramRecord(id));
}
```

> Three shapes cover almost every read. Shared data uses `"use cache"`, whose key is built from the
> function's arguments, so there is no hand-written key to get wrong
> ([§16.9](16-dedupe-caching.md#cache-keys)). Per-user data uses React's `cache()` for per-request
> dedupe only. Protected data checks access with the session on every call, then reads through a
> cached, tagged record function; the check is never inside the cache, because a cached function
> can't read cookies and must not decide who the user is.

Authorization belongs here, next to the data, rather than where the UI is drawn. A client guard that
renders and then redirects in an effect has already shipped what it was guarding. A check in a
layout doesn't protect the pages under it either: layouts don't re-render when you navigate between
their children, and server actions and route handlers never pass through them at all. When every
read calls the data layer and the data layer checks, the protection holds no matter which page,
action or handler asked. Use `redirect()`, `notFound()` or `forbidden()` from there, on the server
([§12.8](12-error-boundaries.md#route-contract)).

## <a id="reads"></a>19.5 Reads: render with the data, shaped for display

With a data layer in place, reads are just async server components calling it, in parallel
([§14](14-blocking-requests.md)), streamed behind Suspense where they are slow
([§11](11-suspense-streaming.md)), or started on the server and handed to a client leaf as a
promise. **`Next.js`** **`Very important`** The thing to watch for is the shape of the query.
Client-first apps grow N+1 patterns naturally, because each row component fetches its own detail:
fifty rows, fifty requests, all after hydration.

**✕ Every row fetches for itself**

**`LearnerRow.tsx`** ✕

```tsx
'use client';
export function LearnerRow({ learner }) {
  // one request per row, after hydration
  const { data } = useQuery(['progress', learner.id], () => fetchProgress(learner.id));
  return <Row learner={learner} percent={data?.percent} />;
}
```

> A roster of fifty learners is fifty-one requests, and the last row's progress bar fills in
> whenever its request happens to land.

**✓ One query shaped for the page**

**`roster/page.tsx`** ✓

```tsx
const [roster, progress] = await Promise.all([
  getRoster(programId),
  getProgressByLearner(programId), // batched
]);

return roster.map(l => <LearnerRow key={l.id} learner={l} percent={progress[l.id]} />);
```

> Two requests, started together on the server; `LearnerRow` becomes a plain component with no data
> dependency at all.

## <a id="actions"></a>19.6 Writes: every server action is a public endpoint

Server actions are the write path ([§5.10](05-client-server-boundaries.md#server-actions)), and the
most common misunderstanding about them is what `"use server"` means. It does not mean "keep this
code on the server". It means **"expose this function as an HTTP endpoint the browser can call"**.
**`Next.js`** **`Critical`** Anyone can call it, with any arguments, whether or not your UI ever
renders the button that calls it. (To keep a module off the client, use `import "server-only"`.)

So an action must do what any public endpoint does: derive identity from the session, never from its
arguments; validate its input; authorize the specific change; mutate; and declare what changed. An
action that takes a token, a base URL or an API key from its caller is worse than unauthenticated:
it lets anyone make your server send authenticated requests to a host of their choosing.

**✕ Trusts whatever the caller sends**

**`app/actions.ts`** ✕

```tsx
'use server';
export async function saveProgram(token: string, baseUrl: string, program: any) {
  const res = await fetch(`${baseUrl}/programs`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
    body: JSON.stringify(program),
  });
  // upstream error bodies go straight back
  return res.json();
}
```

> The caller picks the host and the credential, nothing is validated, and internal error details are
> echoed to whoever asked.

**✓ Identify, validate, authorize, mutate**

**`app/programs/actions.ts`** ✓

```tsx
'use server';
const Input = z.object({
  id: z.string(),
  title: z.string().min(1).max(120),
});

export async function saveProgram(raw: unknown) {
  const { userId } = await verifySession();
  const input = Input.safeParse(raw);
  if (!input.success) return { error: 'Invalid' };
  const { id } = input.data;
  if (!(await canManage(userId, id))) forbidden();

  await programs.update(input.data);
  updateTag(`program-${id}`);
  return { ok: true };
}
```

> Identity comes from the session, the host and credentials from server config, and the caller gets
> a small result value, not an upstream error.

Two more habits follow from "public endpoint". Expensive actions and handlers deserve rate limits
like any other endpoint. And actions are for writes: they run one at a time per client and are
always POSTs, so using them to load data (a list for a dropdown, a page of results) gives up caching
and parallelism for no benefit. Reads belong in server components, or in a route handler when the
browser has to start them.

## <a id="client-fetching"></a>19.7 When the browser must fetch, it fetches from you

Some data genuinely has to be requested from the browser
([§16.7](16-dedupe-caching.md#when-client)): results for what the user is typing right now, the next
page of an infinite list, a job status that changes while they watch. **`Next.js`** **`Critical`**
These are legitimate, and they still don't justify calling the external service from the browser.
The browser calls **your** route handler; the handler verifies the session, calls the data layer
(which holds the credentials and can cache), and returns a DTO.

**`app/api/learners/search/route.ts`** ✓

```tsx
import type { NextRequest } from 'next/server';

export async function GET(req: NextRequest) {
  const { userId } = await verifySession();
  const q = req.nextUrl.searchParams.get('q') ?? '';
  if (q.trim().length < 2) return Response.json([]);
  return Response.json(await searchLearners(userId, q));
}
```

**`components/learners/LearnerSearch.tsx`** ✓

```tsx
'use client';
import useSWR from 'swr';

export function LearnerSearch() {
  const [q, setQ] = useState('');
  const term = useDeferredValue(q);
  const key = term.length > 1 ? `/api/learners/search?q=${encodeURIComponent(term)}` : null;
  const { data } = useSWR(key, fetcher, { keepPreviousData: true });

  return (
    <Combobox value={q} onValueChange={setQ}>
      <SearchResults results={data ?? []} />
    </Combobox>
  );
}
```

> Same origin, no credentials in the browser, and the external search service is an implementation
> detail of `searchLearners`. Polling is the same shape with `refreshInterval`; infinite scroll
> renders the first page on the server and fetches the rest from a handler.

This is not the pass-through proxy from [§22](22-anatomy-client-first-app.md#pattern-1). That
anti-pattern is a handler that exists only to forward a token so the browser can load data the
server could have rendered. A handler earns its place when the request is genuinely born in the
browser, or when the caller is not your UI at all: a webhook, a partner integration, a mobile
client. For everything else there is a better path:

| The need                                    | The path                                                                                      |
| ------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Data that is part of what the page is       | Server component calls the data layer.                                                        |
| A user's write                              | Server action calls the data layer, then `updateTag`.                                         |
| Data born from typing, scrolling or polling | Client hook calls your route handler, which calls the data layer.                             |
| An external caller (webhook, integration)   | Route handler, authenticated for that caller; `revalidateTag(tag, "max")` if it changes data. |
| The browser calling the external service    | **Never.**                                                                                    |

## <a id="proxy"></a>19.8 The proxy is a thin gate

Next.js 16 renamed `middleware.ts` to `proxy.ts`, and the new name is a good description of the job:
a thin layer in front of every request. **`Next.js`** **`Very important`** It runs on every
navigation and every prefetch, so it is the wrong place for an application. Proxies that accumulate
hundreds of lines of entitlement rules, database lookups per request, path regexes that serve as the
real access control, and legacy redirect tables slow every request down and still leave route
handlers protected only by whether the matcher happened to cover them.

**`proxy.ts`** ✓

```tsx
import { NextResponse, type NextRequest } from 'next/server';

export function proxy(req: NextRequest) {
  // Optimistic only: is there a session at all? The data layer decides the rest.
  if (!req.cookies.has('session')) {
    return NextResponse.redirect(new URL('/login', req.url));
  }
}

export const config = {
  matcher: ['/((?!login|api/webhooks|_next|favicon.ico).*)'],
};
```

> The proxy makes a cheap, cookie-only redirect for signed-out users. Real authorization lives in
> the data layer ([§19.4](#dal)), and static redirects live in the `redirects` option of
> `next.config`.

One proxy habit deserves its own warning: injecting the pathname into a request header so layouts
can read it and look up their title or chrome from a central registry. Layouts don't re-render on
navigation between their children, so the header they read goes stale after the first soft
navigation, and reading headers forces the whole subtree to render dynamically. Per-route
configuration belongs with the route: pages receive `params`, metadata comes from
`generateMetadata`, and the rare piece of chrome that depends on the current path reads
`usePathname()` in a small client leaf.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                                                            | Scope         | Importance           |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| **The browser only ever talks to your app.** Never call an external service from client code.                                                                                                   | **`Next.js`** | **`Critical`**       |
| **Credentials never reach the browser**: opaque HttpOnly session, upstream tokens attached server-side, no secrets behind `NEXT_PUBLIC_` or the config `env` block.                             | **`Next.js`** | **`Critical`**       |
| **One `server-only` data access layer**, one function per resource: session, authorization, credentials, caching and DTOs all live there.                                                       | **`Next.js`** | **`Critical`**       |
| **Every server action is a public endpoint**: identity from the session, validated input, an authorization check, then mutate and `updateTag`. Never accept hosts, tokens or keys as arguments. | **`Next.js`** | **`Critical`**       |
| Browser-born fetches (search, polling, infinite scroll) go to **your** route handlers, which call the data layer.                                                                               | **`Next.js`** | **`Very important`** |
| Shape queries for the page: batch on the server, no per-row fetching.                                                                                                                           | **`React`**   | **`Very important`** |
| The proxy stays thin: an optimistic session redirect, nothing that queries data or decides entitlements.                                                                                        | **`Next.js`** | **`Very important`** |

> **Where to go deeper**
>
> Next.js docs: [Data Security](https://nextjs.org/docs/app/guides/data-security) ·
> [Authentication](https://nextjs.org/docs/app/guides/authentication) (the data access layer) ·
> [Route Handlers](https://nextjs.org/docs/app/api-reference/file-conventions/route) ·
> [proxy.ts](https://nextjs.org/docs/app/api-reference/file-conventions/proxy) ·
> [forbidden](https://nextjs.org/docs/app/api-reference/functions/forbidden). Full list in
> [§24](24-references.md).

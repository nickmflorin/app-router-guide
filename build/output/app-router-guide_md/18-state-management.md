[← Contents](index.md)

_Chapter 18 · Part D: Own the Data_

# State Management

_For a decade, "state management" in React meant choosing a client store and filling it with server
data. In the App Router that job is gone. The server already holds the data, renders it, caches it
and knows when it changed. This chapter is about letting it: reads happen in server components,
writes happen in server actions, freshness is declared with tags, and the client keeps only what the
server genuinely cannot know._

## <a id="copies"></a>18.1 Every copy is a liability

Start by counting. Pick one entity your app shows, say a learner's enrollment, and find every place
in the browser that holds a copy of it. In a client-first app the count is rarely one. A Redux slice
has it because a thunk fetched it. A normalized GraphQL cache has it because a different screen
queried it. A query library has it under a third key. A context provider holds the "current" one,
and a form has copied it into `useState` so the user can edit it. Each copy carries its own loading
flag, its own error state, its own idea of when it was last fetched, and its own invalidation story.
**`React`** **`Critical`**

Copies drift. The user withdraws from a program in one panel, and the dashboard counter, the sidebar
badge and the roster disagree for as long as it takes someone to notice. The fixes that follow are
always the same shape: a mutation dispatches three extra actions, refetches two named queries, calls
`router.refresh()` for good measure, and when that still misses a case, reloads the page. Teams that
live with this long enough build runtime "sync checkers" that compare stores against each other.
That is a database replication problem, and it has been rebuilt by hand in the browser.

**The server is the store.** Server-owned data has exactly one source of truth, and in the App
Router the framework already gives you the rest of a store around it: server components read it at
render, the data cache keeps it, cache tags name it, server actions change it and declare which tags
they touched, and the router streams the fresh result back. None of that needs a copy in the
browser.

```mermaid
flowchart LR
  subgraph CP["Five copies of one enrollment"]
    direction LR
    C1("Redux slice"):::amber
    C2("GraphQL cache"):::amber
    C3("query cache"):::amber
    C4("context provider"):::amber
    C5("form useState"):::amber
  end
  M("every mutation must find<br/>and patch every copy"):::red
  CP --> M
  linkStyle default stroke:#737373,stroke-width:1.5px
  style CP fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart LR
  D("data layer:<br/>tagged enrollment-7"):::blue
  R("server components<br/>render it"):::green
  A("action:<br/>updateTag('enrollment-7')"):::teal
  D --> R
  A -->|"every reader of the tag re-renders"| R
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef teal fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> Above, the same server entity copied into five client containers, each with its own lifecycle, and
> a mutation that has to know about all of them. Below, one source of truth: the data layer tags
> what it reads, server components render it, and an action that changes it names the tag. Readers
> and writers never meet.

## <a id="redux"></a>18.2 Why Redux has no job left

It is worth being explicit about Redux (and its relatives: thunks, sagas, and normalized client
caches), because it is the default many teams reach for and it is the clearest case of a tool whose
job the framework now does. **`Next.js`** **`Critical`** Redux solved real problems in a
client-rendered app: there was nowhere else to keep fetched data, no way to share it between distant
components without prop drilling, and no framework-level notion of "this changed, re-read it". Every
one of those now has a better home.

| What the store was for                 | Where it lives in the App Router                                                                                                                               |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Holding fetched server data            | Server components read it at render; the data cache and `"use cache"` keep it ([§16](16-dedupe-caching.md)).                                                   |
| Sharing it between distant components  | Each component asks the data layer itself; request-level dedupe makes the second ask free ([§16.2](16-dedupe-caching.md#server)). No prop drilling, no global. |
| Thunks: fetch, then store              | An async server component _is_ fetch-then-render, with the result already in the HTML.                                                                         |
| Reducers that apply a mutation locally | A server action mutates the source and declares the changed tags ([§18.3](#mutations)); `useOptimistic` covers the instant feedback ([§18.4](#optimistic)).    |
| Selectors and memoized derived data    | Derive on the server while rendering, or during render on the client.                                                                                          |
| Storing "where the user is"            | The URL ([§9](09-server-resolvable-state.md)).                                                                                                                 |
| Genuinely global client UI state       | A small context provider placed where the state lives ([§18.7](#providers)).                                                                                   |

What remains is the cost. The store needs a provider, so the root of the tree becomes a client
boundary. Its runtime and every slice ship on every route. Data that the server could have put in
the HTML is fetched again after hydration, behind a spinner. And freshness becomes the _mutation
author's_ problem: whoever writes the thunk for "withdraw" has to know every slice that displays an
enrollment. In a modern Next.js app, Redux has essentially no purpose left; its presence is a sign
the app is still being built as an SPA.

**✕ A thunk fills a store after hydration**

**`EnrollmentsPage.tsx`** ✕

```tsx
'use client';
export default function EnrollmentsPage({ params }) {
  const { programId } = use(params);
  const dispatch = useAppDispatch();
  const { items, status } = useAppSelector(s => s.enrollments);

  useEffect(() => {
    dispatch(fetchEnrollments(programId));
  }, [dispatch, programId]);

  if (status === 'loading') return <Spinner />;
  return <EnrollmentTable rows={items} />;
}
```

> The server renders a spinner; the data arrives after hydration, lands in a global slice, and is
> now one more copy that every enrollment mutation must remember to patch.

**✓ The page reads it; the HTML carries it**

**`app/programs/[programId]/enrollments/page.tsx`** ✓

```tsx
export default async function Page({ params }) {
  const { programId } = await params;
  const rows = await getEnrollments(programId);
  return <EnrollmentTable rows={rows} />;
}
```

> No provider, no slice, no loading flag. `getEnrollments` lives in the server data layer and tags
> what it reads ([§18.3](#mutations)); the route's `loading.tsx` covers the wait
> ([§11](11-suspense-streaming.md)).

The same reasoning applies to normalized GraphQL caches used the Pages Router way: query on the
server, extract the cache, ship the snapshot, restore it on the client, then keep querying from the
browser. That pipeline exists to rebuild a client store from server data on every page, and it
usually arrives with hundreds of lines of cache policies and a growing list of `network-only`
escapes for the cases the normalization got wrong. Render with the data on the server instead. For
the rare island that is genuinely live, start the fetch on the server and stream the promise to a
leaf that unwraps it with `use()` ([§11.2](11-suspense-streaming.md#promises-as-props)).

## <a id="mutations"></a>18.3 Mutations: write, then declare what changed

The decisive difference between a client store and the server-as-store model is who is responsible
for freshness. **`Next.js`** **`Critical`** In the client model, the writer must know every reader.
In the server model, readers **tag** what they read, writers **name** the tags they touched, and
neither knows the other exists.

**✕ The writer patches every reader**

**`WithdrawButton.tsx`** ✕

```tsx
'use client';
export function WithdrawButton({ id, programId }) {
  const dispatch = useAppDispatch();
  const client = useApolloClient();
  const router = useRouter();

  async function onClick() {
    await api.post(`/enrollments/${id}/withdraw`);
    dispatch(enrollmentRemoved(id));
    dispatch(fetchProgramStats(programId));
    await client.refetchQueries({
      include: ['LearnerDashboard'],
    });
    router.refresh(); // just in case
  }

  return <Button onClick={onClick}>Withdraw</Button>;
}
```

> Every line after the request is a guess about who else displays an enrollment. Add a new screen
> next quarter and this button is silently wrong.

**✓ The action names the tags it touched**

**`app/enrollments/actions.ts`** ✓

```tsx
'use server';
import { updateTag } from 'next/cache';

export async function withdraw(id: string) {
  const session = await verifySession();
  const e = await enrollments.withdraw(id, session.userId);
  updateTag(`enrollment-${id}`);
  updateTag(`program-${e.programId}`);
}
```

> The action knows what it changed, not who shows it. The button calls `withdraw(id)` inside a
> transition ([§5.7](05-client-server-boundaries.md#self-contained)) and does nothing else.

The readers carry the other half of the contract, in the data layer:

**`lib/data/programs.ts`** ✓

```tsx
import 'server-only';
import { cacheTag } from 'next/cache';

export async function getProgramStats(programId: string) {
  'use cache';
  cacheTag(`program-${programId}`);
  return db.program.stats(programId);
}

export async function getEnrollment(id: string) {
  'use cache';
  cacheTag(`enrollment-${id}`);
  return db.enrollment.find(id);
}
```

> Tags follow entities, not screens. A dashboard, a roster and a sidebar badge that all read program
> stats share one tag, so the withdraw action refreshes all three without naming any of them.
> Per-user data that can't be shared across requests stays uncached and simply re-reads on the next
> render ([§19.4](19-network-boundary.md#dal)).

Four tools, each with a distinct job:

| Call                        | What it does, and when to use it                                                                                                                                                                                                                 |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `updateTag(tag)`            | **The default after a user's own write.** Server actions only. Expires the tag immediately and re-renders the current route in the action's response, so the user sees their change (read-your-own-writes).                                      |
| `revalidateTag(tag, "max")` | Stale-while-revalidate: marks tagged data stale and refreshes it in the background. Works in actions and route handlers, so it is the tool for webhooks and CMS publishes, where a short delay is fine. It does not re-render the current route. |
| `revalidatePath(path)`      | Invalidates everything a route read, when you don't have tags. Broader than you usually want; prefer tags.                                                                                                                                       |
| `refresh()`                 | From `next/cache`, inside an action: re-render the current route without touching any cache, for uncached per-user data that changed.                                                                                                            |

Notice what is not on the list. `router.refresh()` on the client re-renders the current route but
knows nothing about which data changed, and it can't reach cached data on other routes.
`location.reload()` throws away all client state to paper over a missing invalidation. Both are
symptoms: when you find one after a mutation, the action that preceded it is missing a tag.

## <a id="optimistic"></a>18.4 Instant feedback without a client copy

The usual argument for keeping server data in a client store is responsiveness: the UI should flip
the moment the user clicks, not after a round trip. React 19 gives you that without a store.
**`React`** **`Very important`** `useOptimistic` overlays a temporary value on top of the server's
value _for the duration of a transition_. When the action completes, the server's fresh render
replaces the overlay; if the action throws, the overlay simply disappears and the true value shows
again. There is no "snap back" logic to write and nothing to reconcile.

**`components/enrollments/StarToggle.tsx`** ✓

```tsx
'use client';
import { useOptimistic, startTransition } from 'react';
import { setStarred } from '@/app/enrollments/actions';

export function StarToggle({ id, starred }: { id: string; starred: boolean }) {
  const [shown, setShown] = useOptimistic(starred);

  return (
    <Toggle
      pressed={shown}
      onClick={() =>
        startTransition(async () => {
          setShown(!shown);
          await setStarred(id, !shown);
        })
      }
    >
      <StarIcon filled={shown} />
    </Toggle>
  );
}
```

> `starred` is the server's value, passed down by a server component. The toggle never owns a copy
> of it; it only overlays a guess while the action runs. When `setStarred` calls `updateTag`, the
> re-rendered parent passes the real value back down and the overlay retires. For forms,
> `useActionState` and `useFormStatus` supply the pending and error state the same way
> ([§23.2](23-new-primitives.md#actions)).

## <a id="mirrors"></a>18.5 Mirrors that drift: props copied into state

The small-scale version of the same mistake is copying a prop into state and then syncing it with an
effect. **`React`** **`Very important`** It shows up in two forms: a component that seeds `useState`
from a prop and "keeps it in sync" with `useEffect`, and an app that hydrates a global store from
server props in an effect after mount. Both render the wrong value first (the server HTML and the
first client render show the empty or default state) and then flip. When the value is something like
an entitlement, users briefly see "upgrade to access" on content they already own.

**✕ Copy the prop, then chase it**

**NameField.tsx + a store hydrator** ✕

```tsx
"use client";
export function NameField({ name }) {
  const [value, setValue] = useState(name);
  // re-sync when the server value changes
  useEffect(() => setValue(name), [name]);
  return <Input value={value} onChange={...} />;
}

export function Hydrate({ entitlements }) {
  const dispatch = useAppDispatch();
  // first render: no entitlements, then a flip
  useEffect(() => {
    dispatch(setEntitlements(entitlements));
  }, [dispatch, entitlements]);
  return null;
}
```

> Two renders where one would do, a visible flicker, and a sync effect that also clobbers whatever
> the user was typing.

**✓ Pass the value; reset with key**

**ProfilePage.tsx (server)** ✓

```tsx
const learner = await getLearner(id);

return (
  <>
    <NameField key={learner.updatedAt} name={learner.name} />
    <Lessons entitled={learner.entitlements} />
  </>
);
```

> The draft is seeded once; a new server version remounts it via `key`. The entitlement is a prop,
> correct in the very first byte of HTML.

The general rule from React's own guidance applies: if a value can be computed from props or other
state, compute it during render; if a subtree should start fresh when an identity changes, give it a
`key`. An effect whose only job is to copy one value into another is a bug waiting for its second
render. Hand-rolled optimism ("flip local state now, flip it back if the request fails") is the same
pattern again, and [§18.4](#optimistic) replaces it. If you find yourself disabling the hooks lint
rule to make one of these work, the lint rule is right.

## <a id="request-scope"></a>18.6 Module-scope state leaks between requests

A client store created at module scope is harmless in a pure SPA: the module runs once per browser
tab. The moment that module also runs on the server, it runs once per _process_, and every request
that renders with it shares it. **`Next.js`** **`Critical`** Isolation between users then depends on
nobody ever writing to it during a server render, which is a property nobody tests for until two
users see each other's data.

The same trap catches server code directly. A logger that stores "the current request" in a
module-level variable works in development, where requests rarely overlap, and silently mixes up
requests in production, where a long-lived server handles many at once.

**✕ One instance per process**

**lib/store.ts + lib/log.ts** ✕

```tsx
// shared by every request on this server
export const store = configureStore({ reducer });

let currentRequest: Request | undefined;

export function setRequest(r: Request) {
  currentRequest = r; // the next request wins
}

export function log(msg: string) {
  logger.info(msg, { url: currentRequest?.url });
}
```

> Both are process globals. Concurrent requests overwrite each other, and the bug only appears under
> load.

**✓ Scoped to the request**

**StoreProvider.tsx + lib/log.ts** ✓

```tsx
'use client';
export function StoreProvider({ children }) {
  const ref = useRef(null);
  if (!ref.current) ref.current = makeStore();
  return <Provider store={ref.current}>{children}</Provider>;
}

const ctx = new AsyncLocalStorage();
export function log(msg: string) {
  logger.info(msg, ctx.getStore());
}
```

> If a client store is truly needed, it is created per render tree, lazily. Request context on the
> server travels in `AsyncLocalStorage` or as an explicit parameter.

The better fix is usually the first one in this chapter: a store that holds no server data has
nothing user-specific in it to leak.

## <a id="providers"></a>18.7 Providers belong where their state lives

A provider is not a smell; a provider at the wrong height is. **`React`** **`Very important`** The
client-first root layout tends to grow a pyramid: a session gate that renders nothing until the
session loads, then the store provider, the GraphQL client, the query client, a modal host for one
feature's dialogs, and a data provider whose hooks fire on every route whether or not the route uses
them. Every one of those is in the critical path of every page.

**✕ Feature state at the root**

**`app/layout.tsx`** ✕

```tsx
<SessionGate>
  <ReduxProvider>
    <ApolloProvider client={client}>
      <QueryProvider client={queryClient}>
        <EnrollModalHost>
          <ReportsDataProvider>{children}</ReportsDataProvider>
        </EnrollModalHost>
      </QueryProvider>
    </ApolloProvider>
  </ReduxProvider>
</SessionGate>
```

> The gate blanks the whole tree until the session resolves; the reports provider fetches on the
> settings page.

**✓ Global UI at the root, features below**

**app/layout.tsx + a feature layout** ✓

```tsx
// app/layout.tsx
<ToastProvider>{children}</ToastProvider>

// app/programs/[programId]/reports/layout.tsx
<ReportFiltersProvider>
  {children}
</ReportFiltersProvider>

// session-dependent parts stream in place
<Suspense fallback={<AccountMenuSkeleton />}>
  <AccountMenu />
</Suspense>
```

> The root holds only tiny, truly global UI state. Feature state lives in the feature's layout, and
> nothing blanks the tree: what depends on the session streams ([§11](11-suspense-streaming.md)).

A provider that takes `children` doesn't force those children to the client
([§5.4](05-client-server-boundaries.md#children-pattern)), so the cost of a provider is not its
boundary, it is its _scope_: what it fetches, what re-renders when it changes, and what it blocks
while it initializes.

## <a id="url-and-cookies"></a>18.8 The URL and the cookie are stores too

Two more kinds of state are routinely copied into client stores even though the platform already
holds them. **`Next.js`** **`Very important`**

**Router state.** Mirroring the pathname into a store, or keeping "is the enroll dialog open" as a
store boolean alongside the route that renders it, creates two sources of truth for where the user
is, and the code that keeps them aligned is usually a chain of effects and `setTimeout`s to sequence
"close, then navigate, then open". The URL is the state
([§9.2](09-server-resolvable-state.md#url-state)). A dialog that should be linkable and survive a
refresh is a route: an intercepting route rendered into a parallel slot is open _because the route
matched_, and closing it is `router.back()` or a link.

**the route structure** ✓

```text
app/programs/[programId]/
├── layout.tsx            // renders {children} and {modal}
├── @modal/
│   ├── default.tsx       // returns null: no modal
│   └── (.)enroll/page.tsx  // the dialog, on soft navigation
└── enroll/page.tsx       // the full page, on hard load
```

> Linking to `/programs/42/enroll` from the program page opens the dialog over it; pasting the same
> URL into a new tab renders the full page. No store, no effect, no timeout. Ephemeral dialogs that
> nobody will ever link to (a confirm prompt) stay plain `useState`.

**Preferences.** A sort order or density setting kept in `localStorage` is read after hydration, so
the first paint shows the default and then flips, and the preference stays on one device. If the
server needs it to render, store it somewhere the server can read on the first request: a cookie for
device-level preferences, the database for account-level ones
([§9.6](09-server-resolvable-state.md#cookies)).

## <a id="legit-client-state"></a>18.9 What client state is legitimately left

Plenty, and none of it needs a global store. The dividing line is the one from
[§9.7](09-server-resolvable-state.md#client-state): client state is for what the server _cannot
know_.

| Kind of state                                      | Where it belongs                                                                                                                             |
| -------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| Open/closed, hover, focus, expanded rows           | `useState` in the leaf that owns the interaction.                                                                                            |
| Draft input before submit                          | The form's own fields (uncontrolled where possible), submitted to an action; `useActionState` for the result.                                |
| Selection within a list (bulk actions)             | Local state, or the URL if a selection should survive refresh and be shareable.                                                              |
| Media playback, drag position, canvas state        | Local state or a ref; the server has no stake in it.                                                                                         |
| The guess while an action runs                     | `useOptimistic` ([§18.4](#optimistic)).                                                                                                      |
| Interaction-born data: search-as-you-type, polling | A client data hook against your own route handler ([§19.7](19-network-boundary.md#client-fetching)), cached by key, not copied into a store. |
| Truly global UI state: toasts, a command palette   | A small context provider, as low in the tree as it can go.                                                                                   |

> **The test**
>
> Before you add a piece of client state, ask whether the server already has the answer. If it does,
> you are about to create a copy, and a copy needs an owner for its freshness. In the App Router
> that owner already exists; it's the server, and it is better at the job.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                                                                                                           | Scope         | Importance           |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| **The server is the store**: server data is read in server components and passed down, never copied into a client store.                                                                                                                       | **`Next.js`** | **`Critical`**       |
| **Writers name tags, readers tag reads**: mutations happen in server actions that call `updateTag` (or `revalidateTag(tag, "max")` for background refresh); no manual cache patching, no `router.refresh()` or reloads to cover a missing tag. | **`Next.js`** | **`Critical`**       |
| **No Redux, thunks or normalized client caches for server data.** Retire them route by route as pages move to server reads.                                                                                                                    | **`Next.js`** | **`Very important`** |
| Instant feedback comes from `useOptimistic` and the form hooks, not from a local copy you flip and reconcile.                                                                                                                                  | **`React`**   | **`Very important`** |
| **Never mirror props into state with an effect**; derive during render, reset with `key`.                                                                                                                                                      | **`React`**   | **`Very important`** |
| **Nothing request-specific at module scope**: per-request stores via a lazy ref, request context via `AsyncLocalStorage` or parameters.                                                                                                        | **`Next.js`** | **`Critical`**       |
| Providers sit at the height of their state; the root holds only tiny global UI state, and nothing blanks the tree while the session loads.                                                                                                     | **`React`**   | **`Important`**      |
| The URL owns navigation state (including linkable dialogs); preferences the first paint needs live in a cookie or the database, not `localStorage`.                                                                                            | **`Next.js`** | **`Very important`** |

> **Where to go deeper**
>
> Next.js docs: [Revalidating](https://nextjs.org/docs/app/getting-started/revalidating) ·
> [updateTag](https://nextjs.org/docs/app/api-reference/functions/updateTag) ·
> [cacheTag](https://nextjs.org/docs/app/api-reference/functions/cacheTag) ·
> [Intercepting Routes](https://nextjs.org/docs/app/api-reference/file-conventions/intercepting-routes).
> React docs: [useOptimistic](https://react.dev/reference/react/useOptimistic) ·
> [You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect). Full list in
> [§24](24-references.md).

[← Contents](index.md)

_Chapter 23 · Appendix_

# New Primitives

_The reference catalog behind [§1](01-introduction.md#direction)'s direction of travel: the
primitives [React 19](https://react.dev/blog/2024/12/05/react-19) and
[Next.js 16](https://nextjs.org/blog/next-16) ship, what each one is for, and a working example of
each. Skim the map, then read the entries you need._

Before the catalog, a nudge: a lot of this is genuinely new, and a fair amount of it is easy to
miss. The platform ships new APIs at a steady clip, and many of them exist precisely to **delete
work still being done by hand**: a hook that replaces a whole `isLoading`/`errors` state pair
([useActionState](#use-action-state)), a compiler that replaces a wall of `useMemo`
([the React Compiler](#compiler)). Half the reason this appendix exists is discovery: to put the
current server-first toolkit in one place, so the next time you're about to reach for a manual
workaround, you can check here first and find that the framework already ships the thing. If an
entry below is new to you, that is exactly the point; skim the map for the names you don't
recognize.

Two things to notice as you read. First, **almost every primitive here assumes the server-first
architecture** the rest of this guide describes: actions assume mutations live on the server,
`use()` assumes promises are created on the server and read under
[Suspense](https://react.dev/reference/react/Suspense), the caching primitives assume the server
renders something worth caching. They are the payoff of the model. Second, these are _primitives_,
not goals: the chapters own the patterns, and this appendix owns the API surface. Where a primitive
already has a home in a chapter, the entry links there instead of repeating the doctrine.

## <a id="map"></a>23.1 The map

| Primitive                                          | Ships in      | What it does                                                    | Reach for it when                                         |
| -------------------------------------------------- | ------------- | --------------------------------------------------------------- | --------------------------------------------------------- |
| [Server Functions](#use-server)                    | **`React`**   | **Mutations callable from the client**, no API route.           | Any create/update/delete triggered by UI.                 |
| [`<Form>`](#form)                                  | **`Next.js`** | **Forms that navigate or mutate** with prefetching.             | Search inputs writing the URL; action-backed forms.       |
| [`useActionState`](#use-action-state)              | **`React`**   | **Form state from an action's result**, plus pending.           | Validation errors and results rendered from a mutation.   |
| [`useFormStatus`](#use-form-status)                | **`React`**   | **Pending state of the nearest form**, from any child.          | Submit buttons that disable themselves.                   |
| [`useOptimistic`](#use-optimistic)                 | **`React`**   | **Paints the expected result immediately**, reverts on failure. | Likes, toggles, counts: cheap, likely-to-succeed writes.  |
| [`use()`](#use)                                    | **`React`**   | **Reads a promise under Suspense** in a client component.       | Server-created promises handed across the boundary.       |
| [`useTransition`](#use-transition)                 | **`React`**   | **Non-blocking updates with a pending flag**.                   | Self-contained mutation buttons; router-state writes.     |
| [`useDeferredValue`](#use-deferred-value)          | **`React`**   | **Lets urgent updates outrun expensive ones**.                  | Type-to-filter over a heavy table or list.                |
| [`<Activity>`](#activity)                          | **`React`**   | **Hides UI without unmounting it**; state survives.             | Genuinely-client panels that toggle often.                |
| [`<ViewTransition>`](#view-transition)             | **`React`**   | **Browser-native animated transitions** (experimental).         | Not yet: canary-only. Watch, don't adopt.                 |
| [`useEffectEvent`](#use-effect-event)              | **`React`**   | **Reads fresh values from an effect** without re-running it.    | Effects that over-fire because of a logging/config dep.   |
| [`useId`](#use-id)                                 | **`React`**   | **Hydration-safe unique ids**.                                  | Label/input pairs, aria wiring. Never hand-write ids.     |
| [`useSyncExternalStore`](#use-sync-external-store) | **`React`**   | **Subscribes to non-React stores**, SSR-safe.                   | Browser APIs (online status, media queries), ext. stores. |
| [`cache()`](#cache)                                | **`React`**   | **Per-request memo for server functions**.                      | Every function in the server data layer.                  |
| [`useLinkStatus`](#use-link-status)                | **`Next.js`** | **Pending state of the enclosing Link**.                        | Slow navigations with prefetching off; inline hints.      |
| [`<Profiler>`](#profiler)                          | **`React`**   | **Measures render cost programmatically**.                      | Chasing a slow tree you can't explain.                    |
| [React Compiler](#compiler)                        | **`React`**   | **Automatic memoization at build time**.                        | Everywhere, once enabled; ends memo busywork.             |

## <a id="actions"></a>23.2 Actions and mutations

### <a id="use-server"></a>Server Functions (`"use server"`)

A server function is an async function that runs on the server but is **callable from client code as
if it were local**. React serializes the call across the network; Next.js wires it to an endpoint
automatically. This is the primitive that makes the pass-through proxy handlers of a client-first
app ([§22](22-anatomy-client-first-app.md#pattern-1)) unnecessary for mutations: no route handler,
no manual fetch, and end-to-end type safety, because the function's signature _is_ the contract.

**`actions/programs.ts`**

```tsx
'use server';
import { revalidateTag } from 'next/cache';

export async function archiveProgram(id: string) {
  await api.programs.archive(id);
  // Every reader of this tag refreshes; no callbacks up the tree.
  revalidateTag(`program-${id}`);
}
```

The calling side, with its pending state, is the self-contained button pattern that
[§5.7](05-client-server-boundaries.md#self-contained) owns; the post-mutation refresh channel is
[§16.2](16-dedupe-caching.md#server)'s invalidation story; the architecture, and why to prefer
actions over proxy routes, is the focus of [§5.10](05-client-server-boundaries.md#server-actions).
Docs: [React: "use server"](https://react.dev/reference/rsc/use-server) ·
[Next.js: Updating Data](https://nextjs.org/docs/app/getting-started/updating-data).

### <a id="form"></a>`<Form>` (next/form)

Next's `<Form>` extends the HTML form with **prefetching, client-side navigation, and progressive
enhancement**. Its behavior depends on the `action` prop: a _string_ makes submission a GET
navigation with the fields serialized into search params (the URL-writing search input of
[§9.2](09-server-resolvable-state.md#url-state), with the destination's `loading.tsx` prefetched); a
_function_ makes it an action-backed mutation form.

**`components/programs/ProgramSearch.tsx`**

```tsx
import Form from 'next/form';

export function ProgramSearch() {
  /* A string action means: navigate to /programs?q=… on submit,
     client-side, with the target's shared UI prefetched. */
  return (
    <Form action='/programs'>
      <input name='q' placeholder='Search programs' />
      <SearchButton />
    </Form>
  );
}
```

Note the page rendering this is still a server component: no directive, no hooks. Docs:
[Next.js: Form](https://nextjs.org/docs/app/api-reference/components/form) ·
[React: \<form>](https://react.dev/reference/react-dom/components/form).

### <a id="use-action-state"></a>`useActionState`

Binds a form to an action and gives you back **the action's last result as state**, plus the
dispatch function and a pending flag. This is where validation errors live in the actions world: the
action returns them, React renders them, and nobody hand-rolls an `errors`/`isSubmitting` state
pair. (If you're searching the docs: this hook replaced the earlier `useFormState` from react-dom.)

**`components/programs/CreateProgramForm.tsx`**

```tsx
'use client';
import { useActionState } from 'react';
import { createProgram } from '@/actions/programs';

export function CreateProgramForm() {
  /* state is whatever the action last returned: validation errors here.
     The third value is the pending flag for the whole submission. */
  const [state, formAction, isPending] = useActionState(createProgram, { errors: null });
  return (
    <form action={formAction}>
      <input name='name' />
      {state.errors && <FieldErrors errors={state.errors} />}
      <Button type='submit' isLoading={isPending}>
        Create
      </Button>
    </form>
  );
}
```

Docs: [React: useActionState](https://react.dev/reference/react/useActionState).

### <a id="use-form-status"></a>`useFormStatus`

Reads **the pending state of the nearest ancestor form** from anywhere inside it. Its point is
composition: a shared submit button can disable itself in any form it's dropped into, without a
single prop being threaded to it (the [§15](15-minimize-the-wires.md) spirit, applied to forms).

**`components/forms/SearchButton.tsx`**

```tsx
'use client';
import { useFormStatus } from 'react-dom';

export function SearchButton() {
  // True while the enclosing form's action is in flight.
  const { pending } = useFormStatus();
  return (
    <Button type='submit' isLoading={pending}>
      Search
    </Button>
  );
}
```

Docs: [React: useFormStatus](https://react.dev/reference/react-dom/hooks/useFormStatus).

### <a id="use-optimistic"></a>`useOptimistic`

Shows **the expected result of an action immediately**, while the real mutation runs. If the action
fails, React reverts to the true value automatically; when revalidated data arrives, it confirms.
Use it for cheap, likely-to-succeed writes where waiting even 300ms feels broken. Note how it fits
the loading doctrine of [§11](11-suspense-streaming.md#refetch): the existing content is never
replaced by a spinner; it just updates.

**`components/programs/LikeButton.tsx`**

```tsx
'use client';
import { useOptimistic } from 'react';
import { likeProgram } from '@/actions/programs';

export function LikeButton({ id, count }: { id: string; count: number }) {
  const [optimisticCount, setOptimisticCount] = useOptimistic(count);
  return (
    <form
      action={async () => {
        /* Paint count + 1 now; revert automatically if the action throws,
           confirm when the revalidated count arrives. */
        setOptimisticCount(optimisticCount + 1);
        await likeProgram(id);
      }}
    >
      <Button type='submit'>{optimisticCount} likes</Button>
    </form>
  );
}
```

Docs: [React: useOptimistic](https://react.dev/reference/react/useOptimistic).

## <a id="async"></a>23.3 Async UI and transitions

### <a id="use"></a>`use()`

Reads a promise (or a context) during render, **suspending until it resolves**. Its headline
pattern: a server component _starts_ a fetch without awaiting it, hands the promise across the
boundary as a prop, and a client component reads it with `use()` under the Suspense boundary the
server already rendered ([§11](11-suspense-streaming.md)). The request begins on the server, the
HTML streams, and the client never runs a fetch-in-effect.

**`app/programs/[programId]/page.tsx`**

```tsx
export default async function ProgramPage({ params }: PageProps) {
  const { programId } = await params;
  // Deliberately not awaited: the promise itself crosses the boundary.
  const notesPromise = getProgramNotes(programId);
  return (
    <Suspense fallback={<NotesSkeleton />}>
      <ProgramNotes notesPromise={notesPromise} />
    </Suspense>
  );
}
```

**`components/programs/ProgramNotes.tsx`**

```tsx
'use client';
import { use } from 'react';

export function ProgramNotes({ notesPromise }: { notesPromise: Promise<Note[]> }) {
  // Suspends here; the server-rendered boundary above shows the fallback.
  const notes = use(notesPromise);
  return <NotesList notes={notes} />;
}
```

Docs: [React: use](https://react.dev/reference/react/use) ·
[Next.js: Fetching Data](https://nextjs.org/docs/app/getting-started/fetching-data).

### <a id="use-transition"></a>`useTransition`

Marks an update as **non-blocking and gives you its pending flag**. In this stack it is the engine
of the self-contained mutation button ([§5.7](05-client-server-boundaries.md#self-contained)) and of
no-fallback refinements ([§11](11-suspense-streaming.md#orthogonal)): the old UI stays interactive
while the new state, or the server action, resolves. When to reach for it, and the three canonical
uses, are covered in [§11.7](11-suspense-streaming.md#transitions).

**`components/programs/ArchiveButton.tsx`**

```tsx
'use client';
import { useTransition } from 'react';
import { archiveProgram } from '@/actions/programs';

export function ArchiveButton({ id }: { id: string }) {
  const [isPending, startTransition] = useTransition();
  return (
    <Button isLoading={isPending} onClick={() => startTransition(() => archiveProgram(id))}>
      Archive
    </Button>
  );
}
```

Docs: [React: useTransition](https://react.dev/reference/react/useTransition).

### <a id="use-deferred-value"></a>`useDeferredValue`

Returns a copy of a value that **lags behind on purpose**, so urgent updates (the keystroke) outrun
expensive ones (re-filtering a thousand-row table). This is the fix for the table problem in
[§11](11-suspense-streaming.md): the input stays crisp, the table catches up when it can, and
nothing flashes a spinner.

**`components/programs/ProgramFilter.tsx`**

```tsx
'use client';
import { useDeferredValue, useState } from 'react';

export function ProgramFilter({ programs }: { programs: Program[] }) {
  const [query, setQuery] = useState('');
  // The input re-renders with query; the heavy table follows with this.
  const deferredQuery = useDeferredValue(query);
  return (
    <>
      <input value={query} onChange={e => setQuery(e.target.value)} />
      <ProgramTable programs={programs} filter={deferredQuery} />
    </>
  );
}
```

Docs: [React: useDeferredValue](https://react.dev/reference/react/useDeferredValue).

### <a id="activity"></a>`<Activity>`

Hides a subtree **without unmounting it**: state, scroll position, and DOM survive, and hidden trees
render at low priority. Before reaching for it, apply the [§9.3](09-server-resolvable-state.md#tabs)
ladder: tabs that represent _where the user is_ belong in the URL. Activity is for the panels that
genuinely remain client state (interaction, not identity) and are expensive to remount.

**`components/editor/EditorPanels.tsx`**

```tsx
'use client';
import { Activity } from 'react';

export function EditorPanels({ active }: { active: 'editor' | 'preview' }) {
  return (
    <>
      {/* The hidden panel keeps its unsaved edits instead of remounting. */}
      <Activity mode={active === 'editor' ? 'visible' : 'hidden'}>
        <DraftEditor />
      </Activity>
      <Activity mode={active === 'preview' ? 'visible' : 'hidden'}>
        <DraftPreview />
      </Activity>
    </>
  );
}
```

Docs: [React: Activity](https://react.dev/reference/react/Activity).

### <a id="view-transition"></a>`<ViewTransition>`

Animates enter/exit/update/shared-element transitions using the browser's native View Transition
API, coordinated with Transitions and Suspense, declared in JSX instead of hand-rolled animation
state.

> **Experimental: do not adopt yet**
>
> As of this writing, `<ViewTransition>` is available **only in React's canary and experimental
> channels**, not in stable React 19.2. It's in this catalog because it shows where the platform is
> going (animation as a tree concern, like loading states in [§11](11-suspense-streaming.md)), not
> because it should ship yet. Watch the
> [React: ViewTransition](https://react.dev/reference/react/ViewTransition) page for stabilization.

## <a id="utilities"></a>23.4 Utilities

### <a id="use-effect-event"></a>`useEffectEvent`

Extracts the **non-reactive part of an effect**: the returned function always sees the latest props
and state, but is not a dependency, so the effect stops re-running (and re-connecting,
re-subscribing, re-firing) when those values change. Stable as of React 19.2. It is a scalpel for
the few legitimate effects that remain after
[§22's Pattern 3](22-anatomy-client-first-app.md#pattern-3) is fixed; it is not a license to write
more effects.

**`components/jobs/JobStatusToast.tsx`**

```tsx
'use client';
import { useEffect, useEffectEvent } from 'react';

export function JobStatusToast({ jobId, theme }: { jobId: string; theme: Theme }) {
  // Always sees the current theme, without being an effect dependency.
  const onDone = useEffectEvent(() => toast.success('Job finished', { theme }));
  useEffect(() => {
    // Re-subscribes only when the job changes, not when the theme does.
    const sub = jobs.subscribe(jobId, () => onDone());
    return () => sub.unsubscribe();
  }, [jobId]);
  return null;
}
```

Docs: [React: useEffectEvent](https://react.dev/reference/react/useEffectEvent).

### <a id="use-id"></a>`useId`

Generates ids that are **stable across server render and hydration**. Hand-written or randomly
generated element ids are a common source of hydration mismatches under SSR; this is the sanctioned
replacement, chiefly for accessibility wiring.

**`components/forms/EmailField.tsx`**

```tsx
'use client';
import { useId } from 'react';

export function EmailField() {
  // Identical on the server and in the browser, unique per instance.
  const id = useId();
  return (
    <>
      <label htmlFor={id}>Email</label>
      <input id={id} type='email' />
    </>
  );
}
```

Docs: [React: useId](https://react.dev/reference/react/useId).

### <a id="use-sync-external-store"></a>`useSyncExternalStore`

The correct way to **subscribe to anything that lives outside React**: browser APIs, third-party
stores, singletons. It takes a subscribe function, a snapshot reader, and a _server_ snapshot so SSR
and hydration render consistently, which is exactly the failure mode of doing this with
`useEffect` + `useState`.

**`hooks/useOnlineStatus.ts`**

```tsx
'use client';
import { useSyncExternalStore } from 'react';

function subscribe(onStoreChange: () => void) {
  window.addEventListener('online', onStoreChange);
  window.addEventListener('offline', onStoreChange);
  return () => {
    window.removeEventListener('online', onStoreChange);
    window.removeEventListener('offline', onStoreChange);
  };
}

export function useOnlineStatus() {
  /* Subscribe, read the client snapshot, and provide a server snapshot
     so the SSR pass and hydration agree. */
  return useSyncExternalStore(
    subscribe,
    () => navigator.onLine,
    () => true,
  );
}
```

Docs: [React: useSyncExternalStore](https://react.dev/reference/react/useSyncExternalStore).

### <a id="cache"></a>`cache()`

Per-request memoization for server functions: **same arguments, one execution, per request**. It is
the foundation of the server data layer, and it already has a full treatment in
[§16.2](16-dedupe-caching.md#server); it appears here only so the catalog is complete. Docs:
[React: cache](https://react.dev/reference/react/cache).

### <a id="use-link-status"></a>`useLinkStatus`

Reads **the pending state of the enclosing `<Link>`** from a descendant component: an inline hint
for navigations that can't be instant (prefetching disabled, or a dynamic route without a
`loading.tsx`). Prefer route-level fallbacks and prefetching first ([§4.5](04-ssr.md#prefetching));
reach for this when a specific slow transition needs feedback _at the link_.

**`components/nav/LinkPendingDot.tsx`**

```tsx
'use client';
import { useLinkStatus } from 'next/link';

export function LinkPendingDot() {
  // Must render inside a Link; true until the navigation commits.
  const { pending } = useLinkStatus();
  /* Fixed-size and always rendered, so toggling it never shifts layout
     (the §10 container rule, at the scale of a dot). */
  return <span aria-hidden className={pending ? 'dot dot-pending' : 'dot'} />;
}
```

Docs: [Next.js: useLinkStatus](https://nextjs.org/docs/app/api-reference/functions/use-link-status).

### <a id="profiler"></a>`<Profiler>`

Wraps a subtree and reports **what rendering it actually cost**, per commit, to an `onRender`
callback. Use it to turn "this page feels slow" into a named component and a number before
optimizing anything; pair it with the React DevTools performance tracks. Docs:
[React: Profiler](https://react.dev/reference/react/Profiler).

## <a id="compiler"></a>23.5 The React Compiler

The compiler (1.0, October 2025) memoizes automatically at build time: it analyzes component code
and skips re-renders that provably change nothing, which is the work `useMemo`, `useCallback`, and
`React.memo` asked humans to do by hand. Two consequences. First, **new code should not hand-roll
memoization**; write plain idiomatic components and let the compiler prove what's stable. Second,
the compiler rewards the exact discipline this guide teaches: small, decoupled components with
narrow props ([§15](15-minimize-the-wires.md), [§17](17-component-breakdown.md)) give it clean units
to optimize, while God components ([§5.9](05-client-server-boundaries.md#god-components)) give it
one giant opaque one. It changes none of the architecture in this guide; it removes the busywork
that made bad architecture feel cheap. Docs:
[React: React Compiler](https://react.dev/learn/react-compiler) ·
[Next.js: reactCompiler](https://nextjs.org/docs/app/api-reference/config/next-config-js/reactCompiler).

> **Where to go deeper**
>
> [React: API reference](https://react.dev/reference/react) ·
> [React 19 release post](https://react.dev/blog/2024/12/05/react-19) ·
> [React 19.2 release post](https://react.dev/blog/2025/10/01/react-19-2) ·
> [Next.js: API reference](https://nextjs.org/docs/app/api-reference/functions). Full list in
> [§24](24-references.md).

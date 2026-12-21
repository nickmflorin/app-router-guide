[← Contents](index.md)

_Chapter 12 · Part B: Contain the Unknown_

# Error Boundaries

_Failure is not a component concern either; it is structural, the exact twin of loading. An error
boundary moves "what shows when a subtree throws" out of the component and into the tree, so one
failure degrades one region instead of blanking the page. This chapter is `error.tsx` and its
granularity, isolating regions with parallel routes, and dropping to custom boundaries when the file
convention cannot reach far enough._

[§11](11-suspense-streaming.md) made the case that loading belongs to the tree, not the component: a
[`<Suspense>`](https://react.dev/reference/react/Suspense) boundary above a component decides what
shows while it waits, and
[`loading.tsx`](https://nextjs.org/docs/app/api-reference/file-conventions/loading) is that boundary
drawn around a route segment. Errors are the same story with a different verb. A component that
throws should not decide what the user sees any more than a component that suspends should; a
boundary above it should. The App Router gives you the same two tools it gave you for loading: a
file convention (`error.tsx`) for the route segment, and a plain React boundary you place by hand
for anything finer.

## <a id="mechanism"></a>12.1 The boundary catches the throw

An [`error.tsx`](https://nextjs.org/docs/app/api-reference/file-conventions/error) file is a
**Client Component that Next.js wraps as a React error boundary around the segment**: the page and
everything rendered beneath it. **`Next.js`** **`Critical`** When anything in that subtree throws
while rendering, the boundary swaps the subtree for the file's fallback and hands it two things: the
`error` (with a `digest` that ties the client fallback to the server-side stack trace in your logs)
and `reset()`, a function that re-renders the segment to retry. The symmetry with
[§11.1](11-suspense-streaming.md#mechanism) is exact: `loading.tsx` is to `<Suspense>` what
`error.tsx` is to the error boundary. Next.js wraps every segment as roughly
`<ErrorBoundary><Suspense>{page}</Suspense></ErrorBoundary>`: the layout persists, Suspense contains
the waiting, the boundary contains the failing.

```mermaid
flowchart LR
  subgraph H["healthy"]
    direction TB
    L1("Layout: header (persists)"):::blue
    L1 --> C1("content container: reserved & static"):::blue
    C1 --> P1("the page renders"):::green
  end
  subgraph T["one throw"]
    direction TB
    L2("Layout: header (persists)"):::blue
    L2 --> C2("content container: reserved & static"):::blue
    C2 --> P2("error.tsx fallback + reset()"):::red
  end
  H -->|"a child throws"| T
  linkStyle default stroke:#737373,stroke-width:1.5px
  style H fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  style T fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef red fill:#fdecea,stroke:#b3261e,color:#b3261e
```

> The layout draws the header and a static content container, and both persist. The error boundary
> wraps only what fills that container: on the healthy left it is the page; when a child throws, the
> boundary swaps that same box's contents for the fallback. The container does not resize or vanish,
> so nothing around it shifts, only its fill changes. `reset()` re-renders the segment to retry, the
> error-handling counterpart of a Suspense boundary revealing its content once the data arrives.

**app/programs/[id]/error.tsx - one segment's boundary** ✓

```tsx
'use client'; // error boundaries are client components
import { useEffect } from 'react';

export default function ProgramError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    /* Log to your error service; the digest ties this client
       fallback to the server-side stack in the logs. */
    reportError(error);
  }, [error]);

  return (
    <ErrorState title='This program failed to load'>
      <button onClick={reset}>Try again</button>
    </ErrorState>
  );
}
```

> Next wraps the segment (the page and everything under it) in this boundary. A throw anywhere in
> that subtree swaps it for this fallback; `reset()` re-renders the segment to retry. Like every
> boundary, it is a client component, because catching a render error and holding fallback state is
> inherently stateful client work.

## <a id="container"></a>12.2 The fallback slots into a reserved container

An error fallback is the definition of unknown content: you cannot know in advance whether it will
render, or when. So it obeys the rule every unknown obeys
([§10](10-containers-content-shifting.md)): the container is static and known, it reserves the
space, and the fallback slots into it. **`React`** **`Very important`** The boundary does not
replace the container or collapse the layout around it; it swaps what fills a box the layout already
drew and sized. Keep the fallback itself plain, an image and a message centered in the reserved
space, so a failure reads as "this region could not load" and not as a hole where a region used to
be.

```mermaid
flowchart TB
  C("content container: reserved & static (§10.4)"):::blue
  C --> E("error fallback: image + message + retry, centered in the reserved space"):::red
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef red fill:#fdecea,stroke:#b3261e,color:#b3261e
```

> The container is drawn and sized by the layout; the double-headed arrow is the height it reserves.
> When the subtree throws, the boundary drops the fallback (an image and a message, centered) into
> that same box. The box does not resize or collapse, so neighbours never shift.

This is why loading, empty, and error are three fills of one box
([§11.6](11-suspense-streaming.md#orthogonal)): each is unknown content dropped into the same
reserved container, centered the same way, leaving the same footprint. Size the container once, in
the layout or scaffold ([§10.4](10-containers-content-shifting.md#layouts)), and every one of those
states inherits a stable place to live.

## <a id="granularity"></a>12.3 Granularity is a function of where the file sits

A thrown error **bubbles up to the nearest ancestor boundary** and no further. **`Next.js`**
**`Critical`** That single rule decides everything about how a failure degrades your UI. One
`error.tsx` at the app root means any throw, anywhere, blanks the entire app to a single generic
screen. An `error.tsx` at each meaningful segment means a throw is caught at the smallest segment
that has one: its layout, its siblings, and every ancestor keep rendering, and only the failed
segment shows a fallback. **How granular your error handling is equals how deep your `error.tsx`
files go.** This is the exact parallel to granular Suspense boundaries in
[§11.2](11-suspense-streaming.md#streaming): more boundaries, smaller blast radius.

**app/ - error.tsx at each level you want to contain a failure** ✓

```text
app/
├── error.tsx                  last resort for the app's own routes
├── layout.tsx                 app shell (§10.4)
└── programs/
    ├── error.tsx              catches throws in the programs area
    ├── layout.tsx
    └── [id]/
        ├── error.tsx          catches throws for one program
        └── reports/
            ├── error.tsx      catches throws in just the report
            └── page.tsx
```

> Each `error.tsx` catches throws from its own segment down to the next boundary below it. A failure
> in the report is contained to the report; the program header, the sibling tabs, and the app shell
> never find out. Delete the deep ones and the same failure bubbles up until it blanks a much larger
> region.

```mermaid
flowchart TB
  subgraph A["only app/error.tsx"]
    direction TB
    a1("app/error.tsx catches the throw"):::red
    a1 --> a2("app header + program chrome + report: all gone"):::red
  end
  subgraph B["reports/error.tsx present"]
    direction TB
    b1("app header renders"):::blue
    b1 --> b2("program header + tabs render"):::blue
    b2 --> bc("report content: reserved & static"):::blue
    bc --> b3("reports/error.tsx fallback fills the reserved slot"):::red
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style A fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  style B fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef red fill:#fdecea,stroke:#b3261e,color:#b3261e
```

> The identical error, thrown in the report. With only a root boundary it bubbles all the way up and
> the whole app is replaced by one generic screen. With an `error.tsx` in the report segment, it is
> caught there: the app header and the program chrome render normally, and the report's fallback
> drops into the report's own reserved slot. The file's depth is the containment.

## <a id="not-caught"></a>12.4 What error.tsx will not catch

The boundary sits _inside_ the segment's layout, wrapping the page. Three consequences follow, and
each is a common surprise. **`Next.js`** **`Very important`**

- **An error in the segment's own `layout.tsx` is not caught by that segment's `error.tsx`.** The
  boundary is a child of the layout, so a throw in the layout is above it; it bubbles to the
  _parent_ segment's boundary. If a layout does real work that can fail, it needs a boundary one
  level up.
- **An error in the root layout is caught only by `global-error.tsx`.** The root layout is above
  every `error.tsx`, so its failure needs the one special boundary that replaces the root layout
  entirely, which is why global error UI must render its own `<html>` and `<body>`.
- **Errors in event handlers and async callbacks are not render errors**, so no render boundary
  catches them. Handle those where they happen: catch and store in state, or let a `startTransition`
  throw bubble to the nearest boundary ([§9.4](09-server-resolvable-state.md#url-writes)).

**app/global-error.tsx - the last resort; replaces the root layout** ✓

```tsx
"use client";
export default function GlobalError({ error, reset }: Props) {
  return (
    {/* It replaces the root layout, so it renders its own document. */}
    <html>
      <body>
        <RootErrorState onRetry={reset} />
      </body>
    </html>
  );
}
```

> This runs only when the root layout itself failed, which means everything else has already failed
> too. Keep it dead simple and dependency-free: it is the screen of last resort, and it is the one
> boundary that must supply the `<html>` and `<body>` the broken root layout would have.

## <a id="parallel-routes"></a>12.5 Isolate regions with parallel routes

Segment boundaries follow the URL, but a single page often shows several independent regions that
can fail on their own: a summary card, a header, an activity feed, each with its own data.
**`Next.js`** **`Very important`** Give each region its own
**[parallel-route slot](https://nextjs.org/docs/app/api-reference/file-conventions/parallel-routes)**
([§14.3](14-blocking-requests.md#parallel-routes)), and each slot, being its own segment, takes its
own `error.tsx` (and its own `loading.tsx`). Now a throw in the summary's data renders the summary
slot's fallback while the header and the feed keep rendering and streaming, untouched. This is the
finest isolation the file system alone can express: one region's failure contained to that region,
decided by the route tree.

```mermaid
flowchart TB
  L("app/programs/[id]/layout.tsx"):::neutral
  L --> H("@header slot: renders"):::green
  L --> S("@summary slot: reserved & static"):::neutral
  S --> SE("error.tsx fallback: Summary unavailable · Retry"):::red
  L --> F("@feed slot: keeps streaming"):::green
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#525252
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef red fill:#fdecea,stroke:#b3261e,color:#b3261e
```

> Three parallel slots in one layout. The summary's data threw, so the summary slot keeps its
> reserved space and fills it with its own `error.tsx` fallback, while the header and the feed,
> being separate slots with separate boundaries, render and stream as if nothing happened. The blast
> radius is one slot because the route tree drew it that way
> ([§14.3](14-blocking-requests.md#parallel-routes)).

**app/programs/[id]/@summary/error.tsx - a fallback scoped to one slot** ✓

```tsx
'use client';
export default function SummaryError({ reset }: Props) {
  return <SlotError label='Summary unavailable' onRetry={reset} />;
}
```

> Each parallel slot is a segment, so it gets the full file toolkit: its own `error.tsx`, its own
> `loading.tsx`, its own streaming lifecycle. The layout renders the slots side by side
> ([§14.3](14-blocking-requests.md#parallel-routes)); their failures never reach one another.

## <a id="custom-boundaries"></a>12.6 Below the segment: wrap the component yourself

The file conventions stop at the route segment. When you need finer isolation than the smallest
segment, a grid of a dozen widgets where any one can fail on its own data, a list where a single row
must degrade without taking its neighbors, you place the boundary by hand. **`React`**
**`Very important`** Wrap each unit in a custom error boundary (the community-standard
`react-error-boundary`, or a small class component) exactly the way you wrap it in `<Suspense>`: the
boundary is chosen by the composer and placed around the unit, not baked into it. The boundary is a
Client Component, but its children can be server components, so the grid itself stays on the server.

**WidgetGrid.tsx - per-widget isolation, below what error.tsx can reach** ✓

```tsx
import { ErrorBoundary } from 'react-error-boundary';
import { Suspense } from 'react';

/* A server component: it renders a client boundary around a server
   child, which is allowed. No "use client" here. */
export function WidgetGrid({ widgets }: { widgets: Widget[] }) {
  return (
    <div className='grid grid-cols-3 gap-4'>
      {widgets.map(w => (
        <ErrorBoundary key={w.id} FallbackComponent={WidgetError}>
          <Suspense fallback={<WidgetSkeleton />}>
            <Widget id={w.id} />
          </Suspense>
        </ErrorBoundary>
      ))}
    </div>
  );
}
```

> One widget can fail, show its fallback, and be retried without touching the other eleven. Each
> unit owns its loading (`<Suspense>`) and its failure (`<ErrorBoundary>`) as a matched pair, the
> same shape as `loading.tsx` + `error.tsx`, just below the granularity the file system can express.
> The grid stays a server component; only the boundary is client.

**WidgetError.tsx - the fallback the grid hands each boundary** ✓

```tsx
'use client';
import type { FallbackProps } from 'react-error-boundary';

export function WidgetError({ error, resetErrorBoundary }: FallbackProps) {
  return (
    <div className='flex min-h-full items-center justify-center'>
      <button onClick={resetErrorBoundary}>Couldn't load. Retry</button>
    </div>
  );
}
```

> The same fill-the-reserved-space discipline as an empty or loading state
> ([§10](10-containers-content-shifting.md)): the fallback occupies the widget's cell, so a failure
> does not collapse the grid or shift its neighbors.

## <a id="no-own-errors"></a>12.7 Components must not define their own error states

This is the error twin of [§11.3](11-suspense-streaming.md#no-own-loading), and it is the mistake
that makes a codebase impossible to make resilient later. **`React`** **`Critical`** A component
that wraps its own render in `try/catch` and returns a private "couldn't load" message has
**swallowed a decision that belongs to whoever composed it**. The parent can no longer choose a
different fallback for a different context, cannot `reset()` or retry it, and, worst of all, the
error never reaches an error boundary or your logging, so a real bug renders as a generic message
and disappears. The boundary is placed _around_ the component, by its composer, exactly like
Suspense.

**✕ The component owns its failure**

**`Widget.tsx`** ✕

```tsx
export async function Widget({ id }: Props) {
  let data;
  try {
    data = await getWidget(id);
  } catch {
    // swallows the throw; the parent, the
    // boundary, and your logs never see it
    return <div>Couldn't load.</div>;
  }
  return <WidgetBody data={data} />;
}
```

**✓ The composer owns the boundary**

**`Widget.tsx`** ✓

```tsx
export async function Widget({ id }: Props) {
  // Let it throw. The boundary the PARENT
  // placed (§12.1, §12.6) picks the fallback,
  // can retry it, and reports it.
  const data = await getWidget(id);
  return <WidgetBody data={data} />;
}
```

The trap wears a client disguise too, and it is the more common one. A data hook returns
`{ data, error }`, which practically invites you to branch on `error` in the component and render a
private message, burying the failure exactly as the server `try/catch` did: the boundary you placed
never fires, and your logging never sees it. **Make the hook throw instead**, so the same boundary
catches server and client failures alike. Most libraries have a switch for it (SWR's `suspense`,
TanStack Query's `throwOnError` or `useSuspenseQuery`); if yours does not, rethrow it yourself.

**✕ Branch on the hook**

**`ProgramCard.tsx`** ✕

```tsx
'use client';
export function ProgramCard({ id }: Props) {
  const { data, error } = useProgram(id);
  // same swallow, client-side: the
  // boundary and the logs never see it
  if (error) return <div>Couldn't load.</div>;
  return <CardBody data={data} />;
}
```

**✓ Let the hook throw to the boundary**

**`ProgramCard.tsx`** ✓

```tsx
'use client';
export function ProgramCard({ id }: Props) {
  // throwOnError (or suspense) sends the
  // failure to the nearest boundary, §12.1
  const { data } = useProgram(id, { throwOnError: true });
  return <CardBody data={data} />;
}
```

The caveat is the same one as loading and empty ([§11.6](11-suspense-streaming.md#orthogonal)): **an
expected condition is not an error.** An empty result, a failed form validation, a missing record
the user asked for by id, these are normal outcomes you _return_ (a value, an empty state,
`notFound()`), not exceptions you throw. Boundaries are for the genuinely unexpected: the fetch that
fell over, the invariant that broke. Throwing for the expected turns a boundary into control flow
and buries real failures in the noise.

> **Loading and failing are the same shape**
>
> Everything in this chapter rhymes with [§11](11-suspense-streaming.md) on purpose. A region has
> two ways to not-yet-show its content: it is still waiting, or it broke. Suspense handles the
> first, an error boundary the second, and in well-built UI they are declared together, around the
> same region, at the same granularity. A widget that has its own `<Suspense>` but no boundary is
> half-finished; a segment with `loading.tsx` but no `error.tsx` is a page that streams beautifully
> right up until the moment it blanks.

## <a id="route-contract"></a>12.8 Not-found, forbidden and unauthorized are part of the route

Errors are not the only way a segment can fail to render its content, and the others deserve the
same server-side treatment. **`Next.js`** **`Very important`** The client-first versions are easy to
spot: a page that fetches in an effect and, when the record is missing, renders "Not found" with a
`200` status (a soft 404 that search engines index); a component that calls `router.push("/404")`
during render; error UIs that branch on a custom property of the thrown error, which works in
development and silently stops working in production, where server error messages and custom fields
are stripped and only a `digest` reaches the client.

- **Missing:** call `notFound()` on the server where the data layer comes back empty, and give the
  segment a `not-found.tsx` that renders inside its layout, so the shell and navigation stay intact.
- **Not allowed:** `forbidden()` and `unauthorized()` do the same for 403 and 401 with
  `forbidden.tsx` and `unauthorized.tsx`. They are still experimental (behind
  `experimental.authInterrupts`); until you enable them, `redirect()` to a sign-in or "no access"
  route is the stable equivalent. Call them from the data layer that performs the check
  ([§19.4](19-network-boundary.md#dal)).
- **Unexpected:** `error.tsx` per segment, always wired to `reset` so the user can try again, and
  showing the `digest` so a support request can be matched to the server log. Report the server side
  from `instrumentation.ts`'s `onRequestError` hook rather than from the client boundary, which
  never sees the real message.
- **Expected failures are values**, as [§12.7](#no-own-errors) says: a validation error returned
  from an action, not a throw.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                                                                                                | Scope         | Importance           |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| Components **never define their own error states**; a boundary placed around them does.                                                                                                                                             | **`React`**   | **`Critical`**       |
| Put an **`error.tsx` at every segment** you want a failure contained to; depth is the blast radius.                                                                                                                                 | **`Next.js`** | **`Critical`**       |
| Remember what a segment's `error.tsx` **cannot catch**: its own layout, the root layout (`global-error.tsx`), and event handlers.                                                                                                   | **`Next.js`** | **`Very important`** |
| Isolate independent regions with **parallel-route slots**, each with its own `error.tsx`.                                                                                                                                           | **`Next.js`** | **`Very important`** |
| Below the segment, wrap units in a **custom boundary paired with Suspense**; the grid stays a server component.                                                                                                                     | **`React`**   | **`Very important`** |
| **Expected conditions are not errors**: return an empty state or `notFound()`; throw only the unexpected.                                                                                                                           | **`React`**   | **`Critical`**       |
| Missing and forbidden are server decisions: `notFound()`, `forbidden()`/`unauthorized()` or `redirect()` from the data layer, never a soft 404 rendered by the client. Error UIs use `reset` and `digest`, not custom error fields. | **`Next.js`** | **`Very important`** |

> **Where to go deeper**
>
> [Next.js: Error Handling](https://nextjs.org/docs/app/getting-started/error-handling) is the
> reference for `error.tsx`, `global-error.tsx`, and the expected-vs-uncaught distinction.
> [React: error boundaries](https://react.dev/reference/react/Component#catching-rendering-errors-with-an-error-boundary)
> explains what render boundaries do and do not catch, and
> [react-error-boundary](https://github.com/bvaughn/react-error-boundary) is the component most
> teams reach for below the segment level.

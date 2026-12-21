[← Contents](index.md)

_Chapter 15 · Part C: Decouple the Parts_

# Minimize the Wires

_Every prop, callback, and context read is a wire: a dependency connecting two parts of the UI.
Wires are not free: each one couples a component's future to its neighbors'. This chapter is about
keeping components independent, and why repetition beats plumbing._

## <a id="cost"></a>15.1 The cost of a wire

When a parent fetches data and passes it down, the parent stops being a layout concern and becomes a
**data router**. It must know what every descendant needs, fetch the union of it, and thread it
through. And from that moment, three components change together forever. Child B needs one more
field? You edit Child B, the parent's fetch, and the prop signature in between. Multiply by every
feature for the life of the product and the parent becomes what this guide calls a _coupling layer_:
a component whose main job is re-wiring everyone else's requirements.

The rule that falls out of this is blunt: **never pass a child anything the parent does not itself
need.** **`React`** **`Critical`** If the parent isn't using the data (isn't branching on it, isn't
laying it out), the parent is just a wire, and wires should be deleted. Legitimate exceptions:
identity (an `id` the child will use to ask its own questions), composition (`children` and other
slots), and configuration the parent genuinely owns (a variant, a size).

```mermaid
flowchart TB
  subgraph DR["Prop drilling: the coupling layer"]
    direction TB
    DF("fetch: everything · all the data"):::amber
    DF --> DPar("Parent: knows everyone's requirements"):::amber
    DPar -->|"props & data"| DA("Child A"):::neutral
    DPar -->|"props & data"| DB("Child B"):::neutral
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style DR fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
```

```mermaid
flowchart TB
  subgraph IN["Independent components"]
    direction TB
    IP("Parent: layout only"):::blue
    IP -->|"id only"| IA("Child A: asks itself"):::green
    IP -->|"id only"| IB("Child B: asks itself"):::green
    IA --> DL("Data layer, deduped<br/>getProgram(id) · 1 real request"):::blue
    IB --> DL
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style IN fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The same three components, wired two ways. Left: the parent fetches once and drills: every
> requirement change touches three files. Right: children ask the data layer themselves; the dedupe
> layer ([§16](16-dedupe-caching.md)) collapses their identical questions into one real request.

## <a id="repetition"></a>15.2 Repetition over dependency

The instinct that produces drilling is a good one: _don't fetch the same thing twice_. For most of
React's history, the only way to honor it was to fetch once at the top and share downward. Hooks and
context were the first crack in that constraint; in Next, deduped fetches and cached functions
remove it entirely. **It is better for two components to ask the same question independently than to
be wired together**, because the framework guarantees the question is only answered once per
request. **`Next.js`** **`Very important`**

**✕ Parent as data router**

**`app/programs/[id]/page.tsx`** ✕

```tsx
export default async function Page({ params }) {
  const { id } = await params;
  // This fetches the union of every child's needs.
  const program = await getProgram(id);
  return (
    <>
      <ProgramHeader name={program.name} status={program.status} sponsor={program.sponsor} />
      <ProgramStats enrolled={program.enrolledCount} completed={program.completedCount} />
    </>
  );
}
```

> The Header needs one more field? Edit Header, Page, and `getProgram`: three files, every time.

**✓ Independent children, deduped data layer**

**`app/programs/[id]/page.tsx`** ✓

```tsx
export default async function Page({ params }) {
  const { id } = await params;
  // The only wire is identity.
  return (
    <>
      <ProgramHeader programId={id} />
      <ProgramStats programId={id} />
    </>
  );
}
```

**`components/program/ProgramHeader.tsx`** ✓

```tsx
export async function ProgramHeader({ programId }) {
  /* It asks for itself; the dedupe layer
     makes this free (§16). */
  const program = await getProgram(programId);
  return <header>{program.name} …</header>;
}
```

Both `ProgramHeader` and `ProgramStats` call `getProgram(id)`; only one real request happens,
because the data layer is deduped ([§16](16-dedupe-caching.md) covers the mechanics:
[`cache()`](https://react.dev/reference/react/cache), fetch dedupe, SWR keys). The page went from a
data router back to what it should be: structure. And each child is now **portable**: drop it into
any page, any parallel route, any dialog, hand it an id, and it works.

> **This works on both sides of the boundary**
>
> Server-side, independence is free via `React.cache()` and fetch dedupe. Client-side, the same
> pattern holds with `useSWR`/React Query: two components calling `useProgram(id)` share one cache
> entry and one request. What you should _not_ do is hand-roll it: a fetch in an effect has no
> dedupe layer, so drilling becomes "necessary" again. The anti-patterns feed each other.

One instinct still fights this: the components don't need the _same_ data, so sharing one query
feels wasteful. Picture the page-level header and the page-level content area of a program page. The
header needs `name` and `status`; the content area needs `description` and `status`. Overlapping,
but not identical, and the old instinct says either drill one fetch down from the page or write two
narrow queries so nobody over-fetches. Resist both. **`Next.js`** **`Very important`** When the
difference between the fields is not meaningfully more expensive to query (and for columns on the
same row, it almost never is), both components should call **the same canonical query**, redundant
fields and all. Dedupe collapses the two calls into one execution, so the page pays for one query
either way; the redundancy costs nothing, and what it buys is the decoupling: each region asks for
itself, neither knows the other exists, and no wire or bespoke per-component query has to be
maintained.

```mermaid
flowchart LR
  subgraph PG["/programs/42"]
    direction TB
    hh("ProgramHeader<br/>needs: name · status"):::blue
    cc("ProgramDetails<br/>needs: description · status"):::green
  end
  hh --> Q("getProgram(42)<br/>asked twice · React.cache(): runs once"):::blue
  cc --> Q
  Q --> DB("database · 1 query, total"):::amber
  linkStyle default stroke:#737373,stroke-width:1.5px
  style PG fill:#ffffff,stroke:#e0e0e0,color:#171717,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

> Two regions of the same page, needing overlapping-but-different fields of the same program. Each
> calls the one canonical `getProgram(42)` and reads the fields it cares about; the cache collapses
> the two calls into a single execution, so the database sees one query either way. Writing two
> narrow queries (or drilling one fetch down from the page) would save nothing measurable and cost
> the independence: with the shared query, either region can move, stream, or disappear without the
> other noticing. The same logic holds client-side with a shared SWR key
> ([§16.3](16-dedupe-caching.md#client)).

The same two regions also split cleanly along _route_ lines. If the details region should change
with nested sub-views (activity, history, settings) while the header stays put, make the regions
**[parallel-route slots](https://nextjs.org/docs/app/api-reference/file-conventions/parallel-routes)**
([§14.3](14-blocking-requests.md#parallel-routes)): the layout renders `@header` and `@details` side
by side, and `@details` carries its own sub-routes, so a navigation swaps only that slot. The dedupe
holds across the split: both slots render in the same server request, so their `getProgram(42)`
calls still collapse into one execution.

**app/programs/[programId]/ - the regions become slots; only @details navigates** ✓

```text
[programId]/
├── layout.tsx             renders {header} + {details}
├── @header/
│   ├── page.tsx           getProgram(42): name · status
│   └── default.tsx
└── @details/
    ├── page.tsx           getProgram(42): description · status
    ├── activity/page.tsx  /programs/[id]/activity: only this slot changes
    └── default.tsx
```

> Navigating to a nested sub-view re-renders the `@details` subtree alone; the header slot keeps its
> state on soft navigations ([§14.3](14-blocking-requests.md#slot-subroutes)) and falls back to its
> `default.tsx` on hard loads. Each slot still asks the canonical question for itself, and the
> request-scoped cache still answers it once.

## <a id="streaming"></a>15.3 Independence changes how the page streams

Wiring isn't just a maintenance cost; it determines where your Suspense boundaries _can go_. A
boundary must sit above whatever awaits. If the parent fetches and drills, the boundary is forced
above the parent: the whole subtree is one all-or-nothing unit, gated by its slowest request. If
children fetch for themselves, each child gets its own boundary inside the parent: the structure
renders instantly and each region streams in as its answer arrives.

```mermaid
flowchart TB
  subgraph ON["Parent fetches & drills"]
    direction TB
    OS("⏳ Suspense: forced above Parent"):::amberdash
    OS --> OP("Parent: awaits everything"):::amber
    OP --> OA("Child A"):::neutral
    OP --> OB("Child B"):::neutral
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style ON fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
```

```mermaid
flowchart TB
  subgraph MA["Children fetch for themselves"]
    direction TB
    MP("Parent: renders instantly"):::blue
    MP --> M1("⏳ Suspense → Child A: self-fetching"):::amberdash
    MP --> M2("⏳ Suspense → Child B: self-fetching"):::amberdash
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style MA fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

> Boundary placement follows the data. Drilled props force one big boundary above the parent;
> self-fetching children let each region suspend (and stream) on its own. Full treatment of boundary
> placement in [§11](11-suspense-streaming.md).

## <a id="callbacks"></a>15.4 Callbacks up are wires too

Passing data down is half the coupling story; the other half is children reporting back up. A
callback prop that exists so a child can tell its parent "something changed, please
refetch/re-render" is a wire pointing the other direction, and it usually means the coordination is
happening at the wrong layer. **Communicate through shared infrastructure instead of through
parents**: **`React`** **`Critical`**

- **The URL**: filters, tabs, selection, pagination. A filter bar that calls `router.replace()` with
  new search params doesn't need to know a table exists; the table re-renders because the page's
  inputs changed ([§9](09-server-resolvable-state.md)).
- **Cache invalidation**: after a mutation,
  [`revalidatePath`](https://nextjs.org/docs/app/api-reference/functions/revalidatePath)/[`revalidateTag`](https://nextjs.org/docs/app/api-reference/functions/revalidateTag)
  on the server, or SWR/React Query invalidation on the client. Every component reading that data
  updates, with no parent orchestrating ([§16](16-dedupe-caching.md); the full mutation cycle is
  drawn in [§5.8](05-client-server-boundaries.md#refresh)).

Concretely: the callback you will be tempted to add most often is `onSuccess`: a mutation button
reporting up so someone can refetch. Here is the same button, wired and wireless:

**✕ Reports up through a wire**

**`PublishButton.tsx`** ✕

```tsx
'use client';
function PublishButton({ programId, onSuccess }: Props) {
  return (
    <Button
      onClick={async () => {
        await publishProgram(programId);
        onSuccess();
      }}
    >
      Publish
    </Button>
  );
}
```

> The button must be handed a wire: someone above must exist, must care, and must never change
> shape.

**✓ Invalidates the data's name**

**`PublishButton.tsx`** ✓

```tsx
'use client';
function PublishButton({ programId }: Props) {
  return (
    <Button
      onClick={() =>
        startTransition(async () => {
          /* The action revalidates its
             tag (§5.8); or, inside an
             SWR island, mutate the key: */
          await publishProgram(programId);
          await mutate(['program', programId]);
        })
      }
    >
      Publish
    </Button>
  );
}
```

> No wire: the mutation invalidates the name the data lives under, and every reader refires on its
> own.

The _name_ (a cache tag, a search param, an SWR key) is the entire contract between the leaf and its
surroundings. This is deliberately the same `PublishButton` as
[§5.7](05-client-server-boundaries.md#self-contained)–[§5.8](05-client-server-boundaries.md#refresh):
that chapter argues the pattern as _boundary placement_ (the leaf is the only client component, so
the tree stays server), this one argues it as _wiring_ (the leaf holds zero references to its
surroundings, so the tree stays decoupled). Same code, two independent reasons it's right, and the
two failures arrive together, too.

Which is worth saying explicitly: the God component
([§5.9](05-client-server-boundaries.md#god-components)) is the maximal version of _this chapter's_
failure as much as that one's. In wire terms, a `useProgramsManager()` that returns nine things has
nine wires into every consumer; the tree stops being a tree of components and becomes a distribution
network for one object's shape. Every feature threads new props through components that don't use
them, every signature change ripples to every consumer. And because that same hook says
`"use client"` at the top, the wiring cost and the boundary cost compound: the structure that
couples everything is the structure that client-renders everything.

Legitimate exceptions: genuinely local, ephemeral coordination: a form field telling its form it
changed, a listbox item telling its listbox it's highlighted. The test is whether the two components
form _one_ composite widget with one responsibility, or whether a callback is smuggling app-level
data flow through the component tree.

## <a id="portability"></a>15.5 Portability: components you can pick up and move

Everything above argued wires are expensive to _maintain_. The payoff for cutting them has a name:
**portability**. A component whose data arrives through props can never leave its page without the
wires coming along: whoever hosts it next must fetch the same data, hold the same state, and pass
the same callbacks, so "move the stats card to the dashboard" becomes a plumbing project. A
component that addresses its data by name (a fetch keyed by its own props on the server, an SWR key
on the client, a search param it reads itself) moves as **one line of JSX**. The dedupe layers of
[§16](16-dedupe-caching.md) are what make this free: wherever the component lands, its question
collapses into the cache with everyone else's.

```mermaid
flowchart LR
  subgraph WI["Wired"]
    direction LR
    WA("Page A: fetches, owns state<br/>passes rows · loading · onRefresh"):::amber
    WA --> WS("ProgramStats"):::neutral
    WS -->|"move it"| WB("Page B: must fetch<br/>+ re-wire all three"):::red
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style WI fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart LR
  subgraph SE["Self-contained"]
    direction LR
    SA("Page A: just places it"):::blue
    SA --> SS("ProgramStats<br/>asks for its own data, by key"):::green
    SS -->|"move it: one line"| SB("Page B: same key,<br/>same cache (§16)"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SE fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> Why wires cost more than maintenance. The wired component's requirements live in its host, so
> every move re-plumbs them; the self-contained component names its data and can be placed on any
> page, in any layout, and the dedupe layers make its repeated question free.

Portability is what makes a codebase _malleable_: pages stop being wiring diagrams and become
compositions. The mechanism that keeps compositions flexible across the server/client boundary is
the **slot**: any JSX-valued prop (`children` included). Slots work in _both directions_, and the
two directions have different rules worth keeping straight. A **server component can use client
components freely**: import them, render them, pass them into other components' slots; that
direction is always allowed. A **client component cannot import a server component**, but it can
_receive_ one through a slot ([§5.4](05-client-server-boundaries.md#children-pattern)): the server
renders the content first, and the client shell places the finished output without ever owning it.

**app/programs/page.tsx - a server page slots BOTH kinds into a client shell** ✓

```tsx
export default function Page() {
  return (
    <ResizableSplit
      {/* client leaf into a client shell's slot */}
      left={<ProgramFilters />}
      {/* SERVER component into the same client shell:
          rendered on the server, passed through as output */}
      right={<ProgramTable />}
    />
  );
}
```

> The page is a server component, so it can compose freely: it imports the client shell and the
> client leaf, renders the server table, and hands all of them to slots.

**components/layout/ResizableSplit.tsx - client shell with two slots** ✓

```tsx
'use client';
export function ResizableSplit({ left, right }: ResizableSplitProps) {
  const [ratio, setRatio] = useState(0.3);
  return (
    <div className='flex h-full'>
      <div style={{ flexBasis: `${ratio * 100}%` }}>{left}</div>
      <DragHandle onDrag={setRatio} />
      <div className='min-w-0 grow'>{right}</div>
    </div>
  );
}
```

> The shell owns exactly one thing: the divider. It has no idea one of its slots is server-rendered
> HTML and the other is an interactive client leaf, which is the point: slots make the boundary
> invisible to the component that hosts them.

Now notice what this composition buys. `ProgramTable` can move to the dashboard, a drawer, or a
report page and it brings its data with it. `ProgramFilters` can be dropped next to any table that
reads the same search params. And the shell can be swapped (split panes today, tabs next quarter)
without touching either occupant, because neither occupant ever knew about the other. Three
components, zero wires among them: every one of them is portable independently.

## <a id="dialogs"></a>15.6 Dialogs are encapsulation boundaries

A dialog is the cleanest test of this chapter's discipline, because it is a complete interaction in
one component: a trigger opens it, a body collects input (often against a fetched list of options),
and a mutation closes it. **`React`** **`Very important`** Count the wires the naive version borrows
from its host: the open flag lifted into the page, the options fetched and _awaited at the page
level_ and drilled down, an `onSubmit` callback up, an `onSuccess` refresh callback after that. Five
wires for one interaction. The host re-renders on every open and close, the page pays a server-side
gate for data nothing on screen renders from ([§14.5](14-blocking-requests.md#no-bystanders)), and
the dialog cannot move anywhere without re-plumbing all of it ([§15.1](#cost),
[§15.5](#portability)).

The encapsulated version keeps all three concerns inside:

- **State: the open flag lives with the trigger.** The button that opens the dialog owns whether it
  is open ([§5.7](05-client-server-boundaries.md#self-contained)); the page never knows. Opening and
  closing re-render one leaf, not the host tree.
- **Data: a dialog's options are never page-level data.** Nothing on screen renders from them while
  the dialog is closed, so awaiting them at the page level is a pure bystander gate. They have
  exactly two good homes: a client-side fetch that fires when the dialog opens
  ([§16.3](16-dedupe-caching.md#client)), or a streamed, unawaited promise the dialog's interior
  resolves with `use()` behind its own boundary (the full mechanics are
  [§11.4's worked example](11-suspense-streaming.md#skeletons-example)).
- **Mutations: the dialog imports its own server action.** Submission and its pending state live
  inside; completion propagates by invalidating the name, never by a callback wire:
  `revalidateTag`/`revalidatePath` or `router.refresh()` for server-rendered consumers
  ([§5.7](05-client-server-boundaries.md#self-contained)), a keyed `mutate` when the consumer is
  legitimately client-side ([§15.4](#callbacks)).

**✕ Five wires for one interaction**

**`ProgramHeader.tsx`** ✕

```tsx
'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';

export function ProgramHeader({ programId, invitable }) {
  const [open, setOpen] = useState(false);
  const router = useRouter();

  /* The host holds the dialog's state, its
     data (awaited at the page level), and
     both ends of its mutation. */
  return (
    <>
      <h1>Program</h1>
      <Button onClick={() => setOpen(true)}>Invite member</Button>
      {open && (
        <InviteMemberDialog
          people={invitable}
          onClose={() => setOpen(false)}
          onSubmit={inviteMember}
          onSuccess={() => router.refresh()}
        />
      )}
    </>
  );
}
```

**✓ One wire: identity**

**`ProgramHeader.tsx`** ✓

```tsx
'use client';
import { InviteMemberButton } from './InviteMemberButton';

export function ProgramHeader({ programId }) {
  /* The trigger owns the dialog: its open
     state, its data, and its mutation all
     live inside. The host passes identity
     and nothing else. */
  return (
    <>
      <h1>Program</h1>
      <InviteMemberButton programId={programId} />
    </>
  );
}
```

> One identity prop is the entire contract. The same button now drops into the page header, a row's
> action menu, or an empty state without touching the host, which is the portability test of
> [§15.5](#portability) passed by construction.

Inside the trigger, one detail carries most of the weight: **conditionally render the dialog; never
park it mounted and toggle an `open` prop.** A permanently mounted dialog runs its hooks from the
page's first paint: a client fetch fires for a dialog nobody opened, and a `use()` on a passed
promise suspends for something invisible. "Fetch on open" and "resolve on open" only mean anything
because _open_ means _mounted_:

**✕ Always mounted, told to hide**

**`InviteMemberButton.tsx`** ✕

```tsx
'use client';
import { useState } from 'react';

export function InviteMemberButton({ programId }) {
  const [open, setOpen] = useState(false);

  /* Mounted from the first paint: its
     hooks run, its fetch fires, and a
     use() would suspend, all for a
     dialog nobody opened. */
  return (
    <>
      <Button onClick={() => setOpen(true)}>Invite member</Button>
      <InviteMemberDialog open={open} programId={programId} onClose={() => setOpen(false)} />
    </>
  );
}
```

**✓ Conditionally rendered**

**`InviteMemberButton.tsx`** ✓

```tsx
'use client';
import { useState } from 'react';

export function InviteMemberButton({ programId }) {
  const [open, setOpen] = useState(false);

  /* Not rendered until open: no mount,
     no hooks, no fetch, no resolved
     promise. "Open" means "exists". */
  return (
    <>
      <Button onClick={() => setOpen(true)}>Invite member</Button>
      {open && <InviteMemberDialog programId={programId} onClose={() => setOpen(false)} />}
    </>
  );
}
```

And the dialog itself, in both data shapes, each performing **its own mutation**: the server action
is imported by the dialog, submission runs in a transition inside it, and there is no `onSubmit` or
`onSuccess` in its props at all. Consumers find out the way everything else does: the action
revalidates, and server-rendered content refreshes by name ([§15.4](#callbacks)):

**✓ Fetch on open: no data contract**

**`InviteMemberDialog.tsx`** ✓

```tsx
'use client';
import { useTransition } from 'react';
import useSWR from 'swr';
import { inviteMember } from './actions';

export function InviteMemberDialog({ programId, onClose }) {
  /* Data: fetched here, on mount, which
     the trigger has made mean "on open". */
  const { data: people, isLoading } = useSWR(['invitable', programId], () =>
    fetchInvitablePeople(programId),
  );
  const [isPending, start] = useTransition();

  /* Mutation: the dialog's own action.
     No onSubmit wire, no onSuccess. */
  return (
    <Dialog onClose={onClose}>
      <InviteForm
        people={people}
        loading={isLoading}
        pending={isPending}
        onInvite={personId =>
          start(async () => {
            await inviteMember({
              programId,
              personId,
            });
            onClose();
          })
        }
      />
    </Dialog>
  );
}
```

**✓ Streamed promise: warmed data**

**InviteMemberDialog.tsx (promise variant)** ✓

```tsx
'use client';
import { Suspense } from 'react';

export function InviteMemberDialog({ peoplePromise, onClose }) {
  /* Data: a streamed, unawaited promise
     (§14.5). The interior resolves it
     with use() behind this boundary, on
     open; full mechanics in §11.4. */
  return (
    <Dialog onClose={onClose}>
      <Suspense fallback={<OptionsSkeleton />}>
        <InviteDialogContent peoplePromise={peoplePromise} onDone={onClose} />
      </Suspense>
    </Dialog>
  );
}
```

> The interior owns the same dialog-scoped mutation as the client-fetch variant: it imports the
> action itself and closes the dialog when the transition settles. In both shapes the dialog's
> public surface stays identity plus `onClose`: no data props in the first, no callback wires in
> either.

The client-fetch variant is the extreme of this argument, and that is precisely its appeal: with the
options fetched inside on open, the dialog has _no data contract at all_, only identity. Two
different screens can mount the same dialog and share one cache entry through the fetch key instead
of sharing a wire ([§15.2](#repetition), [§16.3](16-dedupe-caching.md#client)). Prefer it whenever
the lookup is cheap; reach for the streamed promise when warming the data ahead of the click is
genuinely worth it. Either way the dialog stays portable, independent, and invisible to its host:
encapsulation is not a style preference here, it is what makes the component safe to move.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                                                                                                                                     | Scope         | Importance           |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------- | -------------------- |
| **Components are as isolated and encapsulated as humanly possible.** A component owns its own data, its own state, and its own behavior; nothing outside it needs to know how it works, and it needs to know nothing about its surroundings beyond the names it's given. | **`React`**   | **`Critical`**       |
| **The wires connecting components are minimized, always.** Every prop, callback, and shared-state link is a dependency to justify; when in doubt, cut the wire and let the cache, the URL, or the component's own question replace it.                                   | **`React`**   | **`Critical`**       |
| **Never pass a child anything the parent doesn't itself need.** Identity, slots, and parent-owned config are the exceptions.                                                                                                                                             | **`React`**   | **`Critical`**       |
| Don't pass external data to children in parallel: **let each child ask the deduped data layer itself**.                                                                                                                                                                  | **`Next.js`** | **`Very important`** |
| Prefer **repetition backed by dedupe** over shared plumbing.                                                                                                                                                                                                             | **`Next.js`** | **`Very important`** |
| App-level communication goes **through the URL or the cache**, not callbacks up the tree.                                                                                                                                                                                | **`React`**   | **`Critical`**       |
| Self-contained interactions (dialogs above all) **carry their own state, data, and mutation**; the consumer passes identity, nothing else.                                                                                                                               | **`React`**   | **`Very important`** |

> **Where to go deeper**
>
> React 19 docs:
> [Passing Data Deeply with Context](https://react.dev/learn/passing-data-deeply-with-context)
> (including its "before you use context" checklist) ·
> [You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect). Next.js
> docs:
> [Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)
> (composition patterns) ·
> [revalidateTag](https://nextjs.org/docs/app/api-reference/functions/revalidateTag). Full list in
> [§24](24-references.md).

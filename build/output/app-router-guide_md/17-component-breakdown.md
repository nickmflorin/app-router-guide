[← Contents](index.md)

_Chapter 17 · Part C: Decouple the Parts_

# Component Breakdown

_Every chapter so far has quietly been about where to draw component lines. This one makes it the
subject: how a server-first mentality changes the way you break a feature into components, why the
splits feel awkward at first, the patterns to reach for, and why one component per file is what
holds the whole scheme together._

> **This changes how you break things apart**
>
> Read this chapter as a warning as much as a guide. The App Router and React 19 **fundamentally
> change how a UI gets broken into components**: where the boundary lines are drawn, where each
> component lives, how a feature is split up, how the pieces are imported, and what each piece is
> allowed to depend on. Every one of those decisions now carries architectural weight: it determines
> what can render on the server, what can stream, what can be cached, and what ships to the browser.
> Which means **when and how something is treated as a component is a highly technical design
> question**, not a visual or UX one. "It looks like one thing in the mock" has never been a weaker
> argument for making it one component than it is in this stack.

## <a id="axes"></a>17.1 The axes of a split have changed

Traditional React taught one decomposition instinct: split by _visual shape and reuse_. A card here,
a toolbar there, extract when you see it twice. Those considerations still exist, but server-first
demotes them, because three harder axes now come first:

- **The boundary axis: server or client.** A component either stays on the server (renders to HTML,
  ships no JS, may be `async`) or crosses to the client (hydrates, interacts, costs bundle). One
  component cannot be both, so anything that mixes "renders known content" with "handles
  interaction" is two components waiting to be separated ([§5](05-client-server-boundaries.md)).
- **The data axis: one component per independent question.** Each independent data need becomes its
  own `async` server component, because the component is the unit that can await, suspend, and
  stream on its own ([§14](14-blocking-requests.md), [§15](15-minimize-the-wires.md)). Splitting by
  data is what makes parallelism and streaming fall out for free.
- **The containment axis: frame or content.** The known frame renders immediately and reserves
  space; the unknown content suspends inside it. If one component renders both, the frame is hostage
  to the content's data ([§10](10-containers-content-shifting.md), [§11](11-suspense-streaming.md)).

This is why server-first decomposition feels **awkward at first**. The old instinct says a program
card is obviously one component: it is one visual thing. The new axes say it is at least three: a
frame that is known, a stats region that awaits data, and a menu that interacts. Cutting along those
seams feels like over-fragmenting until you notice what each fragment is: exactly one capability.
One frames, one fetches, one interacts. The seams follow _capabilities_, not the visual outline, and
every capability can then be moved, cached, streamed, or shipped (or not shipped) independently.

> **The instinct to retrain**
>
> "Is this one visual thing?" is no longer the question. The questions are: does any part of this
> wait for data the rest doesn't? Does any part of this interact while the rest just renders? If
> either answer is yes, the component line goes _there_, even when the mock shows a single seamless
> card.

## <a id="worked"></a>17.2 The same card, broken both ways

Here is the old-world version: one file, one component, visually faithful to the mock, and wrong on
all three axes.

**ProgramCard.tsx - one component, three capabilities welded together** ✕

```tsx
'use client';
export function ProgramCard({ programId }: { programId: number }) {
  const { data, isLoading } = useProgramStats(programId);
  const [menuOpen, setMenuOpen] = useState(false);

  if (isLoading) return <CardSkeleton />;

  return (
    <section className='card'>
      <header>
        <h3>Program</h3>
        <Menu open={menuOpen} onToggle={setMenuOpen}>
          …
        </Menu>
      </header>
      <StatRow stats={data} />
    </section>
  );
}
```

> Because the menu needs a click, the whole card is client code; because the stats need data, the
> whole card (frame included) hides behind `isLoading`; and because it is one component, none of it
> can stream, cache, or ship independently. The header that required nothing waits for everything.

Cut along the capability seams instead and the card becomes a small folder:

**components/programs/card/ - one capability per file** ✓

```text
card/
├── ProgramCard.tsx               server: the known frame
├── ProgramCardStats.tsx          server, async: one data question
├── ProgramCardStatsSkeleton.tsx  the fallback, colocated (§11)
├── ProgramCardMenu.tsx           client: the trigger, the only first-paint JS
└── ProgramCardMenuPanel.tsx      client: the floating layer, loaded on demand
```

**ProgramCard.tsx - server: frame renders immediately, reserves space** ✓

```tsx
export function ProgramCard({ programId }: { programId: number }) {
  return (
    <section className='card'>
      <header className='flex items-center justify-between'>
        <h3>Program</h3>
        <ProgramCardMenu programId={programId} />
      </header>
      <div className='h-24'>
        <Suspense fallback={<ProgramCardStatsSkeleton />}>
          <ProgramCardStats programId={programId} />
        </Suspense>
      </div>
    </section>
  );
}
```

> The frame is a server component with no data and no state: it paints on the first byte, reserves
> the stats region's height, and composes the other capabilities without owning them.

**ProgramCardStats.tsx - server, async: exactly one question** ✓

```tsx
export async function ProgramCardStats({ programId }: { programId: number }) {
  // React.cache'd (§16): duplicate askers collapse into one execution.
  const stats = await getProgramStats(programId);
  return <StatRow stats={stats} />;
}
```

> The whole file is one await and one render. That smallness is not tidiness for its own sake: it is
> what lets this region suspend and stream alone while the frame and the menu never wait.

**ProgramCardMenu.tsx - client: the trigger is the card's entire first-paint cost** ✓

```tsx
'use client';
import dynamic from 'next/dynamic';

const ProgramCardMenuPanel = dynamic(() =>
  import('./ProgramCardMenuPanel').then(m => m.ProgramCardMenuPanel),
);

export function ProgramCardMenu({ programId }: { programId: number }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <IconButton aria-label='Program actions' onClick={() => setOpen(o => !o)} />
      {/* Nothing below exists - as DOM or as JS - until the first click. */}
      {open && <ProgramCardMenuPanel programId={programId} onClose={() => setOpen(false)} />}
    </>
  );
}
```

> The menu is a floating element that is closed by default, which makes it the purest case of the
> [§8](08-bundle-size-code-splitting.md) test: it is not needed on first render. So it is deferred
> twice. The conditional mount defers its _render_ until the click, and `dynamic`
> ([§8.3](08-bundle-size-code-splitting.md#heavyweight)) defers its _download_ until the same click.
> The trigger button above is the only code in the card's first-paint bundle. The general
> trigger/panel split, including how to keep it under a UI library's compound API, is
> [§8.4](08-bundle-size-code-splitting.md#triggers).

**ProgramCardMenuPanel.tsx - client: the floating layer, mounted and downloaded on demand** ✓

```tsx
'use client';
export function ProgramCardMenuPanel({
  programId,
  onClose,
}: {
  programId: number;
  onClose: () => void;
}) {
  const [isPending, startTransition] = useTransition();
  return (
    <Popover onClose={onClose}>
      <MenuItem
        disabled={isPending}
        onSelect={() =>
          startTransition(async () => {
            const { error } = await archiveProgram(programId);
            if (error) toast.error(error);
            else onClose();
          })
        }
      >
        Archive
      </MenuItem>
    </Popover>
  );
}
```

> Still the self-contained leaf of [§5.7](05-client-server-boundaries.md#self-contained): it knows a
> name (`programId`), fires an action, and holds zero references to its surroundings. Splitting it
> from its trigger is not ceremony. This file is a separate chunk that most visitors never download,
> because most visits never open the menu.

Count what the "awkward" split bought: the frame paints immediately ([§4](04-ssr.md)), the stats
stream into reserved space without moving anything ([§10](10-containers-content-shifting.md),
[§11](11-suspense-streaming.md)), the menu trigger is the entire first-paint bundle cost and the
panel behind it downloads only for users who open it ([§8](08-bundle-size-code-splitting.md)), the
data question dedupes with every other asker ([§16](16-dedupe-caching.md)), and all five files are
independently portable ([§15.5](15-minimize-the-wires.md#portability)). None of that is achievable
while the card is one component, because every one of those behaviors attaches to a component
boundary.

## <a id="catalog"></a>17.3 The pattern catalog

The recurring shapes, in one place. Each is defined in depth in its home chapter; this table is the
index you skim while decomposing a feature.

| Pattern                     | Job                                                                                                                                                                            | Home                                                                                                    |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------- |
| **Known frame**             | Server component that renders chrome and reserves space; contains the unknown, never waits for it.                                                                             | [§10](10-containers-content-shifting.md)                                                                |
| **Async region**            | `async` server component owning exactly one data question; the unit of suspending and streaming.                                                                               | [§11](11-suspense-streaming.md), [§14](14-blocking-requests.md)                                         |
| **Colocated skeleton**      | The async region's fallback, next to the component whose shape it mirrors.                                                                                                     | [§11.4](11-suspense-streaming.md#skeletons)                                                             |
| **Interaction leaf**        | Smallest client component containing the interaction atom; self-contained via names (key, tag, param), not wires.                                                              | [§5.2](05-client-server-boundaries.md#push-down), [§5.7](05-client-server-boundaries.md#self-contained) |
| **Client shell with slots** | Client wrapper owning one interaction (open, drag, select); server content passes through JSX-valued props.                                                                    | [§5.4](05-client-server-boundaries.md#children-pattern), [§15.5](15-minimize-the-wires.md#portability)  |
| **Thin provider**           | [Context provider](https://react.dev/learn/passing-data-deeply-with-context) as a client wrapper around `{children}`, rendered as deep as possible; converts nothing below it. | [§5.4](05-client-server-boundaries.md#children-pattern)                                                 |
| **Wrapped third party**     | One-line `"use client"` re-export that gives an undeclared library a boundary and your import graph a seam.                                                                    | [§5.5](05-client-server-boundaries.md#third-party)                                                      |
| **Lazy heavyweight**        | Client component loaded on interaction via [`dynamic()`](https://nextjs.org/docs/app/guides/lazy-loading); charts, editors, anything that shouldn't tax first render.          | [§8](08-bundle-size-code-splitting.md)                                                                  |

## <a id="sequence"></a>17.4 The decomposition sequence

Applied in order, the axes become a repeatable procedure for any page or feature:

```mermaid
flowchart TB
  S1("1 · Draw the known frame<br/>layout, containers, chrome: renders on the first byte · §2, §10"):::blue
  S1 --> S2("2 · One async component per data question<br/>independent questions fetch in parallel, never chained · §14, §15"):::neutral
  S2 --> S3("3 · Contain each unknown<br/>reserved container + Suspense + colocated skeleton · §10, §11"):::neutral
  S3 --> S4("4 · Push interactivity into leaves<br/>'use client' on interaction atoms; shells receive slots · §5, §7"):::neutral
  S4 --> S5("5 · One component per file, always<br/>the file is the unit of the boundary; splits stay cheap · §8"):::green
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The decomposition sequence. Frame first, then data, then containment, then interactivity; the
> one-component-per-file rule at the end is what keeps every earlier step reversible and every later
> refactor a file move instead of surgery.

## <a id="composability"></a>17.5 Composability: the pieces must reassemble

Decomposition has a second half this chapter has so far taken for granted: **the pieces have to go
back together.** **`React`** **`Critical`** A composite is only truly broken down if its parts can
be reassembled in JSX, each carrying its own capabilities and nothing else. The failure mode is the
component that can only be used through a configuration prop:
`items={[{ label, href, onClick, badge }]}`. The shape looks tidy (one component, one prop), and it
usually ships in two layers that make it feel even tidier: a shared library component that accepts
the config and iterates over it, and an app wrapper that builds the config. But the config prop
fuses the layers right back together: it is markup encoded as data, and whatever _any_ item needs,
the _whole_ composite now needs.

**AppNav.tsx (in @internal-ui-lib, the shared library)** ✕

```tsx
'use client';
import Link from 'next/link';

export function AppNav({ items }: AppNavProps) {
  /* The library iterates; the entries are data. Because any entry MAY
     carry an onClick, this must be a client module, and so must anything
     that builds an items array. The fusion is in the API. */
  return (
    <nav>
      {items.map(item =>
        item.onClick ? (
          <button key={item.label} onClick={item.onClick}>
            {item.label}
          </button>
        ) : (
          <Link key={item.label} href={item.href}>
            {item.label}
            {item.badge != null && <Badge>{item.badge}</Badge>}
          </Link>
        ),
      )}
    </nav>
  );
}
```

Now follow the two casualties downstream of that API, one per fusion. First the boundary: props that
cross the server/client boundary must be serializable, and a function cannot cross
([§5.4](05-client-server-boundaries.md#children-pattern)). Because _one_ item carries an `onClick`,
the app wrapper that builds the array must be a client component, even though every other item is a
plain `href`. There is no way to mark one entry of an array `"use client"`; the directive marks
modules, and the config shape already fused the entries into one value. Second the data: a client
component cannot await, so the one badge count climbs out of the nav entirely, all the way to a
server parent at the root, which now blocks on one nav item's lookup before the nav (or anything
else) renders: a bystander gate ([§14.5](14-blocking-requests.md#no-bystanders)) at the worst
possible altitude.

**✕ (a) One onClick: the whole nav is client**

**MyAppNav.tsx (in @my-app-ui)** ✕

```tsx
'use client';
import { useState } from 'react';
import { AppNav } from '@internal-ui-lib';

export function MyAppNav({ unread }) {
  /* Client, because ONE item needs a
     handler. The three href items did
     not ask for any of this. */
  const [prefsOpen, setPrefsOpen] = useState(false);

  return (
    <AppNav
      items={[
        { label: 'Dashboard', href: '/dashboard' },
        { label: 'Programs', href: '/programs' },
        {
          label: 'Notifications',
          href: '/notifications',
          badge: unread,
        },
        {
          label: 'Preferences',
          onClick: () => setPrefsOpen(true),
        },
      ]}
    />
  );
}
```

**✕ (b) The fetch climbs to the root**

**`app/layout.tsx`** ✕

```tsx
import { getUnreadCount } from '@/server/alerts';

export default async function RootLayout({ children }) {
  /* A client component cannot await, so
     one nav item's badge count climbs
     here. The ROOT layout now blocks on
     it before the nav, or anything
     else, can render (§14.5). */
  const unread = await getUnreadCount();

  return <Shell nav={<MyAppNav unread={unread} />}>{children}</Shell>;
}
```

This is the thesis of [§2](02-goals.md) failing at component scale: **the granularity of your
known/unknown separation is capped by the granularity of your composition.** When the pieces are
fused, there is nowhere to draw the boundary where known meets unknown, so links that were knowable
at build time render as client JavaScript and wait on a root-level fetch because one sibling clicks
and another counts ([§11.4](11-suspense-streaming.md#skeletons-example)). Embedding parts with
different data needs and different boundary needs into one fused shape is a recipe for
inflexibility. The fix belongs to **the library's export surface**: export the container, and export
the item, _separately_, so the app can assemble and extend them:

**✓ The container, exported alone**

**AppNav.tsx (in @internal-ui-lib)** ✓

```tsx
export function AppNav({ children }) {
  /* No items prop, no iteration, no
     opinion about what an item is, and
     no directive: the container stays
     server-compatible. */
  return <nav className='app-nav'>{children}</nav>;
}
```

**✓ The item, exported alone**

**NavItem.tsx (in @internal-ui-lib)** ✓

```tsx
import Link from 'next/link';

export function NavItem({ href, children }) {
  /* One item, server-compatible, with
     a children slot where a badge (or
     anything else) can land. Extend
     it; don't configure it. */
  return (
    <Link className='nav-item' href={href}>
      {children}
    </Link>
  );
}
```

**MyAppNav.tsx (in @my-app-ui)** ✓

```tsx
import { Suspense } from 'react';
import { AppNav, NavItem } from '@internal-ui-lib';
import { UnreadBadge } from './UnreadBadge';
import { PreferencesItem } from './PreferencesItem';

export function MyAppNav() {
  /* No directive, no data props, nothing awaited at the root. The nav is
     a server component again: the links ship static in the shell, and the
     two capabilities live in leaves below, each alone. */
  return (
    <AppNav>
      <NavItem href='/dashboard'>Dashboard</NavItem>
      <NavItem href='/programs'>Programs</NavItem>
      <NavItem href='/notifications'>
        Notifications
        <Suspense fallback={<BadgeDot />}>
          <UnreadBadge />
        </Suspense>
      </NavItem>
      <PreferencesItem />
    </AppNav>
  );
}
```

> Both bad paths reverse at once. The nav sheds its `"use client"` because the handler now lives in
> one extended item, and the root sheds its await because the badge's fetch moved into the one
> component that renders from it, behind a badge-sized boundary. The nav could equally await server
> data itself if the _whole_ nav depended on it; the point is that it finally has the choice.

The two extended items are each a handful of lines, and each carries exactly one capability:

**✓ The one unknown, isolated**

**`UnreadBadge.tsx`** ✓

```tsx
import { getUnreadCount } from '@/server/alerts';

export async function UnreadBadge() {
  /* The nav's only data need, owned by
     the one piece that renders from it,
     suspending alone inside its item. */
  const count = await getUnreadCount();
  if (count === 0) return null;
  return <Badge>{count}</Badge>;
}
```

**✓ The one client leaf, isolated**

**`PreferencesItem.tsx`** ✓

```tsx
'use client';
import { useState } from 'react';

export function PreferencesItem() {
  const [open, setOpen] = useState(false);

  /* The app extends the library's item
     family with the nav's only
     interactivity; the sheet is
     encapsulated, §15.6-style. */
  return (
    <>
      <NavButton onClick={() => setOpen(true)}>Preferences</NavButton>
      {open && <PreferencesSheet onClose={() => setOpen(false)} />}
    </>
  );
}
```

The test to apply is simple: **can you rebuild the composite from its exported pieces, in JSX, and
put a boundary anywhere you need one?** Configuration is for options; composition is for structure.
A config array of plain serializable values (labels and hrefs) is harmless right up until an entry
needs a capability: a callback, a fetch, a piece of client state. At that moment the entry needs to
become a component, because components are the only unit that can carry a boundary
([§5.4](05-client-server-boundaries.md#children-pattern)), own a data dependency
([§15.6](15-minimize-the-wires.md#dialogs)), and be wrapped in Suspense
([§11.4](11-suspense-streaming.md#skeletons)) on its own.

```mermaid
flowchart TD
  rt("app/layout.tsx · await getUnreadCount()"):::amber
  subgraph CL["use client: the entire nav"]
    d1("Dashboard"):::teal
    p1("Programs"):::teal
    n1("Notifications · badge via prop drill"):::teal
    f1("Preferences · onClick"):::teal
  end
  rt -- "unread, as a prop" --> CL
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef teal fill:#e0f5f9,stroke:#0891b2,color:#0e7490
  style CL fill:#e0f5f9,stroke:#0891b2,rx:8px,ry:8px
  linkStyle default stroke:#737373,stroke-width:1.5px
```

```mermaid
flowchart TD
  rt2("app/layout.tsx · no gate"):::blue
  subgraph SV["MyAppNav (server)"]
    d2("Dashboard"):::blue
    p2("Programs"):::blue
    n2("Notifications · badge awaits its own count"):::amber
    f2("Preferences · the one client leaf"):::teal
  end
  rt2 --> SV
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef teal fill:#e0f5f9,stroke:#0891b2,color:#0e7490
  style SV fill:#ffffff,stroke:#0070f3,rx:8px,ry:8px
  linkStyle default stroke:#737373,stroke-width:1.5px
```

> The same nav, both architectures, colored by fate. Left: the config API makes the whole nav one
> client module (teal), so three static links ship as JavaScript, the badge arrives by prop drill,
> and the root layout carries an await for data only one item renders from. Right: the composed nav
> is a server component; the links are static (blue) and ship in the shell, the badge is the only
> thing that suspends (amber, inside its own item), and Preferences is the only client module
> (teal). Granularity of composition is what lets each piece choose its own boundary and its own
> data, instead of one entry choosing for all of them.

## <a id="one-per-file"></a>17.6 One component per file

This habit sounds like style guidance. In the App Router it is structural, because **the module, not
the component, is the unit that crosses the server/client boundary.** **`React`** **`Critical`**
`"use client"` marks a _file_; every export in it, and everything that file imports, crosses
together ([§5.1](05-client-server-boundaries.md#what-it-means)). The moment a file holds two
components, their fates are welded: a helper component sharing a file with an interactive one
becomes client code it never asked to be; a server-able piece of UI stuck in a client file drags its
imports into the bundle ([§8](08-bundle-size-code-splitting.md)). One component per file means the
import graph _is_ the boundary map: you can read where the client zone starts from the filesystem.

It also keeps every decomposition decision cheap to revise. Splitting a stats region out of a card,
moving a leaf across the boundary, lazy-loading a heavyweight, swapping a shell: each is a file
operation when components live alone, and an untangling when they don't. The awkward-at-first splits
of [§17.1](#axes) stay painless only under this rule; it is the difference between "decomposition is
how the code gets written" and "decomposition is a refactor to schedule." The guide's own examples
practice it everywhere: the sidebar split in [§5.5](05-client-server-boundaries.md#library-leaves),
the SWR pair in [§5.8](05-client-server-boundaries.md#swr-refresh), the card above.

> **Corollaries**
>
> Skeletons live in their own files next to the component they mirror (importable by the frame
> without touching the async region). Barrel files that re-export server and client components
> together undo the legibility, and a barrel that pulls in a client module can widen what ships
> ([§8](08-bundle-size-code-splitting.md)); import from the file, not the folder. And a file that
> suddenly wants a second export is usually a component announcing it has grown a second capability:
> split it.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                                     | Scope         | Importance           |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------- | -------------------- |
| Components split along **capability seams** (boundary, data, containment) before visual or reuse instincts get a vote.                                                   | **`React`**   | **`Critical`**       |
| Anything that mixes "renders known content" with "waits for data" or "handles interaction" is **two components waiting to be separated**.                                | **`React`**   | **`Critical`**       |
| **One component per file.** The module is what crosses the boundary; the filesystem should read as the boundary map.                                                     | **`React`**   | **`Critical`**       |
| Skeletons are **colocated, separate files**; frames import them without touching the async region they stand in for.                                                     | **`Next.js`** | **`Very important`** |
| Decompose in sequence: **frame → data → containment → interactivity**, then keep every split one file.                                                                   | **`React`**   | **`Very important`** |
| A composite is **reassemblable from its pieces in JSX**; config-object APIs (item arrays carrying callbacks or data needs) fuse every part's boundary and data into one. | **`React`**   | **`Critical`**       |

> **Where to go deeper**
>
> [Next.js docs: Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components) -
> the composition-patterns reference this chapter distills: moving client components down the tree,
> passing server components through props, provider placement.
> [React docs: Server Components](https://react.dev/reference/rsc/server-components) and
> ["use client"](https://react.dev/reference/rsc/use-client) - the module-graph semantics underneath
> the one-component-per-file rule.

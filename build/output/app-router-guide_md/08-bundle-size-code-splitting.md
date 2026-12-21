[← Contents](index.md)

_Chapter 8 · Part A: Maximize the Known_

# Bundle Size & Code Splitting

_[§7](07-first-render-js.md) was about the mechanics of keeping JavaScript out of the first render.
This chapter is about the judgment: which dependencies are worth their weight, why a single
heavyweight component can undo the entire known/unknown split, and what all that shipped JavaScript
actually costs the people using the app._

## <a id="tax"></a>8.1 The JavaScript you ship is a tax on the known

Part A is about maximizing what the server can deliver as finished HTML. Every kilobyte of client
JavaScript works against that goal from the other side: the browser has to download it, parse it,
and execute it before the page is truly interactive, and until then the "known" content you worked
so hard to render on the server is sitting there looking ready while doing nothing. A page can be
server-rendered and _still_ feel broken if it ships a megabyte of JavaScript in front of the first
interaction. So bundle size is not a separate performance chore bolted on at the end; it is the same
goal as the rest of Part A, measured at the network instead of the render.

The good news is that the App Router splits code by route automatically: a given page ships the
JavaScript for its own tree, not the whole app. The bad news is that this automatic splitting is
easy to defeat, and the rest of this chapter is a tour of the four most common ways it happens:
pulling in a component so heavy it drags the page down, fusing the known and the unknown into one
undeferrable lump, welding an always-visible trigger to the floating panel it opens, and importing
through barrel files that quietly negate tree-shaking.

## <a id="wholesale"></a>8.2 The wholesale-component trap

Here is the most instructive failure, because it shows how bundle size and the known/unknown thesis
are the same problem. Picture a reports page with a data table. Look at what is actually knowable at
first render: the toolbar, the title, the column headers, the footer, the pagination controls, the
empty-state and the row skeleton are **all known immediately**. The only genuinely unknown part is
the body rows, because those depend on data that has to be fetched.

Now reach for a wholesale data grid, an all-in-one client component like MUI's `DataGrid` that owns
the toolbar, the headers, the rows, the sorting, the virtualization, and the footer in a single
package. You have just fused everything back together. The frame that was knowable is now trapped
inside a client component that cannot render until its bundle downloads and its data arrives.

```mermaid
flowchart LR
  subgraph WH["Wholesale: one fused client component"]
    direction TB
    U1("Header + toolbar"):::amber
    U1 --> U2("Body rows: the only real unknown"):::amberdash
    U2 --> U3("Footer + pagination"):::amber
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style WH fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

```mermaid
flowchart LR
  subgraph CO["Composed: known frame, unknown rows"]
    direction TB
    V1("Toolbar + title: server, instant"):::blue
    V1 --> V2("Column headers: server, instant"):::blue
    V2 --> V3("Suspense: body rows<br/>streams when the data resolves"):::amberdash
    V3 --> V4("Footer + pagination: server"):::blue
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style CO fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

> The same table, two architectures. On the left, a wholesale grid fuses the knowable frame to the
> unknowable rows, so nothing appears until the bundle and the data both arrive. On the right, the
> frame is server-rendered HTML that shows on the first byte, and a [§11](11-suspense-streaming.md)
> boundary wraps only the rows. You cannot get the right-hand behavior out of the left-hand
> component.

The trap is specifically that a wholesale grid takes all three of your best tools off the table at
once. You **cannot wrap Suspense around just the body rows**, because the rows aren't a separate
component. You **cannot show a skeleton over just the rows** while the header stays put, for the
same reason. And you **cannot defer the import of just the rows** and render the known frame
immediately, because the frame and the rows are one import. The composed version, a server-rendered
table shell with a Suspense boundary around a server component that awaits the rows, gets all three
for free.

**app/reports/hours/page.tsx (server component)** ✓

```tsx
import { Suspense } from 'react';

export default function HoursPage() {
  return (
    <table>
      {/* The frame is known on the first byte: server HTML, no client JS. */}
      <TableToolbar />
      <TableHead columns={COLUMNS} />
      {/* Only the rows are unknown, so only the rows suspend. */}
      <Suspense fallback={<RowSkeleton rows={10} />}>
        <HoursRows />
      </Suspense>
      <TableFooter />
    </table>
  );
}
```

The same contrast, seen as an actual page rather than a stack of boxes, makes the trade-off obvious.
It is the anatomy view from [§2](02-goals.md), aimed at one region: watch what happens to the table
when the frame is fused to the rows versus kept separate from them.

```mermaid
flowchart LR
  subgraph WG["Wholesale grid: the whole table waits"]
    direction TB
    R1("Page header: server, instant"):::blue
    R1 --> R2("MUI DataGrid: one client component<br/>toolbar, columns, rows, footer, fused<br/>nothing renders until bundle + data"):::amberdash
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style WG fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

```mermaid
flowchart LR
  subgraph CG["Composed: only the rows wait"]
    direction TB
    W1("Page header: server, instant"):::blue
    W1 --> W2("Toolbar: server"):::blue
    W2 --> W3("Column headers: server"):::blue
    W3 --> W4("Body rows: Suspense<br/>streams into reserved space"):::amberdash
    W4 --> W5("Footer + pagination: server"):::blue
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style CG fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

> The reports page, laid out both ways. On the left, the wholesale grid makes the entire table
> region one blocked client component: the header above it can paint, but the table is blank until
> its bundle and data arrive. On the right, the toolbar, column headers, and footer are server HTML
> that shows instantly, and only the body rows sit behind a [§11](11-suspense-streaming.md)
> boundary, streaming into space the frame already reserved.

## <a id="heavyweight"></a>8.3 Heavyweight imports, and fallbacks that stay light

Sometimes you genuinely need a heavy client component: a rich text editor, a charting library, a
map, a spreadsheet grid whose interactivity you can't rebuild by hand. The rule there is not "never
use it," it is **keep it out of the first-render bundle and give it a light fallback**. In a
data-heavy dashboard, the large tables are loaded lazily for exactly this reason: the route paints
its frame immediately, and the heavy grid streams in behind a skeleton rather than blocking the
whole page on its download.

The mechanics of the dynamic import (the `ssr: false` option, the top-level declaration rule) live
in [§7.3](07-first-render-js.md#dynamic); what matters here is the fallback. **The fallback must be
lighter than the thing it stands in for.** A common mistake is to hand the loading state another
heavy component, or a spinner that itself pulls in an animation library. The fallback should be
cheap, static markup that reserves the right space ([§10](10-containers-content-shifting.md)): a
plain skeleton, sized to match.

**`components/reports/HoursGrid.tsx`** ⚠︎

```tsx
'use client';
import dynamic from 'next/dynamic';

/* The heavy grid is pulled out of the first-render bundle and loaded on
   demand. Its fallback is deliberately minimal: a static skeleton that
   reserves the right height, not another heavy component. */
const DataGrid = dynamic(() => import('./HeavyDataGrid'), {
  loading: () => <RowSkeleton rows={10} />,
  ssr: false,
});

export function HoursGrid({ rows }: { rows: Row[] }) {
  return <DataGrid rows={rows} />;
}
```

> **Deferring a heavy import is a fallback, not a fix**
>
> Lazy-loading a wholesale grid is strictly better than shipping it in the first bundle, but it is
> still the second-best answer. It hides the weight; it doesn't remove it, and the user still pays
> the download the moment the component is needed. Whenever the frame is genuinely knowable, prefer
> the composed server-rendered table from [§8.2](#wholesale) and reserve the heavy client component
> for the parts that truly need its interactivity.

## <a id="triggers"></a>8.4 The trigger ships; the panel waits

Every floating element - a dropdown menu, a popover, a dialog, a drawer - is closed on first render
by definition. The button that opens it is on screen from the first paint. That is the [§8.1](#tax)
question answered twice, in opposite directions, by two things that sit an inch apart in the same
mock. The structural consequence: **the trigger and the panel it opens should be separate
components, side by side,** so the trigger can ship in the first-paint bundle while the panel's
import is deferred until someone actually clicks. [§17.2](17-component-breakdown.md#worked)'s card
menu is exactly this shape: a trigger file that owns the open state, and a panel file behind a
dynamic import.

The shape that quietly fights this is the compound-component API most UI libraries document, because
it nests the trigger _inside_ the floating component. A typical action menu follows it faithfully:

**OrgActionsMenu.tsx - the panel rides in the button's bundle** ✕

```tsx
'use client';
import {
  Button,
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@acme/ui';

export function OrgActionsMenu({ org }: { org: Organization }) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button size='sm'>Organization actions</Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align='end'>
        <DropdownMenuItem onSelect={() => startEdit(org.id)}>Edit</DropdownMenuItem>
        <DropdownMenuItem onSelect={() => deactivate(org.id)}>Deactivate</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
```

> To be fair to the library: it already defers the _render_. `DropdownMenuContent` doesn't enter the
> DOM until the menu opens. What it cannot defer is the _download_. Because the panel lives in the
> same file as the always-visible button, every item, icon, and handler is statically reachable from
> the first paint, and ships with it.

For a two-item text menu the freight is small (though it multiplies by every row of a table that
renders one of these). The real damage is that the welded shape gets reused as the panel grows. Take
an email-change flow: a button that opens a sheet. Because the sheet nests inside the trigger's
file, that one button statically imports the form library, the schema-validation library, its
resolver, and the entire sheet component - none of which can do anything until a click that most
visits never make. The fix is not to abandon the library's API; it is to cut the file at the same
seam the user experiences:

**OrgActionsMenu.tsx - the trigger owns the state; the panel is a deferred sibling** ✓

```tsx
'use client';
import dynamic from 'next/dynamic';
import { Button, DropdownMenu, DropdownMenuTrigger } from '@acme/ui';

const OrgActionsMenuPanel = dynamic(() =>
  import('./OrgActionsMenuPanel').then(m => m.OrgActionsMenuPanel),
);

export function OrgActionsMenu({ org }: { org: Organization }) {
  const [open, setOpen] = useState(false);
  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild>
        <Button size='sm'>Organization actions</Button>
      </DropdownMenuTrigger>
      {open && <OrgActionsMenuPanel org={org} />}
    </DropdownMenu>
  );
}
```

> The root and trigger stay inline: they are cheap and genuinely needed at first paint. The panel
> becomes a controlled, conditionally rendered sibling, so `dynamic` is never even asked for its
> module until the first open.

**OrgActionsMenuPanel.tsx - everything the closed menu doesn't need** ✓

```tsx
'use client';
import { DropdownMenuContent, DropdownMenuItem } from '@acme/ui';

export function OrgActionsMenuPanel({ org }: { org: Organization }) {
  return (
    <DropdownMenuContent align='end'>
      <DropdownMenuItem onSelect={() => startEdit(org.id)}>Edit</DropdownMenuItem>
      <DropdownMenuItem onSelect={() => deactivate(org.id)}>Deactivate</DropdownMenuItem>
    </DropdownMenuContent>
  );
}
```

> The compound API still works: the panel renders inside the same `DropdownMenu` root, so the
> library's context reaches it. Only the import graph changed - and for the sheet version of this
> pattern, this file is where the form library, the schema, and the sheet body live, which is
> precisely the weight the button no longer carries.

Two judgment notes. First, the first open now pays the chunk's download; for panels this is almost
always invisible (they are small relative to what they saved, and the fetch races the user's hand),
but it is the same trade as [§8.3](#heavyweight): don't split a three-line panel out of reflex,
split when the panel has weight. Second, when you design your _own_ trigger-plus-floating
components, bake the seam into the API from the start: a trigger that owns the open state and mounts
a lazy panel, as in [§17.2](17-component-breakdown.md#worked), rather than a component that needs
the panel's module just to render the button. It is [§8.2](#wholesale)'s lesson rotated ninety
degrees: don't weld the always-visible to the almost-never-visible.

## <a id="barrels"></a>8.5 Barrel files quietly defeat code splitting

A barrel file is an `index.ts` that re-exports everything in a folder so callers can write
`import { Button } from "@/ui"` instead of reaching into the specific module. It reads nicely and it
is a reliable way to inflate every bundle that touches it. The problem is that importing one name
from a barrel makes your route depend on the _whole_ barrel: the bundler now has to consider every
module the barrel re-exports, and anything with a side effect, or anything tree-shaking can't prove
is unused, comes along for the ride.

**✕ Barrel: one name pulls the whole package**

**`components/Toolbar.tsx`** ✕

```tsx
'use client';
import { Button } from '@/ui';
```

> Pulling from the @/ui barrel adds the whole library to this route's graph: Button drags in Modal,
> DatePicker, RichTextEditor, and everything else the barrel re-exports.

**✓ Direct: one name pulls one module**

**`components/Toolbar.tsx`** ✓

```tsx
'use client';
import { Button } from '@/ui/button';
```

> Imports only Button's module; nothing else in @/ui joins this route's bundle.

Modern bundlers and Next's
[`optimizePackageImports`](https://nextjs.org/docs/app/guides/package-bundling) can claw some of
this back, and for well-behaved side-effect-free packages the damage is smaller than it used to be.
But the reliable habit is to not create the problem: import from the specific module, and **don't
ship `index.ts` barrels for your own component libraries**. This is also where bundle size meets
component design: barrels tend to grow around files that hold too many components, which is the same
instinct [§17](17-component-breakdown.md) argues against. One component per file, imported directly,
is both cleaner to read and cheaper to ship.

## <a id="cost"></a>8.6 What bloated pages actually cost

It is worth being concrete about who pays, because "big bundle" sounds abstract and the costs are
not. They land on the two groups that matter most: the people using the app and the people building
it.

| Who pays                       | What it costs them                                                                                                                                                                                                         |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Users, on first load**       | A longer wait before the page is interactive, even after the server HTML is on screen. The gap between "looks ready" and "responds to a click" is pure JavaScript download, parse, and execution time.                     |
| **Users, on every navigation** | Heavier route bundles make client transitions feel sluggish, and the pain scales with the worst device and network in your user base, not your laptop on office wifi. Mobile and poor connections feel it first and worst. |
| **Users, on data**             | Megabytes of JavaScript are megabytes of someone's mobile data plan and battery, spent re-shipping code that a server render would have turned into a few kilobytes of HTML.                                               |
| **The team, on build**         | Bigger dependency graphs mean slower builds and slower type-checks, a tax on every commit and every CI run, and a compounding drag on how fast the team can move.                                                          |

## <a id="rules"></a>The rules

| Rule                                                                                                                                                                                                                       | Scope         | Importance           |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| **Keep the knowable frame out of client components.** Render toolbars, headers, and footers as server HTML; wrap only the unknown parts in a boundary. Don't reach for a wholesale grid that fuses them.                   | **`React`**   | **`Critical`**       |
| **Heavy client components load on demand,** out of the first-render bundle, behind a fallback that is lighter than what it replaces.                                                                                       | **`Next.js`** | **`Very important`** |
| **Triggers and their floating panels are separate files.** The button ships at first paint; the menu, dialog, or sheet it opens is a deferred sibling behind a dynamic import, not a nested child of the trigger's module. | **`React`**   | **`Very important`** |
| **Import from the specific module, not a barrel.** Don't ship `index.ts` barrels for your own component libraries; they defeat tree-shaking.                                                                               | **`React`**   | **`Very important`** |
| **Measure first-render JS as a budget,** not an afterthought; a server-rendered page that ships a megabyte of JavaScript is not a fast page.                                                                               | **`React`**   | **`Important`**      |

> **Where to go deeper**
>
> [§7](07-first-render-js.md) for the dynamic-import mechanics ·
> [Next.js: Lazy Loading](https://nextjs.org/docs/app/guides/lazy-loading) ·
> [Next.js: Package Bundling](https://nextjs.org/docs/app/guides/package-bundling) (bundle analyzer,
> `optimizePackageImports`) · [React: lazy](https://react.dev/reference/react/lazy). Full list in
> [§24](24-references.md).

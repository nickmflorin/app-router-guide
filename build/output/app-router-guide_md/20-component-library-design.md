[← Contents](index.md)

_Chapter 20 · Part D: Own the Data_

# Component Library Design

_A shared component library decides more about your app's architecture than any single page does,
because every page inherits its choices. A library designed for client-rendered React quietly forces
its callers to the client. This chapter is about designing one for server components: navigation is
a link with an `href`, components accept data and elements rather than functions, client code sits
at the leaves, and the line between library and business code is drawn by what a component knows,
not by what it imports._

## <a id="api-decides"></a>20.1 A component's API decides where its callers render

The props that cross from a server component into a client component have to be serializable:
strings, numbers, plain objects, dates, promises, React elements, and server actions. An ordinary
function is not on the list. **`Next.js`** **`Critical`** That one rule turns API design into
architecture. If a library component requires an `onChange`, an `onNavigate`, a `getHref` or a
`renderRow`, then whoever renders it must be a client component, because only a client component can
create that function. Every callback prop in a shared component is a `"use client"` directive
waiting to be added to its callers.

It compounds. The caller that became a client component to supply the callback is now where
`router.push`, client fetching and local copies of server data accumulate, because it is already on
the client and those are the tools at hand. Teams then wrap the library in per-app "adapter"
components whose only job is to create closures, and the client boundary climbs another level. The
fix is in the library's API, not in the pages.

## <a id="links"></a>20.2 Navigation is a link, not a callback

The flagship example is tabs. **`Next.js`** **`Critical`** The client-rendered habit is a `Tabs`
component that takes `items`, a `value` and an `onChange`, with the caller wiring `onChange` to
`router.push`. When the tabs represent routes, which they usually do
([§9.3](09-server-resolvable-state.md#tabs)), that API is wrong in every direction.

**✕ Tabs as a callback that navigates**

**`ProgramTabs.tsx`** ✕

```tsx
'use client';
export function ProgramTabs({ programId, active }) {
  const router = useRouter();
  return (
    <Tabs
      items={TABS}
      value={active}
      onChange={tab => router.push(`/programs/${programId}/${tab}`)}
    />
  );
}
```

> Each tab is a `<button>`: no `href`, no prefetch, no open-in-new-tab, nothing works before
> hydration, and the layout that renders it has to be a client component or wrap one.

**✓ Tabs whose children are links**

**`app/programs/[programId]/layout.tsx`** ✓

```tsx
const base = `/programs/${programId}`;

<TabList label='Program sections'>
  <TabLink href={`${base}/reports`} segment='reports'>
    Reports
  </TabLink>
  <TabLink href={`${base}/roster`} segment='roster'>
    Roster
  </TabLink>
</TabList>;
```

> A server layout renders the tabs with strings only. Each tab is a real `<Link>`: prefetched,
> crawlable, cmd-clickable, and working the instant the HTML arrives.

The only client code is the leaf that needs the browser: the piece that knows which tab is active
and whether its navigation is pending. Everything else, including the list, the labels and the
hrefs, stays on the server.

**`ui/tabs/TabLink.tsx`** ✓

```tsx
'use client';
import Link, { useLinkStatus } from 'next/link';
import { useSelectedLayoutSegment } from 'next/navigation';

export function TabLink({ href, segment, children }: TabLinkProps) {
  const active = useSelectedLayoutSegment() === segment;
  return (
    <Link href={href} className={tabClass({ active })} aria-current={active ? 'page' : undefined}>
      {children}
      <PendingIndicator />
    </Link>
  );
}

function PendingIndicator() {
  // Reads the status of the nearest parent Link.
  const { pending } = useLinkStatus();
  return <span className='tab-pending' data-pending={pending || undefined} />;
}
```

> Active state comes from the router (`useSelectedLayoutSegment`) in a tiny leaf, or from `params`
> when a server component renders the tab. Pending state comes from `useLinkStatus`
> ([§23.4](23-new-primitives.md#use-link-status)). No caller re-implements either, and `TabList`
> itself needs no directive at all.

The same reasoning covers every control whose state belongs in the URL: pagination, sort headers,
filter chips, segmented view switchers. A server component that already has `searchParams` can
render each option as a link to the URL it represents, with
`<Link href={{ query: { ...query, page: 3 } }}>`, and there is nothing for the client to do. Keep a
`value`/`onChange` variant of the primitive for the cases where the state genuinely isn't a
location, such as tabs inside a dialog that switch between two halves of a form. One primitive, two
variants, chosen by whether the state is in the URL.

## <a id="dont-rebuild-link"></a>20.3 Don't re-implement the link

A close cousin of callback navigation is the house `Link` that wraps an anchor, calls
`preventDefault()`, and navigates with `router.push` inside a transition so it can show a pending
style. **`Next.js`** **`Very important`** It looks like a thin wrapper, and it quietly drops
everything the real link does.

**✕ A link that hijacks the click**

**`ui/AppLink.tsx`** ✕

```tsx
'use client';
export function AppLink({ href, ...props }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  return (
    <a
      {...props}
      href={href}
      data-pending={pending || undefined}
      onClick={e => {
        e.preventDefault();
        start(() => router.push(href));
      }}
    />
  );
}
```

> Cmd-click and middle-click no longer open a tab, `target` and `scroll` are ignored, object hrefs
> break, and nothing prefetches.

**✓ Let Link navigate; style the status**

**`usage`** ✓

```tsx
<Button asChild>
  <Link href={`/programs/${id}/edit`}>
    Edit program
    <LinkSpinner />
  </Link>
</Button>

// LinkSpinner is a tiny client leaf:
// const { pending } = useLinkStatus();
```

> The button supplies the look, `Link` supplies the behavior, and `useLinkStatus` supplies the
> pending state.

The same goes for buttons and selects that navigate, and for prefetching turned off globally "for
performance". If clicking it changes the URL, render a link. If you need to run something as a
navigation starts (cancel it on unsaved changes, log it), `Link`'s `onNavigate` prop is the hook for
that. Reserve `router.push` for navigation that follows an action, and prefer `redirect()` inside
the action when you can.

## <a id="inject-elements"></a>20.4 Inject data and elements, not closures

Libraries that want to stay framework-free often get there by dependency injection through
callbacks: `onNavigate`, `onTrack`, `getRowHref`, `renderEmpty`, `renderIndicators`,
`action={{ onClick }}`. The intent is right; the mechanism forces every consumer to the client
([§20.1](#api-decides)). **`React`** **`Very important`** Inject the two things that do serialize
instead: **data** (an `href` string, an id, a label) and **elements** (`children` and named
`ReactNode` slots).

**✕ Closures and render props**

**roster/page.tsx (must be client)** ✕

```tsx
<DataTable
  rows={learners}
  getRowHref={l => `/learners/${l.id}`}
  onRowClick={l => track('open', l.id)}
  renderEmpty={() => <NoLearners />}
  renderCell={(l, col) => l[col.key]}
/>
```

> Five functions, so the page is a client component, and the table can't render a single row until
> it has the whole dataset in the browser.

**✓ Data and elements**

**roster/page.tsx (server)** ✓

```tsx
<DataTable empty={<NoLearners />}>
  {learners.map(l => (
    <DataTableRow key={l.id} href={`/learners/${l.id}`}>
      <Cell>{l.name}</Cell>
      <Cell>{l.cohort}</Cell>
    </DataTableRow>
  ))}
</DataTable>
```

> The server maps data to elements. The table's client parts (row hover, keyboard focus) own
> behavior only, and the content inside them stays server-rendered
> ([§5.4](05-client-server-boundaries.md#children-pattern)).

Two details make this work in practice. First, export compound parts as separate named exports
(`DataTableRow`, not `DataTable.Row`): a server component can't dot into a client module's export.
Second, when a client wrapper needs to expose its state to the content inside it (an accordion that
is open, a row that is selected), expose it as a data attribute or CSS state rather than a render
prop. `<div data-state="open">` lets server-rendered children style themselves with plain CSS, and a
small context covers the rare child that really needs the value in JavaScript. For links, the
`asChild` pattern from [§20.3](#dont-rebuild-link) is the element-based answer to "let the caller
choose the link component".

## <a id="layers"></a>20.5 Three layers: primitives, composites, features

"Library versus business code" is usually enforced by imports alone: the shared UI package doesn't
import the router, the store or the app, so it is considered pure. **`React`** **`Very important`**
That rule is easy to satisfy while being wrong. A package can avoid importing the router and still
contain whole feature views, hard-coded route strings, `fetch` calls, storage keys and domain rules,
and alias back into the app through a path mapping. Draw the line by what a component _knows_, in
three layers.

| Layer          | Contains                                                                                                                               | Never contains                                          |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| **Primitives** | Button, Input, Dialog, Tabs, TabLink, Table parts. Server-renderable unless interactive by nature.                                     | Domain nouns, route strings, I/O, storage, analytics.   |
| **Composites** | Domain-free assemblies: a data table, a filter bar shell, a page shell with header and action slots.                                   | Anything a product manager would name.                  |
| **Features**   | The roster table, the enroll dialog, the program header. They know the domain, call the data layer and live with the feature's routes. | Nothing is forbidden; they are just not in the library. |

Three litmus tests for whether something belongs in the shared library:

- **Does it have two unrelated consumers**, or could it? One caller is a feature component living in
  the wrong folder.
- **Does it contain zero route strings and zero endpoints?** Routes and data arrive as props; the
  library never decides where things are.
- **Can you describe it without a product noun?** "A table with sortable headers" belongs; "the
  learners table" doesn't.

Enforce the layers with tooling, not memory: lint rules that ban app imports and path aliases from
the library, ban `fetch` and storage APIs inside it, and flag string literals that look like routes.
The import rule is still worth having; it is just the floor.

## <a id="leaves"></a>20.6 Client boundaries at the leaves of the library

A server-first app is only possible if its library is server-first. **`Next.js`** **`Critical`**
Most of a design system has no business on the client: cards, badges, layout primitives, typography,
table shells and page shells render from props and need no JavaScript. Only the parts that handle
events or read browser state carry `"use client"`, and they should be as small as [§20.2](#links)'s
`PendingIndicator`. The same applies to how the library is used: a page that does nothing but render
`<ProgramPageClient {...everything} />` has moved its boundary to the top
([§5.3](05-client-server-boundaries.md#push-down)), and persistent chrome such as the nav belongs
once, in the highest layout that shares it, not re-mounted inside every page.

Directive hygiene is where libraries most often go wrong:

- **`"use client"` on files with no client features** turns a server component into a client one for
  nothing. The directive belongs exactly where hooks, event handlers or browser APIs are used.
- **Hook-using files without the directive** work only because every current importer happens to be
  a client component. The first server component that imports one breaks the build.
- **Barrels that mix server and client exports** make importing one primitive pull in the other's
  graph, and can drag a `server-only` module toward the client. Give client and server parts
  separate entry points, or import from deep paths ([§8](08-bundle-size-code-splitting.md)).
- **Guard both directions**: `import "server-only"` in modules that must never ship,
  `import "client-only"` in modules that touch `window`, and a lint rule that checks directives
  against hook usage.

## <a id="css-not-js"></a>20.7 CSS, not JavaScript, for responsive layout

`useIsMobile()` is one of the most expensive small hooks in a component library. **`UI/UX`**
**`Very important`** The server can't know the viewport, so it renders one branch, the client
renders the other after hydration, and the layout shifts ([§10](10-containers-content-shifting.md)).
Worse, any layout that calls it must be a client component, and in practice this hook alone can be
the reason a whole family of layouts went client.

**✕ JavaScript picks the markup**

**`ui/PageShell.tsx`** ✕

```tsx
'use client';
export function PageShell({ nav, children }) {
  const isMobile = useIsMobile();
  return isMobile ? (
    <MobileShell nav={nav}>{children}</MobileShell>
  ) : (
    <DesktopShell nav={nav}>{children}</DesktopShell>
  );
}
```

> A guess on the server, a flip on the client, and a client boundary around every page.

**✓ Render both; CSS chooses**

**ui/PageShell.tsx (server)** ✓

```tsx
export function PageShell({ nav, children }) {
  return (
    <div className='shell'>
      <aside className='hidden md:block'>{nav}</aside>
      <MobileNavToggle className='md:hidden'>{nav}</MobileNavToggle>
      <main>{children}</main>
    </div>
  );
}
```

> Breakpoints and container queries decide what shows, correctly in the first paint. Only the toggle
> that opens the mobile drawer is a client leaf.

## <a id="one-primitive"></a>20.8 One primitive per concept, built from small parts

Two smells show up in libraries that grew without these rules. **`React`** **`Important`** The first
is the giant component: a table or editor of a thousand lines or more that fetches, persists its own
preferences, virtualizes, and renders, so it can only ever be used whole and only ever on the
client. Split it the way [§17](17-component-breakdown.md) splits any component: a headless hook for
the behavior, a persistence adapter that lives at the feature layer (where it knows the storage
key), and presentational parts that render from props.

The second is parallel primitives: two or three tab systems, several tables, each added because the
existing one couldn't do a new thing. Every duplicate doubles the surface to keep accessible, themed
and server-friendly. Keep one canonical primitive per concept, with variants for the real
differences (link-driven and state-driven tabs, a static and a virtualized table body), and make
extending it cheaper than forking it.

> **The test for every prop**
>
> For each prop on a shared component, ask whether a server component could pass it. Strings,
> numbers, elements and `href`s: yes. Functions: no, and each one decides that every caller of the
> component will be a client component. Most of the time there is a data-shaped or element-shaped
> version of the same prop, and finding it is the whole job.

## <a id="rules"></a>The rules

| Rule                                                                                                                                        | Scope         | Importance           |
| ------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| **Navigation is a link**: tabs, pagination, sort and filters that change the URL render `<Link href>`, never `onChange` plus `router.push`. | **`Next.js`** | **`Critical`**       |
| Active state comes from the URL (`params`, `useSelectedLayoutSegment`, `usePathname` in a leaf); pending state from `useLinkStatus`.        | **`Next.js`** | **`Very important`** |
| **Never re-implement `Link`**; compose it (`asChild`) and use `onNavigate` for side effects.                                                | **`Next.js`** | **`Very important`** |
| **Shared components take data and elements, not functions**: `href`s, ids, `children` and slots instead of callbacks and render props.      | **`React`**   | **`Critical`**       |
| Three layers (primitives, composites, features), enforced by lint: no domain nouns, routes or I/O in the library.                           | **`React`**   | **`Very important`** |
| Library components are server components unless interactive; directives sit exactly where client features are used; no mixed barrels.       | **`Next.js`** | **`Critical`**       |
| Responsive layout is CSS (breakpoints, container queries), never a viewport hook.                                                           | **`UI/UX`**   | **`Very important`** |
| One canonical primitive per concept, with variants; giant components split into hook, adapter and parts.                                    | **`React`**   | **`Important`**      |

> **Where to go deeper**
>
> Next.js docs: [Link](https://nextjs.org/docs/app/api-reference/components/link) (including
> `onNavigate`) ·
> [useLinkStatus](https://nextjs.org/docs/app/api-reference/functions/use-link-status) ·
> [useSelectedLayoutSegment](https://nextjs.org/docs/app/api-reference/functions/use-selected-layout-segment)
> ·
> [Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components).
> React docs: ["use client"](https://react.dev/reference/rsc/use-client) (serializable props). Full
> list in [§24](24-references.md).

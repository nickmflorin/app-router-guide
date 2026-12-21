[← Contents](index.md)

_Chapter 5 · Part A: Maximize the Known_

# Client/Server Boundaries

_The question is never "does this component need `"use client"`?" It's "how far down can I push the
boundary?" This chapter is about what the directive actually does, what genuinely requires the
client, and the patterns for isolating interactivity into the smallest possible leaves._

## <a id="what-it-means"></a>5.1 What `"use client"` actually means

[`"use client"`](https://react.dev/reference/rsc/use-client) is not a per-component setting, and it
isn't "this component is interactive." It is a **module-graph marker**: it declares the point where
the server hands the tree to the browser. The directive goes at the top of a file, and from that
file onward, _every module it imports, and everything those import_, becomes client code: bundled,
shipped, parsed, and hydrated. **`React`** **`Critical`**

That's why one misplaced directive is never one component's problem. A `"use client"` at the top of
a page doesn't make a page interactive: it drags the page's entire import graph across the boundary.
Components that render pure markup, utilities that format dates, the icon set, the table internals:
all of it ships and hydrates, whether or not it ever does anything a server component couldn't have
done for free.

```mermaid
flowchart LR
  subgraph SM["Server modules: 0 KB shipped"]
    direction TB
    S1("page.tsx"):::blue
    S1 --> S2("ProgramHeader.tsx"):::blue
    S1 --> S3("data/programs.ts"):::blue
    S2 --> S4("format.ts · icons"):::bluesub
  end
  subgraph CM["Client modules: bundled + hydrated"]
    direction TB
    C1("SearchInput.tsx<br/>'use client': entry point"):::cyan
    C1 --> C2("useDebounce.ts<br/>no directive, dragged across anyway"):::amber
    C1 --> C3("Input.tsx · Spinner.tsx<br/>imported by an entry point = client"):::amber
  end
  S1 -->|"the boundary: 'use client'<br/>server renders it, props must serialize"| C1
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SM fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  style CM fill:#ffffff,stroke:#e0e0e0,color:#8a5a00,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef bluesub fill:#d8e8fc,stroke:#d8e8fc,color:#0757ba
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

> "use client" defines where the server hands off, not which component is interactive. The directive
> marks an entry point into the client module graph: everything reachable from it ships to the
> browser, directive or not. That downstream import graph is the cost of a boundary, which is why
> placement is an architectural decision.

Three mechanical facts complete the picture: **`React`** **`Critical`**

- **Client components still render on the server once.** "Client" doesn't mean "skips SSR": their
  initial HTML is server-rendered, then hydrated in the browser. What you lose at the boundary isn't
  the first paint; it's `async`/`await` data access, zero-bundle rendering, and everything else in
  Part A. Two consequences follow. The directive alone never makes a route dynamic: client
  components are prerendered into the static shell like everything else, and only request-time APIs
  (`cookies()`, `headers()`, `searchParams`) and uncached data push work to request time
  ([§4.4](04-ssr.md#page-cache)). And the render work is paid twice: hydration runs every client
  component again in the browser before its handlers attach, while server components are never sent
  to the browser at all, so a tree that is client from the top repeats all of its rendering on the
  main thread before the page can respond to input
  ([§11.2](11-suspense-streaming.md#streaming-vitals)).
- **Props crossing the boundary must be serializable.** The server sends them over the wire: plain
  objects, arrays, strings, numbers: yes; functions, class instances, DB handles: no.
  ([Server Actions](https://react.dev/reference/rsc/use-server) and JSX are the special, allowed
  exceptions.) If you're fighting serialization errors, the boundary is probably in the wrong place.
  They also cross in full: props are serialized into the RSC payload ([§4.5](04-ssr.md#routing)),
  which is inlined in the page's HTML on first load, so a client component handed a whole 50-field
  record ships all 50 fields, rendered or not. That is a security matter as well as a size one,
  because every field is readable in the page source. Pass a client component only the fields it
  renders; a server component sends only its output.
- **The dependency arrow points one way.** A client module can't import a server component;
  importing it would just drag it across and make it client code. Server content gets _into_ client
  subtrees only by being passed through, already rendered ([§5.4](#children-pattern)).

## <a id="what-requires"></a>5.2 What genuinely requires the client, and what doesn't

The honest list of things that _cannot_ run on the server is short:

| Needs the client                                                                                                                                                                                                                               | Does not need the client                                                                                                                                                           |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **State that changes from user input:** `useState`, `useReducer`                                                                                                                                                                               | **Fetching and awaiting data:** that's what server components are _for_                                                                                                            |
| **Event handlers:** `onClick`, `onChange`, `onSubmit`                                                                                                                                                                                          | **Rendering data:** lists, tables, conditionals, formatting, markup of any complexity                                                                                              |
| **Effects and lifecycle:** [`useEffect`](https://react.dev/learn/you-might-not-need-an-effect) (and it had better not be fetching; [§11](11-suspense-streaming.md))                                                                            | **Reading route input:** `params` and [`searchParams`](https://nextjs.org/docs/app/api-reference/file-conventions/page) arrive as page props ([§9](09-server-resolvable-state.md)) |
| **Browser APIs:** `localStorage`, observers, media queries, `window`                                                                                                                                                                           | **Composition:** laying out children, choosing variants, mapping data to components                                                                                                |
| **Interactivity hooks:** [`useRouter`](https://nextjs.org/docs/app/api-reference/functions/use-router), [`useOptimistic`](https://react.dev/reference/react/useOptimistic), [`useTransition`](https://react.dev/reference/react/useTransition) | **Authorization decisions:** cookie/session reads belong on the server, with `redirect()`                                                                                          |
| **Third-party components** built on any of the above                                                                                                                                                                                           | Anything whose **output is the same HTML for the same inputs**                                                                                                                     |

Read the right column again: it's most of every page. That's the empirical reason "use client
everywhere" is backwards: the default assumption should be that a component is server-renderable,
with the burden of proof on the exception. When a component needs _one_ item from the left column,
the answer is not to convert the component; it's to **evict that one item into a leaf** and keep
everything else on the server.

## <a id="push-down"></a>5.3 Pushing the boundary down

**`Next.js`** **`Critical`** The method, applied every time something needs interactivity:

1. **Name the interaction atoms.** What does the user actually _do_ here? Type in a search box.
   Click an export button. Open a row menu. Those atoms, not the sections containing them, are your
   client components.
2. **Extract each atom into its own leaf file.** A `SearchInput`, an `ExportButton`, a
   `RowActionsMenu`: each with `"use client"` at the top, each owning exactly its interaction and
   nothing else.
3. **Keep the structure server-side.** The section, the card, the toolbar row, the table markup: all
   of it stays server; it renders data, it doesn't handle input.
4. **Where interactivity must _wrap_ content, pass the content through.** A collapsible panel, a
   dialog, a hover card: the shell is client, but its children arrive server-rendered
   ([§5.4](#children-pattern)).

```mermaid
flowchart TB
  subgraph TP["Boundary at the top"]
    direction TB
    G1("page.tsx: 'use client'"):::red
    G1 --> G2("ReportSection"):::amber
    G2 --> G3("Toolbar"):::amber
    G3 --> G4("SearchInput"):::amber
    G3 --> G5("ExportButton"):::amber
    G2 --> G6("Table: header, rows, cells,<br/>formatters, icons, badges…"):::amber
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style TP fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

```mermaid
flowchart TB
  subgraph LV["Boundary at the leaves"]
    direction TB
    L1("page.tsx: server"):::blue
    L1 --> L2("ReportSection: async, awaits data"):::blue
    L2 --> L3("Toolbar: server markup"):::blue
    L3 --> L4("SearchInput ✦"):::cyan
    L3 --> L5("ExportButton ✦"):::cyan
    L2 --> L6("Table: server-rendered rows"):::blue
    L6 --> L7("RowActions ✦"):::cyan
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style LV fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> Interactivity isolated into leaves. Same page, same interactions; the boundary's position decides
> how much of the tree pays the client tax: one version ships the whole tree, the other ships three
> buttons' worth of JavaScript.

This is also why **no `"use client"` in the app directory** is the house recommendation.
**`Next.js`** **`Very important`** The app directory is the scaffold: pages, layouts, structure,
core content ([§3](03-mental-model.md)). If a file in `app/` carries the directive, the scaffold
itself has crossed the boundary, and everything slotted into it goes along. Client code lives in
leaf components, imported _into_ the scaffold. Legitimate exceptions exist
([`error.tsx`](https://nextjs.org/docs/app/api-reference/file-conventions/error) is required to be a
client component; a page that is genuinely one interactive surface, like a canvas editor), but each
one should be an explicit decision, not a reflex to make a hook error go away.

## <a id="children-pattern"></a>5.4 Getting server content inside client shells

The pattern that makes leaf boundaries workable: **a client component can't _import_ server
components, but it can _receive_ them.** `children` (and any JSX-valued prop) is rendered on the
server first; the client shell receives the finished output and slots it in. The interactive wrapper
ships to the browser; its contents don't. **`React`** **`Critical`**

**✕ Wrapper converts its contents**

**`CollapsibleSection.tsx`** ✕

```tsx
'use client';
/* Importing it drags it across the boundary:
   ActivityFeed is client code now, fetch and all. */
import { ActivityFeed } from './ActivityFeed';

export function CollapsibleSection() {
  const [open, setOpen] = useState(true);
  return (
    <section>
      <button onClick={() => setOpen(!open)} />
      {open && <ActivityFeed />}
    </section>
  );
}
```

**✓ Wrapper receives server-rendered children**

**CollapsibleSection.tsx: client shell, knows nothing** ✓

```tsx
'use client';
export function CollapsibleSection({ children }) {
  const [open, setOpen] = useState(true);
  return (
    <section>
      <button onClick={() => setOpen(!open)} />
      {open && children}
    </section>
  );
}
```

**page.tsx: server composes through the shell** ✓

```tsx
<CollapsibleSection>
  {/* ActivityFeed stays a server component; it
      fetches, renders, and ships 0 KB of JS; it
      passes through the shell as HTML. */}
  <ActivityFeed programId={id} />
</CollapsibleSection>
```

One behavior of this composition is worth being explicit about: **`ActivityFeed` fetches its data
when the page loads, whether or not the section is open.** The server renders every child passed
through the shell during the page's render; `{open && children}` only controls whether the
already-rendered HTML is _displayed_. Collapsed by default changes nothing: the fetch already
happened on the server. Usually that is exactly what you want (opening the section is instant, no
spinner), and the cost is one possibly-unused query. But if the requirement is that the fetch must
_not run until the user opens the section_, because the query is expensive or rarely wanted, then by
definition the data is being requested in response to an interaction, and interaction-driven
fetching is client-side fetching: a client component that queries on open (SWR,
[§16.6](16-dedupe-caching.md#swr-depth)) behind the same shell. That is a legitimate trade, but make
it deliberately: you are exchanging an instant open for a loading state the container now has to
absorb.

This slot pattern is the workhorse for every interactive shell: dialogs, sheets, tabs, accordions,
tooltips, hover cards. The shell owns open/closed and nothing else; what's _inside_ keeps all its
server privileges. It's also the answer to context providers: a `ThemeProvider` or
`QueryClientProvider` is a client component, but rendered as a thin wrapper around `{children}` near
the root, it converts nothing below it: the children pass through, still server components.

The slot also narrows re-renders. React re-renders a component whenever its parent re-renders, so
state held at the top of a client component that imports its subtree re-renders that whole subtree
on every change. When the wrapper receives its contents as `children` instead, React knows they
don't need to re-render when the wrapper's own state updates: toggling the section above re-renders
the shell and nothing inside it. **`React`** **`Very important`**

## <a id="third-party"></a>5.5 Third-party components and boundary hygiene

The rest of the category, the housekeeping that keeps boundaries where you put them:

- **Wrap third-party interactive components in your own `"use client"` file.** **`Next.js`**
  **`Critical`** External UI libraries use state and events throughout, but many don't declare
  `"use client"` (it's a bundler convention, not a JS standard; older packages predate it).
  Importing them from a server component fails or silently misbehaves. One-line wrapper file:
  `"use client"; export { Carousel } from "acme-carousel";`. Now it has a declared boundary, and
  your import graph documents exactly where the client zone starts. Bonus: the wrapper is your seam
  for swapping the library later ([§17](17-component-breakdown.md)). Worked through with examples in
  [the subsection below](#internalize-third-party).
- **Poison-pill your server-only modules.** **`React`** **`Very important`** `import "server-only"`
  at the top of the data layer ([§16](16-dedupe-caching.md)) turns "someone imported
  `data/programs.ts` from a client component" into a build error instead of a leaked API key.
  `client-only` exists for the reverse.
- **Mind the environment variables.** Only `NEXT_PUBLIC_*` vars exist in client bundles, and all of
  them are shipped to every visitor. If a boundary move suddenly requires making a variable public,
  that's the boundary telling you it's in the wrong place. **`Next.js`** **`Critical`**
- **Don't reach for client hooks to read route input.** `params` and `searchParams` arrive as server
  page props; `useParams`/`useSearchParams` in a client page is usually the _reason_ the page went
  client in the first place ([§9](09-server-resolvable-state.md)). Same for
  [cookies](https://nextjs.org/docs/app/api-reference/functions/cookies) and headers:
  `next/headers`, on the server.
- **Authorization is a server decision.** A guard component that fetches "am I allowed?" after
  hydration paints the page first and asks permission later. The cookie is on the server; check it
  in the layout or page and `redirect()`/`notFound()` before anything renders. **`Next.js`**
  **`Critical`**

### <a id="library-leaves"></a>Design-system components: ship the structure and the leaves separately

Everything this chapter says about applications applies with extra force to the **monorepo UI
library**, because a library component's boundary decision is made once and inherited by every
consumer. The rule: **a library component with interactive parts exposes its non-interactive
structure and its interactive leaves as separate components**, so the consuming application gets to
place the boundary, not the library. **`React`** **`Critical`**

The canonical mistake is the all-or-nothing component configured through data. A sidebar that takes
`items={[{ icon, label, onClick }]}` is one fused component: it must carry `"use client"` (it wires
handlers), and because **functions cannot cross the server-client boundary as props**, the page that
renders it is forced client too, just to be able to define those `onClick`s. One prop signature has
converted two trees.

**✕ Fused: configured with data + functions**

**app layout (forced client)** ✕

```tsx
'use client';
<Sidebar
  items={[
    {
      icon: <HomeIcon />,
      label: 'Home',
      onClick: () => router.push('/home'),
    },
  ]}
/>;
```

> Here `onClick` is a function, and functions cannot cross the server-client boundary, so this
> layout must be a client component just to describe its sidebar. The library made the boundary
> decision for every consumer.

**✓ Composed: structure + leaf items**

**app layout (stays server)** ✓

```tsx
<Sidebar>
  <SidebarLinkItem href='/home' icon={<HomeIcon />}>
    Home
  </SidebarLinkItem>
  <SidebarLinkItem href='/reports' icon={<BarIcon />}>
    Reports
  </SidebarLinkItem>

  {/* The one interactive item is an app-level
      client leaf that owns its handler (§5.7). */}
  <SignOutItem />
</Sidebar>
```

> No directive anywhere in this file: the container and link items are server-safe because
> navigation is an href, not a click handler. Only the sign-out leaf ships JavaScript, and it owns
> its own click.

Inside the library, that means three small files instead of one big one. Note which of them carries
the directive, and which do not need it at all:

**packages/ui/sidebar/Sidebar.tsx: structure, no directive** ✓

```tsx
export function Sidebar({ children }: { children: React.ReactNode }) {
  return <nav className='sidebar'>{children}</nav>;
}
```

> Pure structure: renders anywhere, server included, and ships nothing.

**packages/ui/sidebar/SidebarLinkItem.tsx: navigation, no directive** ✓

```tsx
export function SidebarLinkItem({ href, icon, children }: SidebarLinkItemProps) {
  return (
    <Link href={href} className='sidebar-item'>
      {icon}
      {children}
    </Link>
  );
}
```

> Navigation is a link. An href is serializable, so this needs no directive either, and prefetching
> comes free with the Link ([§4.5](04-ssr.md#prefetching)).

**packages/ui/sidebar/SidebarButtonItem.tsx: the interactive leaf, own file** ✓

```tsx
'use client';
export function SidebarButtonItem({ icon, onClick, children }: SidebarButtonItemProps) {
  return (
    <button className='sidebar-item' onClick={onClick}>
      {icon}
      {children}
    </button>
  );
}
```

> The one part that genuinely needs an event handler, isolated in its own file so that importing the
> container never drags it across the boundary.

One nuance closes the loop: a server layout still cannot pass `onClick` to `SidebarButtonItem`
(functions don't cross the boundary), and that is by design. Button-style items get consumed by
small app-level client leaves, like the `SignOutItem` above, that render `SidebarButtonItem` and own
the handler themselves, exactly the self-contained-leaf pattern of [§5.7](#self-contained). The
library provides the pieces; the application decides where the client zone starts.

### <a id="internalize-third-party"></a>Internalize third-party components: one wrapper file, one leaf

The first bullet above deserves its worked example, because the failure mode is subtle: it is not
just that an undeclared third-party component breaks under a server import. It is that importing it
_directly_ from your own components makes **every composite that touches it** a client component,
layout, labels, help text and all, and every component composing _those_ composites after it.

**✕ Imported directly: the composite goes client**

**`ProgramPicker.tsx`** ✕

```tsx
'use client';
import Select from 'react-select';

export function ProgramPicker({ programs }) {
  return (
    <div>
      <Label>Program</Label>
      <Select options={toOptions(programs)} />
      <HelpText>Pick one to continue.</HelpText>
    </div>
  );
}
```

> Because `react-select` is interactive, this entire composite goes client: the layout, the label,
> the help text. Every component that embeds `ProgramPicker` inherits the same fate.

**✓ Internalized: the third-party part is the leaf**

**ui/Select.tsx, then ProgramPicker.tsx** ✓

```tsx
'use client';
export { default as Select } from 'react-select';
```

> The third-party component is internalized once, behind one internal client file: this wrapper is
> the leaf, and nothing else needs the directive.

**ProgramPicker.tsx: no directive** ✓

```tsx
import { Select } from '@/ui/Select';

export function ProgramPicker({ programs }) {
  return (
    <div>
      <Label>Program</Label>
      <Select options={toOptions(programs)} />
      <HelpText>Pick one to continue.</HelpText>
    </div>
  );
}
```

> The composite stays a server component; only the internalized Select ships JavaScript. The wrapper
> is also the single seam for theming or replacing the library later.

## <a id="searchparams-boundary"></a>5.6 Client components that read the URL get their own Suspense boundary

One boundary case is mechanical enough to deserve its own pattern: it sits exactly at the
intersection of this chapter and [§9](09-server-resolvable-state.md) (the URL as state). A client
component that calls
[`useSearchParams()`](https://nextjs.org/docs/app/api-reference/functions/use-search-params) **must
render inside a `<Suspense>` boundary.** **`Next.js`** **`Critical`**

Why: search params are _per-request data_. While Next.js prerenders the static shell of a page,
there is no request, so the value genuinely does not exist yet, and a client component that insists
on reading it from the browser has to be able to suspend until it does. What the boundary buys,
concretely:

- **The shell stays static.** The rest of the page prerenders and streams normally; only the reader
  of the search params waits for request time.
- **The bailout is scoped.** Without a local boundary, the client-side-rendering bailout climbs to
  the nearest ancestor boundary, often deopting the _entire page_ to client rendering to accommodate
  one filter input. With one, the "dynamic hole" is exactly the size of the leaf.
- **The build passes under PPR.** With
  [`cacheComponents`](https://nextjs.org/docs/app/api-reference/config/next-config-js/cacheComponents),
  a request-time read outside a Suspense boundary isn't a deopt; it's an error. The boundary is how
  you declare "this part is dynamic, on purpose."

Because forgetting the wrapper is easy and the failure is confusing, make the boundary part of the
component itself; consumers should never need to remember it:

**SearchInput.tsx: the boundary is part of the component's public shape** ✓

```tsx
'use client';
export function SearchInput(props: SearchInputProps) {
  return (
    <Suspense fallback={<SearchInputSkeleton />}>
      <SearchInputInner {...props} />
    </Suspense>
  );
}

// Only the inner component reads the URL, so only it ever suspends.
function SearchInputInner(props: SearchInputProps) {
  const params = useSearchParams();
  // …
}
```

> The exported component bakes its own `Suspense` boundary in, so no call site can forget it. The
> fallback mirrors the input's geometry (same reserved space,
> [§10](10-containers-content-shifting.md)), so nothing shifts when it resolves.

Two clarifications to keep the pattern honest. First, this applies to the _client_ read: a server
page reading `searchParams` from its props doesn't need this; the page is simply dynamic at that
point, which is [§9](09-server-resolvable-state.md)'s territory. Reach for the client read only in
leaves that _write_ the URL and need the live value interactively (filter inputs, sort toggles).
Second, `useParams` and `usePathname` don't require this: route params and pathname are knowable
from the route structure; it's specifically the query string that is per-request. See it in action
in [§11.5](11-suspense-streaming.md#refetch)'s worked example, where the boundary also carries an
explanatory comment.

## <a id="self-contained"></a>5.7 Encapsulation in practice: the self-contained button

Everything this chapter has argued comes to a point in one concrete pattern. The purest expression
of "push the boundary down" is an interactive leaf that **owns its entire interaction**: the click,
the pending state, the call to the server, and any UI the interaction spawns. **`React`**
**`Critical`** Nothing above it participates, which is precisely what lets everything above it stay
a server component.

**✕ The page owns the interaction**

**`app/programs/[id]/page.tsx`** ✕

```tsx
'use client';
/* One button's mechanics hoisted the whole
   page into the client. */
export default function ProgramPage() {
  const [isPublishing, setPublishing] = useState(false);

  return (
    <ProgramHeader>
      <Button
        loading={isPublishing}
        onClick={async () => {
          setPublishing(true);
          await api.publish(programId);
          setPublishing(false);
          refetchProgram();
        }}
      >
        Publish
      </Button>
    </ProgramHeader>
  );
}
```

**✓ The leaf owns the interaction**

**`app/programs/[id]/page.tsx`** ✓

```tsx
/* Server component: no "use client",
   no handlers, no loading flags. */
export default async function ProgramPage({ params }) {
  const { id } = await params;
  const program = await getProgram(id);

  return (
    <ProgramHeader program={program}>
      <PublishButton programId={id} />
    </ProgramHeader>
  );
}
```

The button itself is small, boring, and completely portable. It calls a server action, and
`useTransition` gives it a pending flag for the duration: its loading state, owned locally, exactly
as the loading doctrine demands ([§11.3](11-suspense-streaming.md#no-own-loading); a _pending
interaction_ indicator on the control is the legitimate kind of local loading state; it reserves no
content space and replaces nothing):

**`components/program/PublishButton.tsx`** ✓

```tsx
'use client';
import { useTransition } from 'react';

/* Yes, a client component can import a server action. The "use server"
   module doesn't pull server code into the bundle: the client receives a
   typed reference, and calling it becomes a network request the framework
   manages. This is the one import that crosses the boundary by design. */
import { publishProgram } from '@/actions/programs';

/* The entire interaction lives here: the click, the pending state, and the
   call to the server. Nothing above this component knows any of it exists. */
export function PublishButton({ programId }: { programId: string }) {
  const [isPending, startTransition] = useTransition();

  return (
    <Button
      loading={isPending}
      onClick={() =>
        startTransition(async () => {
          /* Actions return results rather than throwing across the network:
             respond to the failure right where the interaction lives. */
          const { error } = await publishProgram(programId);
          if (error) toast.error(error);
        })
      }
    >
      Publish
    </Button>
  );
}
```

Pause on that import, because it's the part people don't believe: a _client_ component imported a
_server_ function and called it in a click handler. That is exactly what server actions are for. The
`"use server"` directive turns the module's exports into references the client can hold; importing
one adds no server code to the bundle, and invoking it makes a typed, framework-managed request to
the server (the imports that are _forbidden_ across the boundary are server components and
`server-only` modules, per [§5.1](#what-it-means)). So the boundary can sit at the button and the
mutation still runs where it belongs: no API route, no fetch wrapper, no client-side secret
handling.

The same rule covers everything an interaction spawns. **A dialog opened by a button lives inside
the button component that opens it**, as do popovers, dropdown menus, drawers, and every other
floating element. **`React`** **`Critical`** The open/closed state is interaction state; it belongs
to the leaf. The moment the dialog's state lives in the page, the page is client, and every sibling
of that dialog pays for one confirmation prompt.

Encapsulating the dialog also hands you a bundle win for free: since the dialog is invisible until
its button is clicked, its JavaScript has no business in the first-render bundle. Load it with
[`next/dynamic`](https://nextjs.org/docs/app/guides/lazy-loading) and render it conditionally: the
chunk downloads on first open, and until then the page carries only the button
([§7](07-first-render-js.md)'s subject, met here in its most common form):

**`components/program/DeleteProgramButton.tsx`** ✓

```tsx
'use client';
import dynamic from 'next/dynamic';

/* The dialog's JavaScript isn't needed until the button is clicked, so it
   doesn't belong in the first-render bundle (§7). next/dynamic splits it
   into its own chunk, fetched on demand. */
const ConfirmDialog = dynamic(() =>
  import('@/components/dialogs/ConfirmDialog').then(m => m.ConfirmDialog),
);

/* The dialog is an implementation detail of the button that opens it. It
   mounts here; the page never knows a dialog exists. */
export function DeleteProgramButton({ programId }: { programId: string }) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <Button variant='danger' onClick={() => setOpen(true)}>
        Delete
      </Button>

      {/* Mounted only once opened, so the chunk loads on first click. */}
      {open && (
        <ConfirmDialog
          open
          onOpenChange={setOpen}
          title='Delete this program?'
          onConfirm={() => deleteProgram(programId)}
        />
      )}
    </>
  );
}
```

Look at the wire count. The parent hands each of these components an `id`: identity, the one prop
that's always legitimate ([§15](15-minimize-the-wires.md)). That is the entire contract. No
`onPublish`, no `isPublishing`, no `dialogOpen`, no refetch callback. Which raises the obvious
question: when the action finishes and the page's data is stale, _who tells the parent?_

## <a id="refresh"></a>5.8 Refreshing the parent without wiring it to the child

Two honest answers exist, and the difference between them is most of this guide's thesis in
miniature.

**Approach 1: a refetch context.** Wrap the region in a provider that owns the query and exposes its
re-execute function; the button calls `useRefetch()` and stays ignorant of who actually refires:

**The context approach: workable, but note what it costs** ⚠︎

```tsx
'use client';
const { refetch } = useRefetch();

return (
  <Button
    loading={isPending}
    onClick={() =>
      startTransition(async () => {
        await publishProgram(programId);
        refetch();
      })
    }
  >
    Publish
  </Button>
);
```

> Inside the button: no prop threading, and no knowledge of who the parent is.

This is genuinely better than drilling an `onSuccess` callback through three layers: the
intermediate components stay clean. But look at what it presumes: _someone above is fetching in
client land_, or there would be no refetch to offer. The provider and the query pull the boundary
back up the tree, client-rendering a region to solve a problem the platform already solves.
Acceptable inside a genuinely client island (see the SWR variant below); the wrong default for a
page.

**Approach 2: the server is the source of truth.** **`Next.js`** **`Critical`** The mutation already
runs on the server; let the server decide what's stale. The action invalidates the data it changed,
Next.js re-renders the server components that read that data, and a fresh RSC payload
([§4.5](04-ssr.md#routing)) streams back and merges in place. Nobody calls anybody:

**`actions/programs.ts`** ✓

```tsx
'use server';
import { updateTag } from 'next/cache';

export async function publishProgram(id: string) {
  try {
    await db.program.update({ where: { id }, data: { status: 'published' } });
  } catch (e) {
    /* Returned, not thrown: the client handler decides how to surface it
       (the toast in §5.7). */
    return { error: 'Could not publish the program. Please try again.' };
  }

  /* The server is the source of truth. Invalidating the tag re-renders every
     server component whose data carried it; the parent page updates without
     ever being told to. revalidatePath() is the coarser equivalent, and
     router.refresh() covers mutations that didn't go through an action. */
  updateTag(`program-${id}`);
  return {};
}
```

```mermaid
flowchart LR
  P("Server component parent<br/>getProgram(id), tagged 'program-42'"):::blue
  B("PublishButton: client leaf<br/>owns the click and its pending state"):::cyan
  A("Server action<br/>mutates, then updateTag('program-42')"):::green
  P -->|"renders the leaf · one serializable prop"| B
  B -->|"onClick: publishProgram(id)"| A
  A -->|"fresh RSC payload, streamed back<br/>every reader of the tag re-renders"| P
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The mutation cycle with zero wires. The parent renders the button with one prop; the button calls
> the action; the action invalidates the tag; every server component that read the tagged data
> re-renders and streams back as a fresh RSC payload. The button never learns what re-rendered, and
> the parent never learns a mutation happened: the data is simply current again.

**Reads follow the exact same principle**: the URL plays the role the cache tag played. A search
input doesn't call an `onSearch` prop; it writes its query param and lets the route re-render:

**components/table/SearchInput.tsx (inner; see §5.6 for the baked-in boundary)** ✓

```tsx
'use client';
function SearchInputInner() {
  const router = useRouter();
  const searchParams = useSearchParams();

  return (
    <SearchField
      onChange={(value: string) => {
        const params = new URLSearchParams(searchParams);
        if (value) params.set('q', value);
        else params.delete('q');

        /* A client-side transition to the same route: the server page
           re-renders with the new searchParams and streams fresh rows into
           the table. The input doesn't know a table exists; the table
           doesn't know the input exists. The URL is the only wire. */
        router.replace(`?${params.toString()}`);
      }}
    />
  );
}
```

This is the pattern [§11.5](11-suspense-streaming.md#refetch)'s worked example builds out in full
(with the transition-based stale indicator), and [§9](09-server-resolvable-state.md) makes the
general case for the URL as state. Notice what the two halves share: **the leaf writes to shared
infrastructure (the cache, the URL) and the parent re-renders because its _inputs_ changed**, never
because a child called it. That is also §15's core rule, seen from the boundary side.

### <a id="swr-refresh"></a>When the parent is legitimately client: the key is the contract

Sometimes the parent has earned its `"use client"`, and the canonical case is UI that **doesn't
exist until the user does something**. A drawer that slides open off a row click, a details popover,
a preview panel: none of these are on the page when the server renders it, so their content can
never ride the first response. When they mount, after the interaction, they fetch client-side, and
`useSWR` is the right tool. The encapsulation pattern survives intact; only the shared
infrastructure changes. SWR's cache is keyed, and **the key replaces the callback**: **`React`**
**`Very important`**

**`components/program/ProgramDrawer.tsx`** ✓

```tsx
'use client';
import useSWR from 'swr';

export function ProgramDrawer({ programId, onClose }: ProgramDrawerProps) {
  const { data: program, isLoading } = useSWR(['program', programId], () =>
    fetchProgram(programId),
  );

  return (
    <Drawer onClose={onClose}>
      {/* Loading ⊥ data ⊥ empty, handled per §11.6; elided here. */}
      <ProgramDetails program={program} isLoading={isLoading} />
      <PublishButton programId={programId} />
    </Drawer>
  );
}
```

> This component is legitimately client: it opens after an interaction, so the server's first render
> never contains it, and its data is necessarily fetched after mount. It fetches by key, and passes
> the button an id (identity, nothing else), exactly as the server version did.

**components/program/PublishButton.tsx (SWR flavor)** ✓

```tsx
'use client';
import { mutate } from 'swr';

export function PublishButton({ programId }: { programId: string }) {
  const [isPending, startTransition] = useTransition();

  return (
    <Button
      loading={isPending}
      onClick={() =>
        startTransition(async () => {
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

> The button revalidates the key when its mutation lands. Every subscriber of that key refires on
> its own; the button holds no reference to the parent, receives no refetch callback, and works
> under any parent that uses the same key.

Server tag, URL param, SWR key: three spellings of one idea. The leaf and the parent agree on a
_name_ for the data, and communicate by invalidating the name. The refetch mechanics live in the
infrastructure ([§16](16-dedupe-caching.md)), not in a callback prop, so the boundary stays at the
leaf no matter which spelling the page uses.

## <a id="god-components"></a>5.9 The God component: one boundary to lose everything

This is the shape client-first codebases fall into, and it inverts several of this chapter's rules
at once. Put a `"use client"` component (or its more respectable-looking cousins, a provider or a
`useXManager()` hook) at the top of a tree, and have it do three jobs: **fetch the data, own the UI
state, and dispense the callbacks**, flowing all of it down through props and context:

**The shape to fear: three jobs in one hook** ✕

```tsx
'use client';
export function useProgramsManager() {
  const [programs, setPrograms] = useState<Program[]>();
  const [isLoading, setIsLoading] = useState(true);
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    /* Fetch #1 of the tree: nothing below renders content until this lands. */
    fetchPrograms(filters).then(data => {
      setPrograms(data);
      setIsLoading(false);
    });
  }, [filters]);

  async function saveProgram(input: ProgramInput) {
    /* … */
  }
  async function deleteProgram(id: string) {
    /* … */
  }

  return {
    programs,
    isLoading,
    filters,
    setFilters,
    selectedId,
    setSelectedId,
    isSaving,
    saveProgram,
    deleteProgram,
  };
}
```

> Three jobs in one hook: it fetches, it owns everyone's UI state, and it defines everyone's
> callbacks. Every consumer below becomes a client component wired to this one object's shape.

That's the hook spelling. The same problem shows up as a component just as often: a page or
container that fetches everything in sight, holds state it never reads, and threads all of it down
through layers that are nothing but couriers:

**app/programs/page.tsx: the component spelling** ✕

```tsx
'use client';
export default function ProgramsPage() {
  /* Fetches #1, #2, and #3, none of which the page itself renders. It is
     collecting cargo on behalf of components two and three levels down. */
  const { data: programs, isLoading } = useSWR('/api/programs', fetcher);
  const { data: me } = useSWR('/api/me', fetcher);
  const { data: orgs } = useSWR('/api/organizations', fetcher);

  /* State the page holds only so it can hand it to descendants. The page
     never filters anything and never selects anything. */
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  /* Every layer below is a courier. SectionLayout doesn't use `user` or
     `orgs`; the toolbar doesn't select; the table hands `selectedId` on
     down to Row, which hands it to Cell. Boxes carrying boxes. */
  return (
    <SectionLayout user={me} orgs={orgs}>
      <ProgramsToolbar user={me} filters={filters} onFiltersChange={setFilters} />
      <ProgramsTable
        rows={programs}
        isLoading={isLoading}
        filters={filters}
        selectedId={selectedId}
        onSelect={setSelectedId}
        onDelete={id => deleteProgram(id)}
      />
    </SectionLayout>
  );
}
```

Read the page's own render: it uses _none_ of what it gathered. Every fetch, every piece of state,
every callback exists on behalf of someone else: the page is a warehouse, and `SectionLayout`,
`ProgramsToolbar`, and `ProgramsTable` are its delivery routes (the same coupling
[§15.1](15-minimize-the-wires.md#cost) takes apart, surfacing here as a boundary problem). And the
threading doesn't stop where the snippet does: `selectedId` rides through `ProgramsTable` into `Row`
into `Cell`, coupling four signatures to one piece of state that exactly one of them reads.

Call this what it is: a **God component**. It is hazardous in a way ordinary bad code isn't, because
the damage isn't local. The `"use client"` sits at the top, so the module graph
([§5.1](#what-it-means)) drags _the entire subtree_ across the boundary: every section, table, row,
and cell below it is client-rendered now, whether it has an event handler or not. And that means the
App Router's server-first machinery isn't just unused down there. It is **literally unavailable**:

- **No server components below it.** An `async` component can't render under a client parent (only
  pass _through_ one, via slots, [§5.4](#children-pattern), which this shape never uses because it
  imports everything it renders). Under partial prerendering that also makes the static shell
  coarse: the subtree can hold no async server component inside a Suspense boundary of its own, so
  server data reaches it only as a promise a server component above it started and passed down, read
  with `use()` ([§11.2](11-suspense-streaming.md#promises-as-props)).
- **No first-paint content, no cached content.** The data loads after hydration, so the first
  response is a shell: nothing to stream ([§11.2](11-suspense-streaming.md#streaming)), nothing but
  that shell for the route cache to keep ([§4.4](04-ssr.md#page-cache)). Every visitor re-pays every
  fetch, forever.
- **The timing problems return.** Content depends on request ordering again: waterfalls
  ([§14.4](14-blocking-requests.md#client)), nested spinners ([§4.2](04-ssr.md#simplicity)), layout
  shift as each answer lands ([§10](10-containers-content-shifting.md)).
- **Maximum wiring.** Every consumer is coupled to the manager's return shape; every new feature
  threads more props and callbacks through components that don't use them. This half of the autopsy,
  the coupling half, is [§15.4](15-minimize-the-wires.md#callbacks)'s subject.
- **Refactor gravity.** Children written against the manager's context can't be lifted out or
  rendered on the server without rewriting them, so the cheapest place to add feature N+1 is inside
  the God component, which is exactly how it grows.

```mermaid
flowchart TB
  subgraph GD["One client boundary at the top"]
    direction TB
    D1("'use client': ProgramsManager<br/>fetches + UI state + callbacks, all in one"):::red
    D1 -->|"props + callbacks"| D2("SectionLayout<br/>client, dragged in by the import graph"):::amber
    D2 -->|"props + callbacks"| D3("ProgramsTable<br/>client, waits for props from the top"):::amber
    D3 -->|"props + callbacks"| D4("PublishButton<br/>client, handed onSave it didn't ask for"):::amber
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style GD fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

```mermaid
flowchart TB
  subgraph LF["Server tree, client leaf"]
    direction TB
    K1("Page: server<br/>async: awaits tagged data, streams HTML"):::blue
    K1 -->|children| K2("SectionLayout: server<br/>zero JavaScript shipped"):::blue
    K2 -->|children| K3("ProgramsTable: server<br/>rows rendered as HTML on the server"):::blue
    K3 -->|children| K4("PublishButton: client leaf ✦<br/>owns its click, pending state, and dialog"):::cyan
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style LF fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> The same four components, two architectures. Left: one `"use client"` at the top converts the
> whole tree; every box below it is client because of where it _sits_, not what it _does_, and
> data/state/callbacks all flow top to bottom. Right: the boundary is at the one component that
> needs it; everything above streams as HTML and communicates with the leaf through the cache and
> the URL ([§5.8](#refresh)).

The fix is _not_ to split the God component into three smaller gods. It's to invert the direction of
everything it does: data flows down as **rendered HTML** instead of props ([§5.3](#push-down)),
interactions live in **self-contained leaves** instead of dispensed callbacks
([§5.7](#self-contained)), and staleness flows through **the cache and the URL** instead of refetch
functions ([§5.8](#refresh)). Each child stops being a puppet of the manager and becomes a component
again.

## <a id="server-actions"></a>5.10 Server actions and the HTTP middleman

[§5.7](#self-contained)'s button called a server action and moved on. It is worth stopping on what
that server action actually is, because it is the single biggest lever for pulling mutations back
across the boundary, and the reason the dozens of pass-through proxy handlers a client-first app
accumulates ([§22](22-anatomy-client-first-app.md#pattern-1)) are unnecessary.

A server action is a **typed remote procedure call**. When you mark an async function
`"use server"`, the bundler splits it out of the client graph, leaves a reference in its place, and
the framework generates an endpoint for it. Calling it from the client serializes the arguments,
sends them to that endpoint, runs the function on the server, and serializes the result back. You
write an ordinary function call; the framework does the transport. Because the function's signature
is the contract, the types flow from the component to the server and back with no schema to
hand-maintain and no client to keep in sync. The API surface (the directive, `useActionState`,
`useFormStatus`, `<Form>`) is catalogued in [§23.2](23-new-primitives.md#actions) and the form-side
flow gets [§5.11](#forms); what matters here is the architecture. **`Next.js`** **`Critical`**

The reason it matters beyond ergonomics is what you **lose** when you put an HTTP layer you own
between the UI and the data.

```mermaid
flowchart LR
  subgraph DI["Server action: direct"]
    direction LR
    X1("Client form<br/>action = archiveProgram"):::blue
    X1 -->|"one typed call"| X2("Server Function<br/>'use server', runs in-process"):::green
    X2 -->|"direct call"| X3("Prisma / your service<br/>not-found, forbidden: distinct + typed"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style DI fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

```mermaid
flowchart LR
  subgraph PX["Proxy route: HTTP middlemen"]
    direction LR
    Y1("Client: fetch('/api/proxy/…')"):::amber
    Y1 -->|"HTTP hop"| Y2("Next.js API route (proxy)"):::amber
    Y2 -->|"HTTP hop"| Y3("Upstream service"):::amber
    Y3 -->|HTTP| Y4("Database"):::amber
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style PX fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

> The same mutation, two architectures. A server action is one typed boundary from the client
> straight to your data, so distinct failures stay distinct and the types hold end to end. Funnel it
> through proxy API routes and each HTTP hop flattens your errors into status codes and adds its own
> failure modes: network, timeout, serialization. Fewer middlemen, fewer things to handle.

When a server action reaches your data directly, through Prisma or a service SDK, a failure is a
typed value you handle precisely: the record does not exist, the user is not allowed, a constraint
failed, each one distinct and catchable at the call site. Route that same mutation through a Next.js
API route that proxies to another HTTP service (the proxy pattern from
[§22](22-anatomy-client-first-app.md#pattern-1)) and every one of those distinct failures is
flattened into a status code on the way out and reconstituted on the way back. You also inherit a
second set of failure modes that have nothing to do with your domain: network errors, timeouts,
retries, serialization mismatches. Each middleman is one more place the types are lost and one more
surface of errors the caller has to account for.

### <a id="actions-orm"></a>The direct version: the ORM inside the action

Server actions are built for this. The ordinary Prisma pattern (and it works the same with any ORM
or query builder) is to use the client _directly inside the action_: no API between the interaction
and the data at all. That buys latency (one process, no serialization hops), flexibility (select
exactly the fields this action needs, nothing more), and above all a **private error surface**: the
failure cases are enumerated and handled here, in context, for this one interaction, instead of
being designed to satisfy a hundred other callers of a shared endpoint.

**app/programs/actions.ts - Prisma, no API in between** ✓

```tsx
'use server';
import { prisma } from '@/lib/db';

export async function archiveProgram(id: number) {
  const program = await prisma.program.findUnique({
    where: { id },
    // Just the fields THIS action needs to decide.
    select: { id: true, status: true },
  });

  /* null is a domain answer, not a status code: the row
     does not exist. Name the failure for this interaction
     and return it in the type. */
  if (!program) return { error: 'This program no longer exists.' };
  if (program.status === 'archived') return {};

  await prisma.program.update({
    where: { id },
    data: { status: 'archived' },
  });
  updateTag(`program-${id}`);
  return {};
}
```

> The return type is inferred, so `{ error }` flows to the button in [§5.7](#self-contained) with no
> schema to maintain. A `null` from `findUnique` can mean exactly one thing, and the action decides
> what this interaction should do about it.

### <a id="actions-central-api"></a>The centralized API, called directly: still fine

None of this outlaws a dedicated backend. If a centralized API layer exists (other consumers,
another team, another runtime), calling it _directly from the action_ is a perfectly good
architecture; the action becomes the adapter that narrows generic HTTP semantics into this
interaction's domain answers. What you give up, and should give up knowingly, is precision. Compare
the error surface:

**app/programs/actions.ts - centralized API, called directly** ✓

```tsx
'use server';
export async function archiveProgram(id: number) {
  const res = await fetch(`${API_URL}/programs/${id}/archive`, {
    method: 'POST',
    headers: authHeaders(),
  });

  /* One status code, several possible truths. 404: the
     program is gone? the route moved in the last deploy?
     the resource was renamed? The action has to guess,
     and the response body's type is whatever we assert. */
  if (res.status === 404) return { error: 'This program no longer exists.' };
  if (!res.ok) return { error: 'Could not archive the program.' };

  updateTag(`program-${id}`);
  return {};
}
```

> Same interaction through a shared endpoint. The endpoint's shape and error conventions serve every
> caller it has, so they can never be tailored to this one; a `404` is ambiguous in ways
> `findUnique` returning `null` never is, and type safety ends at the HTTP boundary.

Be precise about what kind of step down this is: for a single application, the centralized API is
**a step down on the platform side**, not a wrong architecture. The HTTP boundary erases types, so
the contract has to be rebuilt by hand: the platform now needs a **standardized error and response
protocol** that every endpoint follows and every caller parses, purely so the calling logic can
understand _exactly what happened_ (not-found vs forbidden vs conflict vs validation) and respond
appropriately. That protocol is real, ongoing engineering, and it is the thing `findUnique`
returning a typed `null` gives you for free.

And the centralized API has real merit where the organization calls for it: in polyglot repos, or
wherever business logic must be shared across many products and runtimes, one backend serving them
all is often the right call, and the protocol work is simply its price. Worth remembering even then:
**centralizing business logic does not require an HTTP wire.** A shared server-side package imported
by every app that needs it centralizes the code while keeping the types, and it's often the better
first reach when all the consumers are TypeScript. So the gradient reads: the ORM inside the action
is the optimum for an app that owns its data; the centralized API is more platform work, taken on
for organizational reasons that are often good ones. The kicker is the **proxy** (your own API route
forwarding to the real backend): the worst of both worlds. It pays the full protocol-and-types cost
of the HTTP layer _and_ adds a hop of latency and a second error surface, while providing nothing
the direct call doesn't.

```mermaid
flowchart TB
  E1("1 · the data layer, direct<br/>null or the record? allowed, readonly, invalid?<br/>a handful of cases: typed, distinct, exhaustive"):::green
  E1 --> E2("2 · + an HTTP API<br/>everything above + network errors, timeouts, ambiguous 404s,<br/>unparseable JSON, unexpected shapes, statuses with no body"):::amber
  E2 --> E3("3 · + a proxy<br/>everything above doubled + whose failure? whose 500?<br/>translate codes through, or pass them blind?"):::red
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

> The conditional surface a caller must handle, layer by layer. Against the data layer directly, the
> cases are few, typed, and distinct: a `null`, a permission, a validation error, each individually
> addressable. Add one HTTP layer and every one of those cases must be re-encoded into status codes
> and JSON and re-interpreted on the other side, alongside a whole new family of failures the wire
> itself invents. Add a proxy and the surface roughly doubles again while going opaque: the caller
> can no longer even tell _which layer_ failed without forensics. This compounding is precisely the
> thing the App Router, and Next.js generally, set out to eliminate: run the logic next to the data
> ([above](#actions-orm)), and the surface stays at row one.

Step back far enough and a deeper point comes into view. The HTTP API between a UI and its data is
not just a cost to be managed; it is **exactly the thing this architecture was built to eliminate**.
Server components and server actions exist to bring the data layer and the business logic to where
they are used, directly at the UI layer: the component awaits the query, the action runs the
mutation, and the rendered result is the contract ([§4.2](04-ssr.md#api-is-html): the API is your
HTML). **The UI is your API.** That reframes the centralization question too: if business logic must
be shared across products, one way to share it is not a data API at all, but _microfrontends_:
centrally owned, data-connected components that other apps compose in. What crosses that boundary is
finished, typed UI rather than raw JSON, which makes it a dramatically more type-safe API surface
than a data layer. The honest trade is flexibility: the moment a consumer is not React (a mobile
app, a partner integration, another stack), the component stops being consumable and the data API
earns its place back.

> **Fewer middlemen**
>
> The principle is blunt. Use server actions that talk to your real backend services directly,
> rather than proxying mutations through Next.js API routes on the same app. Every HTTP hop you
> remove is type safety you keep, latency you save, and a class of errors you no longer have to
> handle. And once the mutation lands, the parent refreshes through the cache, not a callback
> ([§5.8](#refresh), [§16.2](16-dedupe-caching.md#server)), so the write stays as decoupled as the
> read.

## <a id="forms"></a>5.11 Forms and actions, end to end

If a server action is a typed remote procedure call, the natural way to invoke one is a form, and
React 19 and Next.js have quietly rebuilt the entire form pipeline around that idea. The pieces are
the `action` prop, `useActionState`, `useFormStatus`, and Next's `<Form>` component; each one
deletes a piece of the form code that used to be written by hand.

Start with the `action` prop. **`React`** **`Critical`** In React 19 a form's `action` can be a
_function_, and when the user submits, React calls it with the form's `FormData`. That single change
retires the whole `onSubmit` ritual: no `preventDefault()`, no reading fields into state, no
hand-rolled `fetch`, no `isSubmitting` flag. And when the function is a _server action_, submitting
the form _is_ the RPC of [§5.10](#server-actions): fields go in as arguments, the typed result comes
back. Because the wiring is declarative, it also works before hydration: submit early and the
browser posts natively, and Next replays the submission into the action, so a slow connection
degrades to a normal form instead of a dead button.

Next question: where does the action's _result_ live? That is `useActionState`. **`React`**
**`Very important`** It wraps the action and hands back three things: the last result, a bound
action to give the form, and a pending flag. The action's return value (the `{ error }` result shape
of [§5.7](#self-contained)) simply _becomes state_, which is exactly where a validation message
wants to be:

**`components/programs/CreateProgramForm.tsx`** ✓

```tsx
'use client';
import { useActionState } from 'react';
import { createProgram } from '@/app/programs/actions';

export function CreateProgramForm() {
  const [result, formAction, isPending] = useActionState(createProgram, null);
  return (
    <form action={formAction}>
      <input name='name' required disabled={isPending} />
      {result?.error && <FieldError>{result.error}</FieldError>}
      <SubmitButton>Create program</SubmitButton>
    </form>
  );
}
```

> The whole submit lifecycle in one hook: the action runs on the server, its return value lands in
> `result`, and the error renders inline on the next line. Count what is absent: no `onSubmit`, no
> `fetch`, no submitting flag, no state to reset.

The submit button is deliberately not written inline, because pending state is where forms usually
grow wires. [`useFormStatus`](https://react.dev/reference/react-dom/hooks/useFormStatus) **`React`**
**`Very important`** lets a leaf component read the status of the _form it happens to be inside_,
with no props and no context of ours:

**`ui/SubmitButton.tsx`** ✓

```tsx
'use client';
import { useFormStatus } from 'react-dom';

export function SubmitButton({ children }: { children: ReactNode }) {
  // The status of the nearest enclosing <form>, read like context.
  const { pending } = useFormStatus();
  return (
    <Button type='submit' disabled={pending} loading={pending}>
      {children}
    </Button>
  );
}
```

> Write this once in the ui package and every form in the app gets a correct submit button by
> composition: it disables and spins during any submission, with zero wiring from the form above it.
> This is [§15](15-minimize-the-wires.md)'s argument in form clothing. The one rule: it must render
> _inside_ the form, because the hook reads the nearest enclosing one.

Finally, Next's [`<Form>`](https://nextjs.org/docs/app/api-reference/components/form) component
(`next/form`) extends the native element for the _other_ kind of form: the one whose submit is a
navigation, not a mutation. **`Next.js`** **`Very important`** Give it a **string** `action` and the
fields become query parameters of that path, navigated to client-side, with the target route
prefetched while the user is still typing. Give it a **function** and it behaves like the mutation
form above. The string form is [§9](09-server-resolvable-state.md) arriving by another road: the
form writes the URL, and the URL is the state.

**components/programs/ProgramSearch.tsx - a server component; no directive needed** ✓

```tsx
import Form from 'next/form';

export function ProgramSearch() {
  return (
    <Form action='/programs'>
      {/* Submit navigates to /programs?q=… client-side; the route is prefetched. */}
      <input name='q' placeholder='Search programs' />
      <SubmitButton>Search</SubmitButton>
    </Form>
  );
}
```

> A search form with no client code of its own: the shell is a server component, and the only
> JavaScript on the page is the shared submit button. Before hydration it still works as a plain GET
> form. The page it lands on reads `searchParams` on the server
> ([§9](09-server-resolvable-state.md)), so the result is shareable, back-button-friendly, and
> server-rendered.

The decision rule that falls out: **a submit that changes data is a function action through
`useActionState`; a submit that changes what you're looking at is a string action writing the URL.**
Both get pending state from the same shared button, both work before hydration, and neither needs an
API route, an `onSubmit`, or a byte of hand-rolled fetch code. The per-primitive reference entries
(signatures, options, doc links) stay in [§23](23-new-primitives.md).

## <a id="rules"></a>The rules

| Rule                                                                                                                                                                                     | Scope         | Importance           |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | -------------------- |
| Components are server components **until an interaction atom proves otherwise**: push every boundary to the smallest leaf that contains the interaction.                                 | **`Next.js`** | **`Critical`**       |
| **No `"use client"` in the app directory**: the scaffold stays server; client code is imported into it. Named exceptions: `error.tsx`, genuinely single-surface interactive pages.       | **`Next.js`** | **`Very important`** |
| Interactive shells receive server content via `children`/slots; **never import what they wrap**.                                                                                         | **`React`**   | **`Critical`**       |
| Third-party interactive components get **a dedicated `"use client"` wrapper file**.                                                                                                      | **`Next.js`** | **`Critical`**       |
| Data layer imports `server-only`; **secrets never ride a boundary move** into `NEXT_PUBLIC_*`.                                                                                           | **`Next.js`** | **`Very important`** |
| Providers are **thin client wrappers around `{children}`**, close to the root, converting nothing.                                                                                       | **`React`**   | **`Very important`** |
| Interactive leaves are **self-contained: the button owns its click, pending state, action call, and any dialog or floating element it opens**. The parent passes identity, nothing else. | **`React`**   | **`Critical`**       |
| After a mutation, **the server is the source of truth**: `updateTag`/`revalidatePath` (or a keyed SWR `mutate` in client islands), never refetch callbacks threaded to leaves.           | **`Next.js`** | **`Critical`**       |
| **No God components**: nothing may fetch the data, own the UI state, and dispense the callbacks from the top of a tree.                                                                  | **`React`**   | **`Critical`**       |

> **Where to go deeper**
>
> React 19 docs: ['use client'](https://react.dev/reference/rsc/use-client) ·
> [Server Components](https://react.dev/reference/rsc/server-components) ·
> [hydrateRoot](https://react.dev/reference/react-dom/client/hydrateRoot) ·
> [memo](https://react.dev/reference/react/memo) (JSX as children skips re-renders). Next.js docs:
> [Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)
> (composition patterns, third-party wrappers, context providers, props in the RSC payload) ·
> [Data Security](https://nextjs.org/docs/app/guides/data-security) (what props expose to the
> client). Full list in [§24](24-references.md).

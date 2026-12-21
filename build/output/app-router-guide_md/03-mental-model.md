[← Contents](index.md)

_Chapter 3_

# The Mental Model

_This is the pivot chapter. If you take one thing from this guide, take this: the model you learned
from years of traditional React is not the model this stack is built on, and the ecosystem is moving
away from it, not toward it._

Chapter 1 traced [the direction of travel](01-introduction.md#direction): thirteen years of platform
history converging on server-first. This chapter is the practical consequence: the model itself.
What actually happens when an App Router page renders, and exactly where the old instincts betray
you.

And carry in the warning from [Chapter 1](01-introduction.md#dont-fight): these are deeply
opinionated systems, and **the opinions are the price of the guarantees**. What follows is not a
style this guide happens to prefer. It is the model the platform's machinery assumes, and every
deviation from it costs you some of the machinery.

> **The shift, concretely**
>
> In an SPA, the browser receives a nearly empty shell and a JavaScript bundle; after the bundle
> mounts, each component pulls its own data into place, and the page assembles itself in front of
> the user. The question that model trains you to ask is _"how do I get data into my components?"_
> In the App Router, the page arrives already assembled: the server had the data and rendered with
> it before the browser saw a single byte. The only question left is _"which parts of my UI can't be
> finished on the server, and why?"_, and every such part is a cost to be justified.

## <a id="rendering-model"></a>3.1 What actually happens when a page renders

In the App Router, every component is a
**[server component by default](https://nextjs.org/docs/app/getting-started/server-and-client-components)**.
When a request comes in, the server executes your component tree (running your `async` components,
awaiting your data) and streams the result to the browser as HTML, immediately, including real
content for everything that was knowable and reserved fallbacks for everything that wasn't. Client
components (only the subtrees you explicitly mark with
[`"use client"`](https://react.dev/reference/rsc/use-client)) are the only parts that ship
JavaScript, hydrate, and become interactive.

```mermaid
flowchart LR
  SRV("Server"):::blue
  SRV -->|"first paint HTML"| FP("1 · first paint<br/>known HTML painted; fallbacks hold reserved space;<br/>leaves are pre-rendered markup, not yet live"):::amber
  SRV -->|"streaming HTML"| ST("2a · regions stream in<br/>fallbacks replaced by streamed HTML, in place"):::green
  FP --> ST
  FP --> HY("2b · leaves hydrate<br/>JS attaches handlers to the pre-rendered leaves"):::cyan
  ST --> SET("3 · settled<br/>every region real, every leaf live"):::green
  HY --> SET
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> The first page load, in the same visual language as the anatomy figure: blue is known and painted,
> amber-dashed is a reserved fallback, and the small ring is an interactive leaf. The server
> delivers the entire first frame as HTML (the blue arrow), then keeps streaming: each green arrow
> is one boundary's resolved HTML landing on its region, because every suspended region resolves and
> arrives independently. The two middle frames run at once: regions stream in (2a) while the
> JavaScript hydrates the already-visible leaves (2b), and the branches merge into the settled page.
> Nothing waits for anything it doesn't depend on: content doesn't wait for interactivity, and
> interactivity doesn't wait for the slowest fetch.

Three consequences of this model are worth internalizing, because they invert traditional-React
instincts:

- **Data access is a render-time concern, not a lifecycle concern.** A server component doesn't
  "mount and then fetch"; it simply awaits what it needs while rendering. There is no timing to
  coordinate, no "is the data here yet?" state to manage. An entire category of client-side
  complexity (effects, request state machines, race conditions, stale closures) exists only on the
  other side of the client boundary. This is the deeper reason backend code has always felt simpler
  than frontend code: the server deals in one request → one response, while the client juggles user
  interactions, network variability, browsers, extensions, ad blockers, and time itself. SSR moves
  work from the hard side to the easy side.
- **The bundle is the exception, not the app.** Server components ship zero JavaScript. Your app's
  JS payload is exactly the sum of its `"use client"` subtrees, which is why boundary placement
  ([§5](05-client-server-boundaries.md)) is an architectural decision, not a style preference.
- **Navigation re-renders on the server too.** Client-side navigations fetch the new route's server
  output (the RSC payload), not JSON-for-you-to-assemble. Layouts persist without re-rendering; only
  the changing segments re-render. The router, not your state management, owns the page's identity.

### <a id="app-directory"></a>The app directory is your app, not "routes"

It's tempting to see `app/` as the router's configuration area: thin `page.tsx` files that
immediately hand off to the "real" components living in `components/`. That inversion is exactly
backwards. The app directory _is the application_: its structure, its layouts, its containers, its
core content. Everything related to the core parts of a page belongs there; the pieces that slot
into that scaffold are what live outside it.

This is also the answer to a question worth asking yourself: _why does Next.js use file-based
routing at all?_ Because the filesystem makes the page's composition **statically knowable**.
Layouts nest by directory. Loading and error boundaries are files, so the framework knows where they
are before any code runs. Code splitting falls out per-segment for free. Prefetching a link means
the router already knows exactly what the destination needs. Every one of those capabilities depends
on the tree being declared in the filesystem rather than assembled at runtime in the browser. A
five-line `page.tsx` that delegates everything to a giant client component does more than move code
around: it hides the entire page from the framework.

## <a id="old-vs-new"></a>3.2 Why the old mental model bites you later

The dangerous thing about SPA-style code in the App Router is that **it works at first**. The page
renders. The data arrives. Nothing warns you. The costs arrive later, on real networks, at real
scale, and by then they're structural:

```mermaid
flowchart LR
  subgraph SPA["SPA-style page"]
    direction LR
    A1("HTML shell"):::neutral --> A2("download + parse JS"):::neutral
    A2 --> A3("hydrate"):::neutral
    A3 --> A4("fetch /users/me"):::amber
    A4 --> A5("fetch page data"):::amber
    A5 --> A6("content visible: T₅"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SPA fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

```mermaid
flowchart LR
  subgraph SF["Server-first page"]
    direction LR
    B1("server: fetch in parallel + render"):::blue
    B1 --> B2("content visible: T₁"):::green
    B2 --> B3("slow regions stream in"):::amberdash
    B2 --> B4("leaves hydrate, concurrently"):::cyan
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SF fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> The same page, same data, two architectures. The SPA chain serializes five steps (with a spinner
> at each and a layout shift as each lands) before anything meaningful paints, and pays them again
> on every hard navigation. The server-first version parallelizes on the server and paints real
> content in one round trip.

And the failure modes compound, because each one blocks the escape route from the others:

| Habit you keep                                                               | Tool you lose                                                                                                                                                                                                                                                                            |
| ---------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fetch after hydration (effects, client query hooks)                          | [Streaming](https://nextjs.org/docs/app/guides/streaming) and [`loading.tsx`](https://nextjs.org/docs/app/api-reference/file-conventions/loading): **there's nothing to stream**; the server finishes instantly with an empty shell.                                                     |
| `"use client"` at the page/layout level                                      | Server components below it: **the entire subtree is client forever**; every child you add ships to the bundle.                                                                                                                                                                           |
| Requests the server never sees                                               | The whole caching model: [`"use cache"`](https://nextjs.org/docs/app/getting-started/caching), revalidation, request dedupe. **You rebuild caching by hand**, per hook.                                                                                                                  |
| Mutations via hand-rolled API routes                                         | Actions, [`revalidatePath`](https://nextjs.org/docs/app/api-reference/functions/revalidatePath)/[`revalidateTag`](https://nextjs.org/docs/app/api-reference/functions/revalidateTag): **read-your-writes consistency becomes your problem**, solved with things like consistency tokens. |
| Client state for tabs, filters, visibility                                   | Shareable URLs, server-resolvable first render, and the router's back/forward behavior: **all gone at once**.                                                                                                                                                                            |
| Prop drilling: the page fetches, layers pass it down                         | Independent streaming and dedupe: components that can't ask their own questions **can't suspend, stream, or cache on their own**; every wire couples a layer to its parent's timing.                                                                                                     |
| Dependent components (reads chained through `enabled:` or parent state)      | Parallelism: sibling reads that could have started together **serialize into a waterfall**, and the user waits for the sum.                                                                                                                                                              |
| Content that brings its own container and sizes itself on arrival            | Layout stability: with no space reserved up front, **the page assembles itself in front of the user**, shifting as each response lands.                                                                                                                                                  |
| Auth resolved in the browser (fetch the session, then decide what to render) | The request already carried identity ([cookies](https://nextjs.org/docs/app/api-reference/functions/cookies)): the server could have rendered the right page immediately. Instead **every page boots, asks who you are, and flashes the wrong state** while it waits.                    |

Read the left column against a typical React codebase and the pattern is uncomfortable;
[§22](22-anatomy-client-first-app.md) does exactly that, pattern by pattern. The point of this
chapter isn't blame; every one of those habits was the correct professional instinct in 2019. The
point is that they are _instincts_, and instincts don't update from warnings; they update from
understanding the machine underneath. That's what Parts A through C are for.

> **Where to go deeper**
>
> Primary sources for this chapter: the Next.js docs on
> [Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components),
> the React docs on [Server Components](https://react.dev/reference/rsc/server-components), and the
> [Next.js 16 release notes](https://nextjs.org/blog/next-16) for the caching model. Full list in
> [§24](24-references.md).

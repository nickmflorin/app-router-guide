[← Contents](index.md)

_Chapter 4 · Part A: Maximize the Known_

# Server-Side Rendering

_Part A is about maximizing the known, and server-side rendering is the machine that makes the known
possible at all. This chapter is the why behind every technique that follows: what SSR is, what it
buys, how it changes what "fast" means, and how routing actually moves content around once the
server is doing the rendering._

## <a id="what"></a>4.1 What server-side rendering is

Server-side rendering means exactly what it says: your React components execute **on the server**,
per request, and what travels to the browser is their _output_, real HTML, rather than the
JavaScript machinery needed to produce that output. The browser can paint that HTML immediately,
before any bundle downloads, parses, or runs. Compare the browser-only model, where the server sends
an empty shell and the page earns every pixel through a boot sequence: download JS → execute → mount
→ fetch → render.

In the App Router this is not a feature you enable; it is the default posture of the entire
framework. **`Next.js`** **`Critical`** Every component is a
[server component](https://nextjs.org/docs/app/getting-started/server-and-client-components) unless
you mark it otherwise, so every route starts life fully server-rendered. Even client components
participate: Next.js renders their initial HTML on the server too, then _hydrates_ them (attaches
the event handlers and state) once their JavaScript arrives. The practical consequence, and the
reason this chapter leads Part A: **everything the server can resolve arrives finished**, and only
the parts you explicitly carve out ever depend on the client. The rest of Part A is about keeping
that carved-out surface small
([§5](05-client-server-boundaries.md)–[§9](09-server-resolvable-state.md)); Part B is about handling
what remains ([§10](10-containers-content-shifting.md)–[§14](14-blocking-requests.md)).

## <a id="benefits"></a>4.2 What you get for it

The
[Next.js docs](https://nextjs.org/docs/14/app/building-your-application/rendering/server-components)
enumerate the benefits of server rendering at length; collapsed, they come down to these:

| Benefit                         | Why it matters                                                                                                                                                                                                   |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Data fetching at the source** | Fetches run on the server, close to the database and internal services: fewer, faster round trips, instead of every widget dialing home from the browser across the public internet.                             |
| **Security by locality**        | Tokens, API keys, and privileged queries **never leave the server**. The browser receives rendered results, not the credentials and endpoints that produced them.                                                |
| **Less JavaScript shipped**     | Server components add **zero bytes to the bundle**: their code, their dependencies, their markdown parser, all of it stays behind. The client downloads markup, not the machinery ([§7](07-first-render-js.md)). |
| **Rendered once, served many**  | Rendered output is an artifact the framework can **cache and reuse across users**; see [§4.4](#page-cache) and [§16](16-dedupe-caching.md).                                                                      |
| **First paint and SEO**         | Real HTML on the first response means **content is visible before JavaScript runs**: for users, for crawlers, and for link unfurlers alike.                                                                      |

Those are real, and they're the ones you'll see cited everywhere. But two benefits matter more to
this guide than all of the above, because they are the ones traditional React habits give away
first: **stability** and **simplicity**.

### <a id="stability"></a>Stability: the known arrives first, already placed

Content shifting happens when content arrives _late_ and pushes its neighbors around
([§10](10-containers-content-shifting.md) is devoted to it). SSR attacks the problem at its root:
whatever the server resolves is part of the _first paint_, already in its final position, at its
final size. It cannot shift anything, because it never "arrives"; it was simply there. **`React`**
**`Critical`**

This is the direct, physical link between SSR and maximizing the known: **every piece of content you
move from client fetching to server rendering is a piece of content that can no longer displace the
page**. The layout-shift surface of a page is, almost by definition, its unknown surface. Shrink the
unknown and the shifting shrinks with it; what little remains gets contained inside reserved
containers ([§10.3](10-containers-content-shifting.md#reserving)) instead of being fixed after the
fact.

### <a id="simplicity"></a>Simplicity: content that doesn't depend on timing

Here is the elaboration this deserves, because "SSR is simpler" sounds backwards to anyone who
learned React in the browser, and it is the single biggest quality-of-life difference in practice.

On the server, an `async` component `await`s its data and renders it. That's the whole story.
Between the await and the render there is **no moment where the component exists but its data
doesn't**, so an entire category of questions evaporates: What do I render while it's loading? Where
does the loading flag live? What if the response lands after the user changed filters? What's the
fallback if the data isn't there _yet_, as opposed to not there _at all_? None of these are
answerable "wrong" on the server. They are _unaskable_. Content stops depending on the timing of
requests and responses, so the code stops modeling time.

Client-side, every one of those questions must be answered **at every layer that fetches**, and the
answers stack. A component can't fetch until it mounts, and it can't mount until its parent's fetch
resolves and renders it. So the requests serialize down the tree (render → mount → effect → fetch →
children mount → _their_ fetch…), and each layer of the DOM grows its own loading state while it
waits on the layer above. The visible result is the most recognizable symptom of a client-first
codebase: **spinners rendered inside spinners**, loading UI at three depths of the same page, each
replaced at a different moment as its request lands.

```mermaid
flowchart LR
  subgraph CR["Client-rendered: each layer blocks the next"]
    direction LR
    P1("① page: spinner while fetching /me"):::amber
    P1 --> P2("② section: fetching the list"):::amber
    P2 --> P3("③ widget: fetching stats"):::amber
    P3 --> P4("first content: t₁ + t₂ + t₃, serialized"):::red
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style CR fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart LR
  subgraph SR["Server-rendered: one pass"]
    direction LR
    Q1("one pass: awaits are just values"):::blue
    Q1 --> Q2("HTML arrives complete; no layer waits"):::green
    Q2 --> Q3("first content: t₁, one server pass"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SR fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The spinner tower. Client-side, each DOM layer is blocked by the client-side request above it (the
> page can't fetch until it hydrates, the section can't fetch until the page renders it, the widget
> can't fetch until the section does), so loading states appear at every depth and resolve at
> different moments. Server-side, the same tree renders in one pass: each `await` is just a value,
> and the browser receives the finished result.

Notice what the right side _doesn't have_: loading flags, fallback branches, effect dependencies,
race-condition guards, "is it undefined because it's loading or because it's empty" ambiguity
([§11.6](11-suspense-streaming.md#orthogonal)). That code was never simplified; it was never
written. Multiply that by every data-bearing component on every page, and "simplicity" stops being
an abstract virtue and becomes the difference between a codebase you can reason about and one you
can't. **`React`** **`Very important`**

There is a second, quieter reason the server side is simpler: **the environment itself.** Server
code runs in one place you own and provisioned. It executes serially, you know what has resolved at
every step, and the machine, the runtime, and the network path to the database are the same on every
request. Client code runs on _someone else's computer_, and everything about that computer is an
input to your correctness: their connection speed, their browser and its version, their CPU (which
changes the _timing_ of everything), their corporate firewall, and their ad blocker, which routinely
eats entire requests that your code assumed would resolve. On the server none of those variables
exist. On the client every one of them is a bug report you haven't received yet.

And for every piece of content it owns, client rendering forces a choice that server rendering never
asks: **guess, or hide.** Either you render fallback values while the data loads (skeletons and
placeholder text that have to approximate the real content's size, and be maintained forever as the
real content evolves: how tall is a profile page's bio you haven't loaded yet? guess wrong and the
page jumps when it lands), or you reveal nothing until everything is ready (and the user stares at a
blank region while content that was knowable sits hidden behind it). Both answers are ongoing work;
each component that fetches must pick one and keep it correct. On the server, for everything
resolvable at request time, the question is unaskable: the content arrives already the size it is
([§10](10-containers-content-shifting.md) picks this up for the parts that genuinely must wait).

> **"But client-side rendering is simpler"**
>
> It seems simpler exactly as long as nobody is sweating the details. If janky loading, layout
> shift, skeletons drifting out of sync with the content they stand in for, and regions resolving in
> whatever order the network picked are all acceptable, then yes: fetch in an effect and ship it.
> The moment the bar becomes an application that looks and feels professional (loads in a
> predictable sequence, holds still, handles every error and loading state cleanly), the client-side
> version of that is not simpler. It is dramatically more complex, and past a certain surface area
> it stops being achievable at all. A production app is not a demo with a handful of forgiving
> users; things shouldn't flash and shift around, and loading should be something the user can
> predict and understand. That is the bar, and server-first is the cheaper way to clear it.

### <a id="output-not-machinery"></a>The output crosses the wire, not the machinery

Two rows of the benefits table deserve to be read together, because they are one fact seen from two
sides: **the only thing that ever crosses the network boundary is the rendered output.** Think about
what it takes to produce a reports table: the component code that lays it out, the data-layer
function that queries for rows, the connection string and API tokens that query needs, the
formatting and charting libraries that turn numbers into markup. In a client-rendered architecture,
most of that ships to the browser, because the browser is where the rendering happens. In a
server-rendered one, none of it does. The client receives what those things _produced_: finished
markup.

```mermaid
flowchart LR
  subgraph SRV["Stays on the server"]
    direction TB
    A1("page.tsx, components, layouts"):::blue
    A2("getReports(): the data layer"):::blue
    A3("DATABASE_URL, API tokens, secrets"):::amberdash
    A4("markdown + charting libraries"):::neutral
  end
  subgraph CLI["What the client receives"]
    direction TB
    B1("rendered HTML: finished markup"):::green
    B2("nothing else"):::neutral
  end
  SRV -->|"the network boundary"| CLI
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SRV fill:#eaf3fe,stroke:#0070f3,color:#0757ba,rx:8px,ry:8px
  style CLI fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> Everything needed to produce the page stays behind the boundary; only what it produced crosses.
> Exactly like the diagrams in this guide: the browser receives the SVG, not the code that generated
> it.

This is why "security by locality" and "less JavaScript shipped" are the same row twice. Security:
the credentials, the privileged queries, and the internal API shapes cannot leak to the browser
because they were never sent, and `server-only` ([§5.5](05-client-server-boundaries.md#third-party))
turns any accidental attempt into a build error. Performance: those rendering libraries are
precisely the heavyweight imports of [§8](08-bundle-size-code-splitting.md), and keeping them on the
server is the single cheapest bundle-size win available, because the client downloads a few
kilobytes of markup instead of megabytes of machinery ([§7](07-first-render-js.md)). One
architectural fact, two benefits: expose the output, never the means of producing it.

### <a id="api-is-html"></a>The API is your HTML

Push that one step further and it changes what "API" means for a page. **With Next.js, the API is
your HTML.** **`Next.js`** **`Very important`** The contract between the server and the browser is
not "here are the rows, render them yourself"; it is the rendered page. On first load that is
literal HTML; on navigation it is the RSC payload ([§4.5](#routing)), which is still _rendered
output_, a description of finished UI, never the raw data that produced it. The server returns what
the data _became_.

Sit with what that deletes. In the fetch-and-render world, every page needs a second, parallel
product: a JSON endpoint shaped for it, versioned with it, kept in sync with it, plus the
client-side code that fetches, validates, and maps that JSON back into markup. That is an API you
have to design, document, and maintain, and its only consumer is your own page. Server-first
collapses the two products into one: the unit the server exposes is not `/api/reports` returning
rows, it is the reports page returning the table. The data's shape can change freely because nothing
in the browser ever depended on it. (Mutations get the same collapse from
[server actions](https://nextjs.org/docs/app/getting-started/mutating-data),
[§5.8](05-client-server-boundaries.md#server-actions): a typed call instead of a hand-built
endpoint. Building JSON routes for your own pages' first-render data is the first pattern in the
client-first anatomy, [§22](22-anatomy-client-first-app.md).)

And there is a name for where this is heading. The pattern emerging across the ecosystem is that
**the data layer is your server components**: rather than a data API that returns raw JSON for
callers to render (client-side, or even server-side in a second pass), teams increasingly
encapsulate direct server data access _together with_ the UI that presents it, and expose those
pieces as server-rendered components: microfrontends whose contract is finished, typed UI. The HTTP
data layer stops being the default integration point between products; the component is, and the
middleman surface it used to drag in ([§5.10](05-client-server-boundaries.md#server-actions)) never
comes into existence. §5.10 also carries the honest caveat: the moment a consumer isn't React, the
raw-data API earns its place back.

## <a id="perceived"></a>4.3 Perceived performance, and where streaming fits

**Perceived performance** is how fast a page _feels_, which is not the same thing as how long it
takes to finish. Users don't experience totals; they experience milestones: when something first
appears, when the content they came for is readable, whether things move around while they wait, and
when the page responds to input. A page that paints meaningful content in 300ms and quietly finishes
a slow widget at 3s _feels fast_. A page that shows a spinner until everything is ready at 1.5s
feels slower, despite technically "finishing" sooner.

> **The Next.js docs, on why this matters**
>
> "SSR with React and Next.js helps improve the perceived loading performance by showing a
> non-interactive page to the user as soon as possible."
> ([Server Components, Next.js docs](https://nextjs.org/docs/14/app/building-your-application/rendering/server-components))

Read that carefully: _non-interactive_, _as soon as possible_. The docs are conceding something and
claiming something. The concession: the first paint isn't interactive yet: hydration hasn't
happened. The claim: that trade is worth it, because seeing real content immediately dominates the
user's perception of speed. People spend the first moments on a page _reading_, not clicking; SSR
uses that window to be useful while the JavaScript catches up.

### <a id="streaming-principle"></a>Streaming: the same principle, inside one response

**[Streaming](https://nextjs.org/docs/app/guides/streaming) is the same principle applied within a
single response.** Plain SSR has a weakness: if the server waits for _all_ data before sending
anything, the slowest query gates the entire page. Streaming removes that gate: the server sends the
known immediately (structure, containers, everything already resolved) and flushes the slow parts
into their reserved slots as they finish, over the same response
([§11.2](11-suspense-streaming.md#streaming)). Perceived performance is governed by when the first
meaningful content lands and whether the page holds still afterward; streaming makes the first
independent of your slowest query, and containers ([§10](10-containers-content-shifting.md))
guarantee the second. That is the whole Part B playbook in one sentence, powered by the fact that
rendering happens on a server that can flush incrementally.

### <a id="tti"></a>Time-to-interactive is a dead metric

A question worth asking: how many users actually interact with a page within 500ms of it loading? In
practice, almost nobody. You land, you orient, you read; the first click comes seconds later, after
the content has told you what is worth clicking on. Optimizing for the earliest possible moment of
interactivity is optimizing a moment that nobody uses.

That is why TTI is, for practical purposes, a dead metric. Everything in this architecture is about
optimizing what the user can _see_ and _read_: getting real content onto the page as fast as humanly
possible. The interactive leaves hydrate some time later, and that is fine, because interactivity is
not needed immediately and hydration is invisible. A button whose click handler attaches 800ms after
first paint looks identical to one that was interactive from the first frame; the user cannot tell
the difference, because they were reading. What they absolutely can tell is whether the content was
there. Pages built this way _feel_ faster for a simple reason: the part the user knows about (the
content) arrives first, and the parts they never needed to know about (handlers attaching, client
state hydrating) become hidden work that finishes quietly in the background.

### <a id="cls-feel"></a>Layout shift is perceived slowness

The third leg of perceived performance is stillness. A page where loading indicators flash in and
out while regions shift around as each response lands just looks terrible: busy, unprofessional,
and, crucially, _slower_, even when the wall-clock time is identical. Every spinner and every reflow
gives the user a blatant look into the intermediate machinery: here is what has not been fetched
yet, here is the empty space being held with fallback content, here is everything arriving one
request at a time, in whatever order the network chose.

All of that can simply be swooped up onto the server. Resolve the data there and the intermediate
steps stop existing on the client: the user sees the full page, ready to go, just not yet hydrated,
and none of the scaffolding that produced it. Fewer visible steps always reads as faster. The
mechanics of holding still (containers, honest space reservation, CLS as a field metric) get a full
chapter in [§10](10-containers-content-shifting.md); what belongs here is the perceptual claim: a
page that appears at once and never moves feels faster than one that assembles itself in front of
the user, regardless of what the network tab says.

## <a id="page-cache"></a>4.4 The cached page: maximized server content becomes a cacheable artifact

There's a compounding payoff hiding in all of this. Once a page is rendered on the server, its
rendered output, the HTML plus the RSC payload that describes it ([§4.5](#routing)), is a concrete
_artifact_. And artifacts can be cached.

Next.js does exactly that. Routes that don't depend on request-time information are rendered
**once** (at build time, or on first request, or on a revalidation schedule), and the cached output
is served to every subsequent visitor without re-rendering: effectively a static site, per route.
When part of a page _does_ need request-time data, the modern model
([Partial Prerendering](https://nextjs.org/docs/app/api-reference/config/next-config-js/cacheComponents)
/ `cacheComponents`) caches the static shell and streams only the dynamic holes into it. The
mechanics ([`"use cache"`](https://nextjs.org/docs/app/getting-started/caching), revalidation, cache
tags) live in [§16](16-dedupe-caching.md); what belongs here is the architectural point:

**Only server-rendered content can participate in this cache.** **`Next.js`** **`Critical`** The
framework can only cache output it produces; content fetched from the browser after hydration is
invisible to it: every user re-pays the full cost of every client-side request, forever. So each
piece of content you move to the server is upgraded twice: it arrives in the first paint _and_ it
becomes eligible to be rendered once and served to everyone. Maximizing the known isn't just making
one request faster; it's making the page progressively cheaper to serve at all. This is also the
trap client-first apps fall into: a client-rendered tree opts out of the entire caching layer
silently, page by page, with no error to tell you what you gave up.

## <a id="routing"></a>4.5 Routing: server routing, client routing, and the RSC payload

One reasonable worry remains: if the server renders everything, doesn't every click become a full
page reload: white flash, re-downloaded assets, lost state? This is where the App Router is cleverer
than classic server rendering, and understanding it requires one piece of vocabulary: the **RSC
payload**.

The RSC payload is a compact, streamable serialization of a rendered server component tree. It
contains the rendered output of your server components, placeholders marking where client components
go (plus references to their JS chunks), and any props passed from server to client. It is what the
server _actually produces_ when it renders; HTML is generated from it for first visits. Think of it
as "the rendered page, described as data", which is precisely what makes client-side merging
possible.

Routing then works in two modes:

- **First visit: server routing.** The browser requests a URL; the server renders the full tree and
  responds with a complete HTML document (with the RSC payload embedded for hydration). Real content
  paints before JavaScript loads: everything §4.1–§4.3 promised.
- **Every navigation after: client routing.** Clicking a `<Link>` does _not_ reload the document.
  The router requests the RSC payload for just the route segments that change, and React merges it
  into the page in place. Shared layouts don't re-render and their state survives
  ([§3.1](03-mental-model.md#rendering-model)); only the content that differs is replaced. And
  because `<Link>` prefetches payloads for links in the viewport, the merge often happens from
  cache - navigation lands near-instantly.

```mermaid
flowchart LR
  subgraph FV["First visit: server routing"]
    direction LR
    V1("GET /programs/42"):::neutral
    V1 --> V2("server renders the route<br/>layouts, page, data"):::blue
    V2 --> V3("a full HTML document"):::green
    V3 --> V4("content paints before JS loads"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style FV fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

```mermaid
flowchart LR
  subgraph NV["Every navigation after: client routing"]
    direction LR
    W1("Link click · no document reload"):::cyan
    W1 --> W2("server renders only the changing segments"):::blue
    W2 --> W3("RSC payload"):::blue
    W3 --> W4("segments swap; layouts persist"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style NV fill:#ffffff,stroke:#e0e0e0,color:#0e7490,rx:8px,ry:8px
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> Two routing modes, one rendering model. The first visit is server routing: a complete HTML
> document, content visible before JavaScript. Every navigation after is client routing: the router
> fetches the RSC payload for the changing segments (often already prefetched) and merges it in
> place; layouts, their state, and their containers persist.

This is the answer to the worry, and the reason SSR here doesn't mean "a website from 2005." You get
server rendering's first paint _and_ an SPA's navigation feel, from the same architecture, without
building either by hand. But notice it's conditional: the seamless merge works because the server
renders segments the router can splice. A page that client-fetches everything after mount gets
neither benefit: its first visit is a shell, and its navigations re-run the whole fetch choreography
([§14.4](14-blocking-requests.md#client)).

### <a id="prefetching"></a>Links and prefetching

The instant-navigation story above hangs on one component:
[`<Link>`](https://nextjs.org/docs/app/getting-started/linking-and-navigating). Internal navigation
always goes through `<Link>`, never a plain `<a>`: an anchor tag opts out of the entire model with a
full document load: layouts torn down, state cleared, scroll reset. **`Next.js`** **`Critical`** But
`<Link>` does more than route on the client: it **prefetches**. When a link enters the viewport (or
is hovered), Next.js quietly loads the target route in the background, so by the time the user
actually clicks, the payload the router needs is usually already sitting on the client, and the
navigation resolves without waiting on the network at all.

**`app/layout.tsx`** ✓

```tsx
{
  /* Prefetched automatically when the link enters the viewport or is hovered. */
}
<Link href='/programs'>Programs</Link>;

{
  /* A plain anchor opts out of everything: full document load, no prefetch. */
}
<a href='/contact'>Contact</a>;

{
  /* Prefetching can be disabled per link: the right call for large lists of
   links (an infinite-scroll table of rows), where eagerly prefetching every
   visible row is wasted work. Prefetch-on-hover is the middle ground. */
}
<Link prefetch={false} href='/programs/42'>
  Program 42
</Link>;
```

How much can be prefetched is, once again, a known/unknown question, this time asked about a route
the user hasn't visited yet:

- **Static routes are prefetched in full.** The route was prerendered ([§4.4](#page-cache)), so its
  complete payload already exists as a cached artifact; the client can fetch all of it ahead of the
  click and navigate entirely from cache.
- **Dynamic routes are prefetched partially, or not at all.** The server can't render request-time
  content before the request exists. But if the route has a `loading.tsx`, Next.js prefetches
  everything that _is_ knowable ahead of time: the shared layouts and the loading skeleton. The
  known travels early; only the unknown waits for the click.

### <a id="dynamic-loading"></a>The slow-transition trap: dynamic routes without `loading.tsx`

Follow that second bullet to its failure mode, because the
[docs call it out](https://nextjs.org/docs/app/getting-started/linking-and-navigating#dynamic-routes-without-loadingtsx)
as the number-one thing that makes transitions feel slow. A dynamic route with no `loading.tsx` has
nothing prefetchable and nothing to show on click, so when the user navigates, _nothing happens_
until the server finishes rendering. Click… wait… still the old page. In the docs' words, it "can
give the users the impression that the app is not responding." Every dynamic route should have a
`loading.tsx` (or an equivalent [Suspense boundary](https://react.dev/reference/react/Suspense)).
**`Next.js`** **`Very important`**

With the file present, the whole sequence inverts. The layouts and skeleton were partially
prefetched, so the navigation **commits immediately**: the URL changes, the known structure paints
on click, and the server's content streams into the reserved fallback when it arrives
([§11.2](11-suspense-streaming.md#streaming)). The docs enumerate the benefits: immediate visual
feedback, shared layouts that stay interactive while the route loads (the user can even interrupt
the navigation and click elsewhere), better TTFB/FCP/TTI. But notice what the pattern _is_:
contain-the-unknown, applied to navigation. The known part of the next page travels ahead of the
click; the unknown part streams in behind it, into space that was reserved for it.

Three edge notes close the loop. If a dynamic segment's pages are enumerable ahead of time,
`generateStaticParams` promotes them to prerendered static routes: full prefetch, no fallback needed
at all. On slow networks the prefetch may not finish before the click;
[`useLinkStatus`](https://nextjs.org/docs/app/api-reference/functions/use-link-status) exposes a
`pending` flag for an immediate, debounced hint on the link itself. And prefetching can't start
until `<Link>` hydrates (it is a client component), which is one more reason to keep first-render
JavaScript small ([§7](07-first-render-js.md)).

> **Where to go deeper**
>
> React 19 docs: [Server Components](https://react.dev/reference/rsc/server-components) ·
> [Suspense](https://react.dev/reference/react/Suspense) (streaming SSR semantics). Next.js docs:
> [Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)
> ·
> [Server Components rendering (v14 guide)](https://nextjs.org/docs/14/app/building-your-application/rendering/server-components)
> (the strategies section covers static/dynamic/streaming) ·
> [Linking and Navigating](https://nextjs.org/docs/app/getting-started/linking-and-navigating) (RSC
> payload, prefetching, client transitions, the dynamic-routes-without-`loading.tsx` trap) ·
> [Prefetching guide](https://nextjs.org/docs/app/guides/prefetching). Full list in
> [§24](24-references.md).

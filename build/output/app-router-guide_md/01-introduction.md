[← Contents](index.md)

_Chapter 1_

# Introduction

_Don't fight the framework. This chapter is why that sentence is the whole guide in miniature:
what's at stake when we do fight it, why server-first is the operating assumption rather than a
preference, and where this document came from._

## <a id="stakes"></a>The stakes

The architecture and approach you use _now_ sets the stage for the rest of the product's life.
That's not a platitude; it's the compounding math of a codebase. Every new page copies the patterns
of the page before it. Every hook written around a client-side fetch becomes a dependency of the
next feature. Conventions harden in months; unwinding them takes years.

I say this as someone who has tried to refactor production apps out of exactly these problems,
repeatedly. It is a never-ending battle, and the debt was cheapest on the day it was created. The
alternative people reach for, a ground-up rewrite, rarely ends better: it ships the same habits into
a new repo, and now there are two apps to maintain.

> **Server-first is not optional**
>
> Let's be unambiguous about this, because everything else in the guide depends on it. A
> server-first mentality is **not a preference, not a style, and not one architecture among several
> we could reasonably choose**. It is the operating assumption of
> [React 19](https://react.dev/blog/2024/12/05/react-19) and the App Router: the contract every
> primitive in this stack is built against. Every one of them assumes you are already thinking this
> way, so when you aren't, nothing throws an error; it just quietly works worse. There is no
> supported "SPA mode", and nothing stops you from building one anyway: the page renders, the demo
> works, the sprint closes.
>
> So the question is **never whether building the old way will cause problems, only when they
> surface, and how much product is sitting on top of them by then**. And when they surface, the menu
> is short and every item on it is expensive: hand-roll custom machinery that dampens the symptoms
> without ever eliminating them; accept the degradation as a permanent casualty and ship around it;
> retroactively refactor large portions of the UI, which is an order of magnitude harder than
> building it correctly was; or rewrite. There is no fifth option where it quietly works out. The
> mental-model shift this guide describes is the requirement; the only choice we get is whether we
> make it now, deliberately and cheaply, or later, under duress, at whatever the price has grown to.

> **The good news**
>
> You're smart, and you'll figure this out. None of this is beyond anyone on this team: it's a
> mental-model swap, not a skill gap. But it has to be deliberate: if we keep building into this
> thing without understanding how the technology wants to be used, we will end up in a world of pain
> that gets harder to escape every sprint. The whole point of this document is to make the
> deliberate path the easy one.

## <a id="dont-fight"></a>Don't fight the framework

Next.js is not a rendering engine you bolt a React app onto. It is an opinionated architecture with
a specific model of how pages should be composed, where data should be fetched, and where
interactivity should live. When you work _with_ that model, an enormous amount of complexity simply
disappears: loading states, request timing, cache invalidation, bundle management, and layout
stability are all problems the framework has first-class answers for. When you work _against_ it,
you don't just lose those answers; you actively re-create the problems they were designed to solve,
and then you hand-roll worse solutions to them.

The reason to work with the model is not deference; it is mechanics. **React 19 and the App Router
are deeply opinionated, and the App Router more so.** Not opinionated for their own sake;
opinionated because these are complex systems, and **complex systems only deliver their guarantees
when they can make assumptions about how you use them**. The compiler can only optimize components
that follow the rules of React. The router can only cache and stream what the server rendered. The
boundary between server and client only pays off if it sits where the platform expects it. Every
deviation from how the platform wants something done makes the machinery less effective, and past a
point, **actively destructive**: the framework starts working against you, re-fetching what it would
have cached, blocking what it would have streamed, shipping what it would have kept on the server.
**The opinions are the price of the guarantees.**

That is the trap this guide exists to keep us out of. The patterns we've all internalized from years
of traditional React (fetch in an effect, hold it in state, show a spinner, lift state up, pass
callbacks down) are not neutral habits that happen to be suboptimal here. In the App Router they are
**load-bearing mistakes**: each one forecloses a framework capability, and the foreclosures
compound.

> **What it looks like when it compounds**
>
> Pages that take visibly long to navigate to, in production, on real networks. Spinners nested
> inside spinners. Content that jumps as each request lands. And the costlier part: you
> progressively _lose the ability to adopt the tools designed to fix these problems_. Streaming
> can't help a page whose data loads after hydration. Caching can't help a request the server never
> sees.
> [Partial prerendering](https://nextjs.org/docs/app/api-reference/config/next-config-js/cacheComponents)
> can't help a tree that's client-rendered from the root. The further you build into the wrong
> model, the more expensive the road back.

## <a id="what-this-is"></a>What this is, and why I wrote it

This document was created largely from stitched together sources from the official
[Next.js](https://nextjs.org/docs) and [React 19 documentation](https://react.dev), reorganized and
then elaborated: taking what the docs say and explaining what those things actually mean, in more
detail, with concrete code and diagrams. The docs mention genuinely important design patterns
briefly, sometimes in a single sentence near the end of a paragraph, without the why, the how, or an
example. This guide slows down on exactly those and expands them into patterns you can actually
build from.

The rest of it is a second kind of pattern: the ones the docs never quite name. Brute-force your way
through the App Router for long enough (enough wrong turns, enough head-against-the-wall refactors,
until the thing finally starts behaving) and a set of design patterns starts surfacing on its own,
through nothing but repetition and correction: server as the default, the client only where it's
earned. Then comes the strange part: once they've surfaced, you start recognizing them everywhere:
half-described in the docs, embedded in other codebases, implied by API shapes that suddenly make
sense. Those patterns are written down here up front, because the surfacing takes months and the
reading takes an evening.

That second kind is the part I care about most. I started wrestling with the App Router back in
2021, and it was a long, unglamorous slog of trial and error before I understood how it actually
wants to be used. Most of the patterns in this guide are the residue of that process: the things I
wish someone had handed me up front, instead of making me find them one painful refactor at a time.
I can't give you the intuition (that part you still have to earn), but I can shorten the road, and
that is the whole ambition here.

> **A useful way to hold it**
>
> Here is the mindset that makes all of this click, and it comes in two steps. The model is
> TypeScript: if you treat every type coercion as the worst thing in the world, an error to be
> hunted down and never tolerated, you will become very good at TypeScript.
>
> Apply that first to `useEffect`. Treat every effect as something that should make you wince, a
> cost to be justified rather than a tool to reach for, and you are forced to stretch the muscles
> that find another way: derive it during render, move it into the event handler, ask the server.
> That stretching is what makes you better at _React itself_; the library's own design patterns
> start surfacing on their own, and the docs'
> "[you might not need an effect](https://react.dev/learn/you-might-not-need-an-effect)" guidance
> stops reading like advice and starts reading like the obvious move.
>
> Then apply the same treatment to [`"use client"`](https://react.dev/reference/rsc/use-client).
> Treat every directive as a small defeat, reach for it as rarely as you can, and the brain starts
> down the server-first paths instead: pushing the boundary lower, splitting along capability seams,
> asking why the server can't finish this. Stretch those muscles long enough and the design patterns
> of React 19 and the App Router emerge on their own.

One honest caveat before we go further. No single document, and no one-hour tech collab, can cover
everything about server-first React, the App Router, and React 19; the surface is too large and it
moves too fast. This guide is a map and a set of patterns, not a replacement for the docs or for
your own experimentation. You will still have to put in the reps. The goal is only to make those
reps land faster and sting less.

## <a id="read-the-docs"></a>Read the docs

Seriously: [read them](https://nextjs.org/docs). Not as API reference when something breaks, but as
a description of a model. The App Router docs are unusually good at explaining _why_ each convention
exists: why layouts don't re-render, why `loading.tsx` is a file and not a prop, why caching is
opt-in, why the client boundary is a directive. Most of the patterns in this guide are not clever
inventions; they are the documented, intended usage. The single biggest upgrade available to us as a
team is to stop treating this stack like the React we already know and to step outside the
traditional model we've all become accustomed to.

Every chapter links to the primary sources, official Next.js and React documentation, collected in
[§24 References](24-references.md).

And read both of them, not just Next.js. The React documentation (react.dev) is actually quite
thorough, and a surprising amount of what feels like Next.js magic is really just React 19 doing its
job; you will understand the framework far better once you understand the library underneath it. The
division of labor between the two is worth internalizing: React explains the primitives in depth,
and Next.js explains how they compose into an application, often tersely. When the two seem to
disagree, they usually don't; you are just missing the React-level reason the Next.js-level rule
exists.

There is a specific reward for pushing through the terse parts. Once you have spent real time
building server-first, those single-sentence pronouncements start to land, because you have already
felt the problem each one was quietly solving. Much of this guide is an attempt to front-load that
click.

## <a id="direction"></a>The direction of travel

"Don't fight the framework" carries more weight once you see that the framework is a moving object,
and that it has been moving in one direction for over a decade. For roughly ten years (call it 2013
to 2020), "a React app" meant one thing: the server sends an empty HTML shell and a JavaScript
bundle; the bundle boots; components mount; effects fire; data is fetched; the page assembles itself
in the browser. Everything we internalized as "how React works" is machinery for surviving inside
that model.

But that model was a stop on the road, not the destination, and the history makes the trajectory
hard to argue with. Trace the actual events:

```mermaid
flowchart TB
  subgraph ERA1["The client era: the browser earns every pixel"]
    direction TB
    E1("May 2013 · React is open-sourced<br/>components + the virtual DOM; the ecosystem goes client"):::neutral
    E1 --> E2("2015 · The SPA toolchain hardens<br/>Redux, client routers, fetch-in-effect: empty div + bundle"):::neutral
    E2 --> E3("Oct 2016 · Next.js 1.0<br/>server rendering as a framework default; the counter-current begins"):::cyan
    E3 --> E4("Oct 2018 · Suspense arrives, React 16.6<br/>the tree, not each component, coordinates waiting"):::cyan
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style ERA1 fill:#ffffff,stroke:#e0e0e0,color:#8a5a00,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

```mermaid
flowchart TB
  subgraph ERA2["The server era: stop shipping the app to render the app"]
    direction TB
    F1("Dec 2020 · React Server Components announced<br/>the zero-bundle RFC: rendering and data return to the server"):::blue
    F1 --> F2("Dec 2021 · React core comes to Vercel<br/>RSC's architect leaves Meta for Vercel; more follow"):::blue
    F2 --> F3("Mar 2022 · React 18<br/>concurrent rendering, streaming SSR, selective hydration"):::blue
    F3 --> F4("Oct 2022 · Next.js 13: the App Router<br/>RSC as an architecture: nested layouts, streaming, colocation"):::blue
    F4 --> F5("May 2023 · App Router stable, Next 13.4<br/>server-first becomes the recommended path; Server Actions arrive"):::blue
    F5 --> F6("Dec 2024 · React 19<br/>Actions, use(), stable RSC APIs: server-first is the platform"):::green
    F6 --> F7("Oct 2025 · Next.js 16 + React Compiler 1.0<br/>use cache and PPR-by-default; the compiler ends memo busywork"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style ERA2 fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> Thirteen years, one direction. The client era built machinery for surviving in the browser;
> everything since December 2020 has been about no longer needing to. Note what never shipped: a
> better fetch-in-effect, a nicer loading flag, a faster global store. The problems of the client
> era weren't refined; they were obsoleted. Dates are the official announcements (react.dev,
> nextjs.org, vercel.com).

Read the second half of that timeline the way the React and Next.js teams read it: _every major
primitive shipped since December 2020 assumes a server-first architecture._

- **[React Server Components](https://react.dev/reference/rsc/server-components)** moved rendering
  (and with it, data access) to the server, making "component that runs in the browser" the
  explicitly-marked exception rather than the assumption.
- **[Actions](https://react.dev/reference/rsc/use-server)** moved mutations to the server, making
  "POST to an API route, then juggle client state" unnecessary for the common case.
- **[Suspense](https://react.dev/reference/react/Suspense) and
  [streaming](https://nextjs.org/docs/app/guides/streaming)** moved loading states out of components
  and into the tree structure, making "this component shows its own spinner" an anti-pattern rather
  than a convention.
- **[Next.js 16](https://nextjs.org/blog/next-16)'s caching model** (opt-in caching, partial
  prerendering by default when enabled) is built on the assumption that most of a page is
  server-rendered and cacheable, with dynamic regions marked by Suspense, an assumption an SPA-style
  app violates on every page.
- **The [React Compiler](https://react.dev/learn/react-compiler)** removes the memoization busywork
  that made "just put everything in one big client component" feel pragmatic.

None of them help (several literally cannot function) in a tree that is client-rendered from the
root. The feature-level details live in [§23](23-new-primitives.md); what matters here is the shape
of the history. The client era's chronic problems (bundles that grow forever, request waterfalls,
loading-state choreography, caches the server never sees) were not solved _inside_ the client model.
They were solved by leaving it. So writing SPA-style code in the App Router isn't "sticking with
classic React." It is building on the legacy model of a platform that has already left, betting the
product's future against the roadmap of every tool we build on.

One entry on that timeline deserves a closer look, because it explains something people often read
as coincidence: why React's evolution and Next.js's evolution move in lockstep. **The React core
team is no longer just Meta.** In December 2021, Vercel hired Sebastian Markbåge (the architect of
React Server Components and much of Suspense) explicitly to keep working on React from inside the
company that builds Next.js
(["Supporting the Future of React"](https://vercel.com/blog/supporting-the-future-of-react)), and
more core members followed over the next two years: Andrew Clark, who led React 18's concurrent
rendering, among them. Check [React's own team page](https://react.dev/community/team) today: a
substantial share of the core team draws a Vercel paycheck. The consequence is structural, not
cosmetic. React 19 and the App Router weren't developed in parallel and reconciled later; they were
**co-developed**, with Next.js serving as RSC's reference implementation. So the App Router isn't
"Vercel's interpretation of where React is going." It is co-authored by the people who decide where
React goes, which is exactly why betting against its model is betting against React itself.

And none of this happened quietly. The people building the platform have been saying it out loud, on
stage and in writing, for over a decade. If you want the shift from the primary sources, these are
the ones worth your time:

| When & who                                                                         | What they said                                                                                                                                                                                                                                                                                                                                  |
| ---------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Nov 2014**: Guillermo Rauch (two years later: creator of Next.js)                | ["7 Principles of Rich Web Applications"](https://rauchg.com/2014/7-principles-of-rich-web-applications): before Next.js existed, principle #1 was already **"server rendered pages are not optional."** The stack we're using is this essay, industrialized.                                                                                   |
| **Mar 2018**: Dan Abramov (React core), JSConf Iceland                             | ["Beyond React 16"](https://legacy.reactjs.org/blog/2018/03/01/sneak-peek-beyond-react-16.html), the first public Suspense demo: **async UI as the framework's job**, not a loading flag in every component. The doctrine of [§11](11-suspense-streaming.md), six years early.                                                                  |
| **Dec 2020**: Dan Abramov & Lauren Tan, with Sebastian Markbåge's RFC (React core) | ["Data Fetching with React Server Components"](https://react.dev/blog/2020/12/21/data-fetching-with-react-server-components), the talk and RFC that **reset the entire roadmap**: rendering returns to the server, at zero bundle cost. Everything since builds on this hour.                                                                   |
| **Jan 2024**: Dan Abramov, overreacted.io                                          | ["The Two Reacts"](https://overreacted.io/the-two-reacts/), the essay form of the thesis: **UI is a function of data _and_ state**, and no single computer can evaluate that function alone. The best deep reading on _why_ the split exists.                                                                                                   |
| **May 2024**: React Conf 2024                                                      | [React 19 RC and the open-sourced React Compiler](https://react.dev/blog/2024/05/22/react-conf-2024-recap) share the keynote, and Abramov's ["React for Two Computers"](https://conf2024.react.dev/talks/6) makes **the conceptual case that server + client is the natural shape** of a web application, a talk Rauch publicly called seminal. |

Worth sitting with: the newest entry on that list is over two years old, and the oldest is more than
a decade. Adopting server-first in 2026 isn't early adoption; by the platform's own telling, we're
late to the memo.

## <a id="how-organized"></a>How this guide is organized

[§2](02-goals.md) defines what we're optimizing: the goals behind every pattern, each tagged as
universal React or Next-specific. [§3](03-mental-model.md) is the pivot of the document: what
actually happens when an App Router page renders, and why the traditional mental model fails quietly
now and loudly later. Parts A–C then elaborate each goal family with its patterns. Part D takes on
the data itself: where state lives ([§18](18-state-management.md)), where the network boundary sits
([§19](19-network-boundary.md)), and how a component library keeps the client boundary low
([§20](20-component-library-design.md)). Part E applies all of it: the
["Signs You're Doing It Wrong"](21-signs-doing-it-wrong.md) checklist, and a pattern-by-pattern case
study of a client-first app.

Two chip systems annotate every practice throughout:

- **`React`** / **`Next.js`** / **`UI/UX`**: whether the practice applies to any React app, is
  specific to (or dramatically amplified by) the App Router, or is a UI/UX concern that spans design
  and engineering ([§13](13-designing-for-the-unknown.md)).
- **`Critical`** / **`Very important`** / **`Important`**: how much it matters that we follow the
  practice. Critical items are foundational: getting them wrong undermines the architecture itself.
  Very important items are our default on every page, with occasional exceptions. Important items
  are strong habits with the lowest ceremony to deviate from. Wherever a practice has legitimate
  exceptions, they're named, so you know what a valid exception looks like, and the rule never feels
  arbitrary.

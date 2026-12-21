[← Contents](index.md)

_Chapter 21 · Part E: Applied_

# Signs You're Doing It Wrong

_A field guide to the tells. If you catch yourself doing one of these, you've probably drifted off
the server-first path. Each sign says what it usually means, names its honest exception, and links
to the chapter that fixes it._

These are smells, not sins. Every one of them has a legitimate exception, and every one of them has
a real example in [§22](22-anatomy-client-first-app.md), because every one of them shows up in real
production codebases. The point of a checklist is speed: something feels off, you scan, you find the
row, you follow the link. Read it that way. But before the list, the single reframe that makes most
of it unnecessary.

## <a id="the-question"></a>21.1 One question underneath all of them

Almost every sign below is a symptom of asking the wrong question first. The instinct carried over
from years of client React is: **"how do I get this data to this component?"** That question already
assumes the component fetches, in the browser, after mount. The phrasing carries the whole model in
with it. The right question, asked before any other, is blunter: **"why can't this be on the
server?"** And when the answer is a real one (it genuinely needs the browser), the immediate
follow-up is **"how far down can I push it?"** You are hunting for the smallest leaf that actually
needs interactivity, not reaching for a directive at the top of the file.

```mermaid
flowchart TB
  Q0("You need to render UI or read some data"):::neutral
  Q0 --> Q1{"Why can't this be on the server?<br/>the default question, asked first"}:::blue
  Q1 -->|"it can"| SC("Server component<br/>no client JS, no spinner"):::green
  Q1 -->|"it genuinely needs the browser"| Q2{"How far down can I push it?"}:::blue
  Q2 --> LF("Isolate the smallest interactive leaf<br/>everything above stays server"):::cyan
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
  classDef cyan fill:#e0f5f9,stroke:#0891b2,color:#0e7490
```

> The whole chapter in three boxes. The client component is the bottom of the ladder, reached only
> after the server has been ruled out and the boundary pushed as low as it goes, never the reflex at
> the top. Most signs below are what it looks like to skip a rung.

## <a id="questions"></a>21.2 The questions to keep asking

Make these reflexive. If you ask them honestly on every component, most of the signs below never get
a chance to appear.

- **Why can't this be on the server?** Not "can it," why not. Demand a concrete answer (it needs an
  event handler, browser state, an interaction). "It's easier this way" is not an answer.
- **If it truly can't, how far down can I push the boundary?** What is the smallest piece that
  actually needs the browser? Everything else stays on the server.
- **Am I about to write a spinner or a loading flag?** What is rendering it, and why isn't that the
  boundary's job instead of the component's?
- **Does the parent holding this data actually use it?** Or is it just a pass-through wire I'll have
  to maintain forever?
- **Should this live in the URL?** If it describes where the user is or what they're looking at, the
  request already carries it; the server can resolve it.
- **Does the server already have this?** If so, a client copy is a second source of truth that
  someone now has to keep fresh. Read it on the server instead.
- **Is this import needed in the first paint?** If not, where is the dynamic boundary that keeps it
  out of the initial bundle?

## <a id="boundary"></a>21.3 The boundary is in the wrong place

| The sign                                                   | What it means, and where it's fixed                                                                                                                                                                                                                                                                                                                                                                        |
| ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **"use client" sits on a page or layout.**                 | A directive at the top of a route segment forces everything beneath it into the browser, usually just to read params or run one handler. Push it to the leaf that needs it. Fixed in [§5.2](05-client-server-boundaries.md#what-requires) and [§5.3](05-client-server-boundaries.md#push-down). _Exception:_ a route that is genuinely interactive end to end, which is rare and worth a hard second look. |
| **One file holds a pile of components.**                   | Especially in the app directory: it hides the boundary, blocks code splitting, and grows into a God component. One component per file, interactivity isolated. Fixed in [§17](17-component-breakdown.md).                                                                                                                                                                                                  |
| **One component owns fetching, UI state, and callbacks.**  | That is the God component (or God hook): a single boundary that pulls the whole subtree client-side and couples everything to one object's shape. Fixed in [§5.9](05-client-server-boundaries.md#god-components) and [§15.4](15-minimize-the-wires.md#callbacks).                                                                                                                                          |
| **"use client" is your first move, not your last resort.** | If adding the directive is the reflex rather than the justified exception, the model is inverted: the browser is a cost to be argued for, not the default. Fixed in [§1](01-introduction.md#stakes) and [§5.1](05-client-server-boundaries.md#what-it-means).                                                                                                                                              |

## <a id="fetching"></a>21.4 Data is fetched the wrong way

| The sign                                                                                        | What it means, and where it's fixed                                                                                                                                                                                                                                                                                                                                                        |
| ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **You're fetching inside a [useEffect](https://react.dev/learn/you-might-not-need-an-effect).** | First-render data belongs on the server; the effect + state + isLoading triple is the tell you're rebuilding by hand what the framework does for free. Fixed in [§4](04-ssr.md) and [§16.3](16-dedupe-caching.md#client). _Exception:_ data that only exists after an interaction (search-as-you-type, autocomplete) does load client-side, but through a shared hook, never a raw effect. |
| **A mutation goes through a Next.js API route.**                                                | A [server action](https://react.dev/reference/rsc/use-server) replaces the hand-written POST endpoint and gives you end-to-end type safety and cache revalidation for free. Fixed in [§5.7](05-client-server-boundaries.md#self-contained) and [§23](23-new-primitives.md#use-server).                                                                                                     |
| **A first-render read goes through a proxy route.**                                             | If the data isn't born from an interaction, the server should fetch it directly, one hop, before paint, not bounce it through a route handler after hydration. Fixed in [§4](04-ssr.md); seen in the wild in [§22](22-anatomy-client-first-app.md#pattern-1). _Exception:_ reads genuinely first needed after an interaction.                                                              |
| **Queries are chained: one waits on another's result.**                                         | Dependent, `enabled`-gated client queries serialize round-trips that a server component resolves in a single pass with `Promise.all`. Fixed in [§14.2](14-blocking-requests.md#parallel).                                                                                                                                                                                                  |

## <a id="wiring"></a>21.5 Components are wired together that shouldn't be

| The sign                                                    | What it means, and where it's fixed                                                                                                                                                                                                                                                                                                                                                                                                 |
| ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **A parent fetches data and hands it to several children.** | Let each child ask for its own data; deduplication makes the repetition free, and the parent stops being a distribution hub. Fixed in [§15](15-minimize-the-wires.md) and [§16](16-dedupe-caching.md).                                                                                                                                                                                                                              |
| **A child receives a prop the parent never uses.**          | Passing anything through a parent that doesn't need it is a wire you will maintain forever for nothing. Components should take only what they themselves render. Fixed in [§15](15-minimize-the-wires.md#repetition).                                                                                                                                                                                                               |
| **A child calls back up so the parent can refetch.**        | `onSuccess` then `refetchAll()` is orchestration. Invalidate the cache instead ([`revalidateTag`](https://nextjs.org/docs/app/api-reference/functions/revalidateTag), [`router.refresh`](https://nextjs.org/docs/app/api-reference/functions/use-router), SWR `mutate`) and every reader updates itself, no wire required. Fixed in [§5.8](05-client-server-boundaries.md#refresh) and [§15.4](15-minimize-the-wires.md#callbacks). |

## <a id="loading"></a>21.6 Loading states and containers are misplaced

| The sign                                                     | What it means, and where it's fixed                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| ------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **A component renders its own spinner.**                     | Components don't own loading states; the [Suspense boundary](https://react.dev/reference/react/Suspense) above them does. A component that manages its own `isLoading` is doing the boundary's job badly. Fixed in [§11](11-suspense-streaming.md#no-own-loading).                                                                                                                                                                                                                                                                                                   |
| **The fallback includes the container the content sits in.** | The frame (card, table shell, page header) is known at first render and belongs outside the boundary, rendered on the server; only the unknown contents suspend. Putting the container in the fallback means it gets thrown away and rebuilt. Fixed in [§10](10-containers-content-shifting.md#reserving) and [§11](11-suspense-streaming.md#skeletons).                                                                                                                                                                                                             |
| **The suspending component brings its own container.**       | Same root cause, mirror image: the frame lives inside the child that suspends instead of in the layout, so it flickers in with the data instead of being there from the first byte. Fixed in [§10](10-containers-content-shifting.md#doctrine).                                                                                                                                                                                                                                                                                                                      |
| **Containers aren't sized on the server.**                   | If the box isn't rendered immediately and reserving accurate space for both the fallback and the real content, the page shifts when data lands. Reserve the space up front. Fixed in [§10](10-containers-content-shifting.md#reserving).                                                                                                                                                                                                                                                                                                                             |
| **A skeleton is standing in for content that was knowable.** | Skeletons exist to hold space for the _unknown_. A skeleton over the whole page, or over inputs, selects, buttons, toolbars, headings, and other structure that required no data, means the boundary swallowed content that could have painted finished on the first byte; the user is watching placeholders for things nobody had to wait for. Wholesale page skeletons need an exceptional reason to exist. Draw the boundary around the data, not around the region it happens to sit in. Fixed in [§11](11-suspense-streaming.md#skeletons) and [§4](04-ssr.md). |

## <a id="url-state"></a>21.7 State is living where the URL should own it

| The sign                                                    | What it means, and where it's fixed                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| ----------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Tabs are held in useState.**                              | A tab is where the user is. That belongs in the route (a segment or a search param), not in client state that resets on reload and can't be linked to. Fixed in [§9.3](09-server-resolvable-state.md#tabs).                                                                                                                                                                                                                                                                                                    |
| **The browser reads a query param to decide what to show.** | Reading `?x=` in a client component and conditionally rendering on it turns the URL into a client-state store the server can't use, and delays the content behind hydration. If output depends on the query string, resolve it on the server from the request. Fixed in [§9.2](09-server-resolvable-state.md#url-state). _Exception:_ genuinely ephemeral, client-only UI (an open menu, a hover state) that has no business in the URL at all, covered in [§9.7](09-server-resolvable-state.md#client-state). |

## <a id="bundle"></a>21.8 Too much JavaScript ships on first render

| The sign                                                         | What it means, and where it's fixed                                                                                                                                                                                                                                                                                                                                                           |
| ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **A heavy client package loads on first paint.**                 | Charting libraries, rich-text editors, and date pickers pulled into the initial bundle inflate time-to-interactive for UI most users never touch on load. Fixed in [§7](07-first-render-js.md#tax).                                                                                                                                                                                           |
| **Something not needed at first paint has no dynamic boundary.** | If it isn't on screen immediately (dialogs, drawers, below-the-fold panels), it should load on demand with [`next/dynamic`](https://nextjs.org/docs/app/guides/lazy-loading), not sit in the bundle every visitor downloads. Fixed in [§7.3](07-first-render-js.md#dynamic). _Exception:_ small modules that are needed right away, where a dynamic import only buys you an extra round-trip. |

## <a id="state"></a>21.9 Server data is being copied into client state

| The sign                                                                                | What it means, and where it's fixed                                                                                                                                                                                               |
| --------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Redux, thunks or a normalized client cache hold server data.**                        | The store is a second copy of the database, with its own loading flags and a freshness problem every mutation has to solve by hand. The server is the store. Fixed in [§18.2](18-state-management.md#redux).                      |
| **A mutation is followed by refetches, cache patches, `router.refresh()` or a reload.** | The writer is guessing who the readers are. Mutate in a server action and name the tags it touched. Fixed in [§18.3](18-state-management.md#mutations).                                                                           |
| **An effect copies a prop into state, or hydrates a store from props.**                 | The first render is wrong and then flips. Derive during render, reset with `key`. Fixed in [§18.5](18-state-management.md#mirrors). _Exception:_ a draft that should start from the server value, seeded once and reset by `key`. |
| **A store or "current request" variable lives at module scope in server code.**         | It is shared by every request in the process. Fixed in [§18.6](18-state-management.md#request-scope).                                                                                                                             |
| **The root layout is a pyramid of providers.**                                          | Feature state and data hooks run on every route, and a gate may blank the tree. Fixed in [§18.7](18-state-management.md#providers).                                                                                               |

## <a id="network"></a>21.10 The browser is talking to someone else's server

| The sign                                                                                           | What it means, and where it's fixed                                                                                                                                                                                                                                                |
| -------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Client code calls an external API's URL.**                                                       | The request bypasses rendering, the data cache, tags and dedupe, and needs credentials in the browser. Fixed in [§19.1](19-network-boundary.md#one-rule). _Exception:_ none; browser-born fetches go to your own route handlers ([§19.7](19-network-boundary.md#client-fetching)). |
| **An access token or API key is readable in the browser**, or a secret sits behind `NEXT_PUBLIC_`. | The credential is public. Keep it server-side behind an opaque session. Fixed in [§19.3](19-network-boundary.md#credentials).                                                                                                                                                      |
| **A server action takes a token, host or key as an argument, or skips auth.**                      | Every action is a public endpoint. Fixed in [§19.6](19-network-boundary.md#actions).                                                                                                                                                                                               |
| **Each row of a list fetches its own detail.**                                                     | An N+1 waterfall. Shape one query for the page on the server. Fixed in [§19.5](19-network-boundary.md#reads).                                                                                                                                                                      |
| **Authorization lives in a client guard, a layout or the proxy matcher.**                          | None of those protect the data. Check access in the data layer, next to every read. Fixed in [§19.4](19-network-boundary.md#dal) and [§19.8](19-network-boundary.md#proxy).                                                                                                        |

## <a id="components"></a>21.11 Shared components are designed around callbacks

| The sign                                                                         | What it means, and where it's fixed                                                                                                                                                                     |
| -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Tabs, pagination or sort take `onChange` and the caller calls `router.push`.** | Navigation rendered as buttons, and a client boundary forced onto every caller. Render links. Fixed in [§20.2](20-component-library-design.md#links). _Exception:_ in-page state that isn't a location. |
| **A house link calls `preventDefault()` and `router.push`.**                     | It drops new-tab, prefetch and scroll behavior. Fixed in [§20.3](20-component-library-design.md#dont-rebuild-link).                                                                                     |
| **Library components take `getHref`, `onNavigate` or `renderX` functions.**      | Closures don't serialize, so every consumer must be a client component. Pass data and elements. Fixed in [§20.4](20-component-library-design.md#inject-elements).                                       |
| **The shared UI package contains route strings, fetch calls or feature views.**  | The layering is defined by imports, not knowledge. Fixed in [§20.5](20-component-library-design.md#layers).                                                                                             |
| **A `useIsMobile()` hook chooses the markup.**                                   | A hydration flip, a layout shift, and a forced client boundary. Use CSS. Fixed in [§20.7](20-component-library-design.md#css-not-js).                                                                   |

## <a id="hygiene"></a>21.12 Server hygiene and build gates are switched off

| The sign                                                                                                                    | What it means, and where it's fixed                                                                                                                                                                                          |
| --------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **A module mixes secrets with code that ships to the client.**                                                              | The server/client line is a convention instead of a compile-time fact. Add `import "server-only"` and split server and public config. Fixed in [§19.3](19-network-boundary.md#credentials).                                  |
| **`ignoreBuildErrors` is on, or the hooks lint rule is disabled.**                                                          | The build has stopped telling you about the bugs this guide describes. Turn both back on and fix what they report; the hooks rule in particular catches the effect-sync patterns of [§18.5](18-state-management.md#mirrors). |
| **A shared library imports from the app.**                                                                                  | Dependencies point the wrong way, and the library can no longer be reasoned about alone. Fixed in [§20.5](20-component-library-design.md#layers).                                                                            |
| **Dev playgrounds live in the production route tree**, or production source maps are public.                                | Internal tooling and readable source ship to every user. Keep playgrounds out of the production build and upload source maps to your error-monitoring service instead of serving them.                                       |
| **Legacy weight in the bundle**: root `lodash` imports, several icon sets, `forwardRef` and `Context.Provider` boilerplate. | Import per function, pick one icon system, and drop what React 19 made unnecessary (`ref` is a prop; a context renders as `<Context>`). Fixed in [§8](08-bundle-size-code-splitting.md).                                     |

> **How to use this list**
>
> Don't treat it as a purity test. Treat it as a set of tripwires: when you catch yourself doing
> one, stop and ask the question from [§21.1](#the-question) before you write the next line.
> Sometimes the honest answer lands you on the exception, and that's fine, the exceptions are real
> and named on purpose. But most of the time the tripwire is telling you the truth, and the fix is
> one link away. The goal isn't zero client components; it's that every one of them is a decision
> you could defend out loud.

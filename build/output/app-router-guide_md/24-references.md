[← Contents](index.md)

_Chapter 24 · Appendix_

# References

_Every external source used in this guide, grouped by origin, with a note on what each one backs.
The official docs are the territory; go read them._

A reminder from [§1](01-introduction.md#read-the-docs): this guide is deliberately not
self-sufficient. It stitches together and elaborates on the official Next.js and React
documentation, and every chapter's "where to go deeper" links land here.

## <a id="nextjs"></a>24.1 Official docs: Next.js

- [Next.js 16 release post](https://nextjs.org/blog/next-16): Cache Components model, "use cache"
  replacing implicit caching, PPR-by-default under cacheComponents, Turbopack.
- [Getting Started: Caching](https://nextjs.org/docs/app/getting-started/caching): the current
  opt-in caching model.
- [next.config.js: cacheComponents](https://nextjs.org/docs/app/api-reference/config/next-config-js/cacheComponents):
  flag semantics; PPR as default behavior.
- [Guide: Migrating to Cache Components](https://nextjs.org/docs/app/guides/migrating-to-cache-components):
  migration semantics for existing apps.
- [Getting Started: Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components):
  boundary mechanics and composition patterns ([§5](05-client-server-boundaries.md)).
- [Getting Started: Fetching Data](https://nextjs.org/docs/app/getting-started/fetching-data):
  parallel vs sequential fetching, dedupe, streaming ([§14](14-blocking-requests.md)).
- [Getting Started: Linking and Navigating](https://nextjs.org/docs/app/getting-started/linking-and-navigating):
  prefetch modes, client-side transitions, the RSC payload on navigation, the
  dynamic-routes-without-loading.tsx trap, hydration delay ([§4](04-ssr.md#routing)).
- [Guide: Prefetching](https://nextjs.org/docs/app/guides/prefetching): prefetch configuration,
  hover-only prefetching, disabling for large link lists ([§4.5](04-ssr.md#prefetching)).
- [Rendering: Server Components (v14 guide)](https://nextjs.org/docs/14/app/building-your-application/rendering/server-components):
  the benefits of server rendering enumerated; static/dynamic/streaming strategies
  ([§4](04-ssr.md)).
- [File conventions: loading.js](https://nextjs.org/docs/app/api-reference/file-conventions/loading):
  instant loading states and streaming ([§11](11-suspense-streaming.md)).
- [File conventions: error.js](https://nextjs.org/docs/app/api-reference/file-conventions/error):
  error boundaries per segment ([§11](11-suspense-streaming.md)).
- [Parallel Routes](https://nextjs.org/docs/app/api-reference/file-conventions/parallel-routes):
  slots, default.js, independent loading/error per slot
  ([§14.3](14-blocking-requests.md#parallel-routes)).
- [Intercepting Routes](https://nextjs.org/docs/app/api-reference/file-conventions/intercepting-routes):
  URL-addressable overlays.
- [Lazy Loading / dynamic imports](https://nextjs.org/docs/app/guides/lazy-loading): deferring
  client bundles ([§7](07-first-render-js.md)).
- [Getting Started: Updating Data](https://nextjs.org/docs/app/getting-started/updating-data):
  server actions from client components, revalidation after mutations
  ([§5.7](05-client-server-boundaries.md#self-contained)).
- [revalidateTag](https://nextjs.org/docs/app/api-reference/functions/revalidateTag) ·
  [revalidatePath](https://nextjs.org/docs/app/api-reference/functions/revalidatePath): cache
  invalidation as the post-mutation refresh channel ([§5.8](05-client-server-boundaries.md#refresh),
  [§15.4](15-minimize-the-wires.md#callbacks)).
- [useRouter: router.refresh()](https://nextjs.org/docs/app/api-reference/functions/use-router):
  refresh for mutations outside server actions; merges a fresh RSC payload and keeps client-side
  state ([§5.8](05-client-server-boundaries.md#refresh), [§16.3](16-dedupe-caching.md#client)).
- [Guide: Data Security](https://nextjs.org/docs/app/guides/data-security): props passed to client
  components reach the client in full; pass only the fields rendered
  ([§5.1](05-client-server-boundaries.md#what-it-means)).
- [Guide: Package Bundling](https://nextjs.org/docs/app/guides/package-bundling):
  @next/bundle-analyzer for measuring first-render JS ([§7.4](07-first-render-js.md)).
- [page.js file convention](https://nextjs.org/docs/app/api-reference/file-conventions/page): params
  and searchParams as async page props ([§9.2](09-server-resolvable-state.md#url-state)).
- [useSearchParams](https://nextjs.org/docs/app/api-reference/functions/use-search-params): client
  reads of the query string; the Suspense requirement
  ([§5.6](05-client-server-boundaries.md#searchparams-boundary),
  [§9](09-server-resolvable-state.md)).
- [cookies](https://nextjs.org/docs/app/api-reference/functions/cookies): server-side preference
  reads; dynamic-rendering implications ([§9.6](09-server-resolvable-state.md#cookies)).
- [Form component](https://nextjs.org/docs/app/api-reference/components/form): string vs function
  action semantics, prefetching, progressive enhancement ([§23](23-new-primitives.md#form)).
- [useLinkStatus](https://nextjs.org/docs/app/api-reference/functions/use-link-status): pending
  state of the enclosing Link; fixed-size-hint guidance
  ([§23](23-new-primitives.md#use-link-status)).
- [next.config.js: reactCompiler](https://nextjs.org/docs/app/api-reference/config/next-config-js/reactCompiler):
  enabling the React Compiler in Next.js ([§23](23-new-primitives.md#compiler)).
- [Getting Started: Revalidating](https://nextjs.org/docs/app/getting-started/revalidating):
  `cacheTag`, `cacheLife`, `updateTag`, `revalidateTag(tag, "max")`, `revalidatePath`
  ([§18.3](18-state-management.md#mutations)).
- [API Reference: updateTag](https://nextjs.org/docs/app/api-reference/functions/updateTag):
  read-your-own-writes from server actions, and how it differs from `revalidateTag`
  ([§18](18-state-management.md)).
- [Guide: Data Security](https://nextjs.org/docs/app/guides/data-security): the data access layer,
  DTOs, `server-only`, and treating server actions as public endpoints
  ([§19](19-network-boundary.md)).
- [Guide: Authentication](https://nextjs.org/docs/app/guides/authentication): session verification
  and authorization in the data layer rather than in layouts or the proxy
  ([§19.4](19-network-boundary.md#dal)).
- [File Conventions: proxy.ts](https://nextjs.org/docs/app/api-reference/file-conventions/proxy):
  the Next.js 16 rename of middleware, and what belongs in it
  ([§19.8](19-network-boundary.md#proxy)).
- [API Reference: forbidden](https://nextjs.org/docs/app/api-reference/functions/forbidden):
  experimental 403 handling behind `authInterrupts`
  ([§12.8](12-error-boundaries.md#route-contract)).
- [API Reference: useSelectedLayoutSegment](https://nextjs.org/docs/app/api-reference/functions/use-selected-layout-segment):
  active state for link-driven tabs ([§20.2](20-component-library-design.md#links)).

## <a id="react"></a>24.2 Official docs: React

- [React 19.2 release post](https://react.dev/blog/2025/10/01/react-19-2): Activity, useEffectEvent
  stable, Suspense SSR batching, DevTools performance tracks, the compiler 1.0 era.
- [React blog index](https://react.dev/blog): the direction-of-travel narrative
  ([§1](01-introduction.md#direction)).
- [Introducing Zero-Bundle-Size React Server Components (Dec 2020)](https://react.dev/blog/2020/12/21/data-fetching-with-react-server-components):
  the timeline anchor for the server era ([§1](01-introduction.md#direction)).
- [React v18 (Mar 2022)](https://react.dev/blog/2022/03/29/react-v18): concurrent rendering,
  streaming SSR ([§1](01-introduction.md#direction) timeline).
- [React v19 (Dec 2024)](https://react.dev/blog/2024/12/05/react-19): Actions, use(), stable RSC
  APIs ([§1](01-introduction.md#direction) timeline).
- [Next.js 13 (Oct 2022)](https://nextjs.org/blog/next-13) ·
  [Next.js 13.4 (May 2023)](https://nextjs.org/blog/next-13-4): App Router beta to stable
  ([§1](01-introduction.md#direction) timeline).
- [Server Components](https://react.dev/reference/rsc/server-components): the RSC reference
  ([§3](03-mental-model.md), [§4](04-ssr.md)).
- [cache](https://react.dev/reference/react/cache): per-request memoization for server components
  ([§16.2](16-dedupe-caching.md#server)).
- [Suspense](https://react.dev/reference/react/Suspense): triggers, fallback semantics, SSR
  streaming ([§11](11-suspense-streaming.md)).
- [useDeferredValue](https://react.dev/reference/react/useDeferredValue): deferred re-rendering for
  heavy subtrees ([§11](11-suspense-streaming.md), [§23](23-new-primitives.md#use-deferred-value)).
- [You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect): the
  anti-pattern canon for fetch-in-effect, derived state, and prop-syncing
  ([§22](22-anatomy-client-first-app.md#pattern-3)).
- [Server Actions / "use server"](https://react.dev/reference/rsc/use-server): server functions
  callable from the client ([§5.7](05-client-server-boundaries.md#self-contained),
  [§23](23-new-primitives.md#use-server)).
- ['use client' directive](https://react.dev/reference/rsc/use-client): module-graph semantics and
  serialization rules ([§5](05-client-server-boundaries.md)).
- [hydrateRoot](https://react.dev/reference/react-dom/client/hydrateRoot): hydration attaches client
  components to server HTML and must reproduce its output
  ([§5.1](05-client-server-boundaries.md#what-it-means)).
- [memo](https://react.dev/reference/react/memo): a wrapper that accepts JSX as children doesn't
  re-render them when its own state updates
  ([§5.4](05-client-server-boundaries.md#children-pattern)).
- [useTransition](https://react.dev/reference/react/useTransition): isPending indicators,
  no-fallback transitions ([§5.7](05-client-server-boundaries.md#self-contained),
  [§11](11-suspense-streaming.md)).
- [Passing Data Deeply with Context](https://react.dev/learn/passing-data-deeply-with-context): the
  "before you use context" checklist ([§15](15-minimize-the-wires.md)).
- [lazy](https://react.dev/reference/react/lazy): deferred component loading; the top-level
  declaration rule ([§7.3](07-first-render-js.md)).
- [Choosing the State Structure](https://react.dev/learn/choosing-the-state-structure) ·
  [Sharing State Between Components](https://react.dev/learn/sharing-state-between-components): the
  state-placement principles behind [§9](09-server-resolvable-state.md).
- [use](https://react.dev/reference/react/use): reading promises with Suspense semantics
  ([§11](11-suspense-streaming.md), [§23](23-new-primitives.md#use)).
- [useActionState](https://react.dev/reference/react/useActionState): an action's result as form
  state plus a pending flag; replaced useFormState ([§23](23-new-primitives.md#use-action-state)).
- [useFormStatus](https://react.dev/reference/react-dom/hooks/useFormStatus): nearest-form pending
  state for composable submit buttons ([§23](23-new-primitives.md#use-form-status)).
- [useOptimistic](https://react.dev/reference/react/useOptimistic): optimistic values with automatic
  revert on failure ([§23](23-new-primitives.md#use-optimistic)).
- [useId](https://react.dev/reference/react/useId): hydration-safe unique ids
  ([§23](23-new-primitives.md#use-id)).
- [useSyncExternalStore](https://react.dev/reference/react/useSyncExternalStore): external-store
  subscriptions with a server snapshot ([§23](23-new-primitives.md#use-sync-external-store)).
- [useEffectEvent](https://react.dev/reference/react/useEffectEvent): non-reactive effect logic;
  stable in 19.2 ([§23](23-new-primitives.md#use-effect-event)).
- [Activity](https://react.dev/reference/react/Activity): hiding and restoring subtrees without
  unmounting ([§23](23-new-primitives.md#activity)).
- [ViewTransition](https://react.dev/reference/react/ViewTransition): canary-only status verified
  2026-07-17; watch for stabilization ([§23](23-new-primitives.md#view-transition)).
- [Profiler](https://react.dev/reference/react/Profiler): programmatic render-cost measurement
  ([§23](23-new-primitives.md#profiler)).
- [React Compiler](https://react.dev/learn/react-compiler): automatic memoization and 1.0-era
  guidance ([§23](23-new-primitives.md#compiler)).
- [form (react-dom)](https://react.dev/reference/react-dom/components/form): function-action form
  semantics underlying Next's Form ([§23](23-new-primitives.md#form)).

## <a id="talks"></a>24.3 Talks and essays

The primary sources for the "voices" table in [§1](01-introduction.md#direction): the platform's
authors saying server-first out loud, on the record, across a decade.

- [7 Principles of Rich Web Applications](https://rauchg.com/2014/7-principles-of-rich-web-applications):
  Guillermo Rauch, Nov 2014. "Server rendered pages are not optional," two years before Next.js
  existed.
- [Sneak Peek: Beyond React 16](https://legacy.reactjs.org/blog/2018/03/01/sneak-peek-beyond-react-16.html):
  Dan Abramov, JSConf Iceland, Mar 2018. The first public Suspense demo.
- [The Two Reacts](https://overreacted.io/the-two-reacts/): Dan Abramov, Jan 2024. UI as a function
  of data _and_ state; the best deep reading on why the server/client split exists.
- [React Conf 2024 Recap](https://react.dev/blog/2024/05/22/react-conf-2024-recap): React 19 RC
  keynote; the Compiler open-sourced.
- [React for Two Computers](https://conf2024.react.dev/talks/6): Dan Abramov, React Conf 2024. The
  conceptual case for the server/client paradigm.
- [Supporting the Future of React](https://vercel.com/blog/supporting-the-future-of-react): Vercel,
  Dec 2021. The Markbåge hire; React core co-staffed by Vercel.
- [Meet the Team (react.dev)](https://react.dev/community/team): the current React core roster
  across Meta and Vercel.
- [Understanding React Server Components](https://vercel.com/blog/understanding-react-server-components):
  Vercel's own RSC explainer; complements [§4](04-ssr.md) and [§5](05-client-server-boundaries.md).

## <a id="ecosystem"></a>24.4 Vercel and ecosystem

- [Cache Components for Instant and Fresh Pages (Vercel Academy)](https://vercel.com/academy/nextjs-foundations/cache-components):
  the teaching framing for the caching model ([§16](16-dedupe-caching.md)).
- [SWR docs](https://swr.vercel.app): client-side dedupe and cache, stale-while-revalidate
  ([§16.3](16-dedupe-caching.md#client)).
- [SWR mutate](https://swr.vercel.app/docs/mutation): keyed revalidation; the key replaces the
  refetch callback ([§5.8](05-client-server-boundaries.md#swr-refresh),
  [§15.4](15-minimize-the-wires.md#callbacks)).
- [nuqs docs](https://nuqs.dev): type-safe search-param state with `useState` ergonomics; shallow vs
  server-notifying URL writes, server-side parsing helpers
  ([§9.8](09-server-resolvable-state.md#nuqs)).

## <a id="community"></a>24.5 Community and secondary

Used for verification and narrative cross-checks only; where a claim matters, it is anchored to the
official sources above.

- [React 19.2 is here (LogRocket)](https://blog.logrocket.com/react-19-2-is-here/): 19.2 feature
  summary cross-check.
- [What's Next for React in 2026 (Telerik)](https://www.telerik.com/blogs/whats-next-react-2026):
  ecosystem direction cross-check.
- [The State of Server Components in 2026 (PkgPulse)](https://www.pkgpulse.com/guides/state-of-server-components-2026):
  adoption narrative cross-check.

[← Contents](index.md)

_Chapter 13 · Part B: Contain the Unknown_

# Designing for the Unknown

_Everything in [§10](10-containers-content-shifting.md) and [§11](11-suspense-streaming.md) assumed
the layout *can* be contained. That is not an engineering given; it is decided earlier, in design.
Some layouts are containable and some fight containment no matter how carefully they are
implemented, which makes stability a cross-team goal: engineering, UX, and design deciding together
what the page does while the data is still unknown._

> **"Design is how it works"**
>
> "Most people make the mistake of thinking design is what it looks like. People think it's this
> veneer, that the designers are handed this box and told, 'Make it look good!' That's not what we
> think design is. It's not just what it looks like and feels like. Design is how it works." Steve
> Jobs, in The New York Times Magazine, 2003
>
> That cuts both ways. If design is how it works, then design has technical elements, always, and
> the people who know how it works are obligated to be part of designing it. Comps aren't a fixed
> spec to implement, and mocks aren't the end of the conversation: how a layout behaves while its
> data is unknown is a design property, and it's one that engineering understands first. This
> chapter is about carrying that knowledge back across the table.

## <a id="shared-goal"></a>13.1 Stability is a cross-team goal

Cumulative Layout Shift is the engineering measurement of a goal that is fundamentally shared: **the
page must not move under the user.** Nothing they are reading jumps, nothing they are about to click
dodges, nothing "settles" in three visible steps. The metric lives in engineering's world, but its
causes mostly do not: they live in composition decisions (what shares an axis with what, what gets
how much space, what the page shows before the data) that are made in design, before any code
exists. A goal whose measurement belongs to one team and whose causes belong to another cannot be
owned by either alone. It has to be a standing conversation.

Today that conversation mostly doesn't happen, and the reason it must is timing.
**`Very important`** By the time engineering discovers a layout is unstable, the design is approved,
the component is half built, and every fix is a compromise: a hardcoded height that is wrong half
the time, a spinner where a skeleton should be, a container that scrolls awkwardly because the space
it was given never matched its content. The cheap moment to catch instability is _while the design
is still a design_: identifying the places where a composition introduces content that is hard to
contain, early enough that the UX can be shaped toward predictability instead of patched toward it.
Done consistently, that pressure compounds: the design system itself drifts toward layouts that are
stable by default, for the screens being built now and the ones not yet designed.

> **What the channel is for**
>
> Not a review gate, a two-way channel. Engineering brings what only engineering can see: which
> regions arrive late, in what order, and what the page does in the states the mock doesn't show. UX
> brings what only UX can see: which compositions are worth the containment cost and where stability
> should bend to hierarchy. The failure mode this chapter exists to prevent is both sides
> discovering the conflict after the layout is built.

## <a id="happy-path"></a>13.2 The comp is a happy path

A Figma comp is a snapshot of exactly one state: the **happy path**. The data has arrived, every
region is populated, and the row counts were chosen so the composition looks balanced inside the
frame: the table shows the six rows that fit, the cards have names of pleasant length, and nothing
is empty, loading, or overflowing. None of this is laziness; it is what comps are _for_: selling a
composition. But a static tool produces static answers, and the states that break layouts are
precisely the ones a static frame never has to confront: the second before the data arrives, the day
the table has one row, the customer whose program list needs three screens of scrolling.

The subtler version of the problem survives even in thorough comps. Often the empty state _is_
mocked, but it's drawn at the same size the container had when it held the artboard's eight rows, as
if "empty" were just different content in the same box. The box only had that size because eight
rows fit it; the height was an artifact of the sample data, not a decision. What the comp never
shows is the page _flipping between_ those states: empty today, 1 row after the first save, 300 rows
next quarter, with everything below the container living or dying by which state it's in. The count
is never knowable ahead of time; that is permanent. So the real design question is not "what does
empty look like?" but **"how do all of these states swap through the same space without pushing
everything else around?"**

So the questions engineering must put on the table, for every data-driven region in every mock, are
these:

- **"What does this region show before its content is known?"** Not "a spinner": what shape, what
  height, what happens to its neighbors while it waits
  ([§11.2](11-suspense-streaming.md#fallback-trade)).
- **"What happens when the content is much smaller than this?"** One row. Zero rows: the empty state
  is a designed state, not a gap ([§11.6](11-suspense-streaming.md#orthogonal)).
- **"What happens when the content is much larger than this?"** Does the region grow (pushing what's
  below it), scroll, paginate, or truncate? Someone must pick one, and the pick changes the layout.
- **"Which of these regions arrive at different times?"** Two regions that stream independently
  ([§11](11-suspense-streaming.md)) will resolve in either order; the design has to look intentional
  in both.

These questions are the channel from [§13.1](#shared-goal) in practice, and they flow both ways. The
more consistently they get asked, the more natural they become on both sides: engineers start
noticing containment problems in mocks reflexively and raising them while the design is still cheap
to change, and UX starts anticipating the unknown-size states in the compositions themselves, before
anyone has to ask. The deliverable is not any single fixed mock; it is that both teams end up
thinking in states by default.

## <a id="stacked-tables"></a>13.3 The worked example: two stacked tables

Here is a common hard case, and it looks completely innocent in a comp: two tables stacked
vertically inside the app chrome, say _Assignments_ above _Submissions_ on a program page. In the
mock, each shows a handful of rows and together they fill the content area exactly. Now walk the
states. On first paint the row counts are unknown (and even with SSR, the _server_ knows them but
the _designer_ still didn't when the heights were drawn). So how much vertical space does each table
get?

Every naive answer fails a different way. **Guess 1, split the height 50/50:** the guess is wrong
almost every time, because real data is skewed: the top table has 1 assignment and sits in a sea of
dead space while the bottom one crams 50 submissions into the same half and scrolls within it.
**Guess 2, size each table to its content with a min-height:** now the pre-data state reserves the
min-height, but the moment the top table's 30 rows arrive it grows and _shoves the bottom table down
the page_, possibly below the fold: the exact reading-interrupting shift this whole effort exists to
prevent, and it happens on every load, in front of the user. **Guess 3, just let both tables be
auto-height:** no constraints at all, so the table bodies are never contained and never scroll; the
content area around them (usually the whole page) becomes the scroll container instead. The shift is
the same as Guess 2: whatever the top table turns out to be pushes everything below it, except now
the page's total length is also data-dependent, the scrollbar jumps as each table resolves, and the
app chrome is the only thing standing still. Auto-height is not a neutral default; it is a decision
to let the data lay out the page.

```mermaid
flowchart LR
  G1("pre-data: 50/50 skeletons<br/>half each, plausible"):::amberdash
  G1 -->|"data lands, skewed like real data always is"| G2("Assignments · 1 row: dead space in its half<br/>Submissions · 50 rows: crammed + scrolling"):::red
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

> The 50/50 guess is stable (nothing moves when data lands) but wrong: real row counts are skewed,
> so one table drowns in dead space while the other scrolls inside a cramped half. Stability
> achieved, usability lost.

```mermaid
flowchart LR
  H1("pre-data: min-heights<br/>compact, tidy, a lie"):::amberdash
  H1 -->|"30 rows land on top"| H2("top table grows tenfold<br/>Submissions shoved below the fold, every load"):::red
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

> The min-height guess inverts the failure: the pre-data state is compact and tidy, and then the
> real content arrives and rewrites the page. The top table grows tenfold and the bottom table is
> thrown below the fold: a layout shift the user watches happen on every single visit.

### <a id="stacked-tables-resolution"></a>The resolution is a design decision

Notice what kind of problem this is. There is no clever CSS that makes "two stacked, unbounded
tables" stable, because the instability is in the _concept_: two regions of unknowable size
competing for one axis. The fixes all involve changing the design, which is exactly why design has
to be in the room:

- **Partition the viewport deliberately.** Give each table a fixed share of the content area (not
  necessarily 50/50: weighted by expected volume) and let each scroll _internally_. The frame never
  moves; only content inside each pane changes. This is the strongest containment, built with
  [§10](10-containers-content-shifting.md)'s flex-grow-and-scroll frame.
- **Cap the secondary table.** Decide one table is primary and give the other a fixed budget: "5
  most recent submissions" plus a "View all" link to its own page. Fixed row count, fixed height,
  fully containable; and often better UX than the original.
- **Don't stack them.** Tabs, a master-detail split, or side-by-side panes each remove the shared
  vertical axis entirely. If the user rarely needs both tables at once, the stack was the wrong
  composition to begin with.

```mermaid
flowchart LR
  I1("pre-data: panes fixed by design<br/>Assignments 40% · Submissions 60%, reserved"):::blue
  I1 -->|"data lands"| I2("same frame: the 1 row shows inside its pane<br/>the 50 rows scroll inside theirs · stable, still a compromise"):::amber
  linkStyle default stroke:#737373,stroke-width:1.5px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
```

> The stable version of the same page, drawn in the color it deserves: this is the better choice
> among the survivable ones, not a good outcome. The panes' geometry is identical before and after
> the data (the sparse table shows its one row inside its reserved pane, the busy table scrolls
> internally, nothing outside either pane ever moves), but a decision like this shouldn't have to be
> made at all. The real resolution is upstream: layouts, navigation, and pages designed to
> communicate the same information without stacking two unbounded regions on one axis in the first
> place.

All three resolutions share the property that matters: **the space each region occupies is decided
by design, before the data, instead of by whichever response happens to arrive.** That is what
"contain the unknown" means at the design layer.

And be clear about what the partitioned version is: _a compromise, not the ideal_. It makes the
stacked composition survivable (nothing moves), but the user still pays for it: a pane that is
mostly dead space when its table is sparse, an internal scrollbar working hard when it is busy, two
regions forever negotiating one axis. The genuinely better outcome is the one further upstream,
where the composition never puts two unbounded regions on top of each other in the first place:
tabs, a capped secondary list, a master-detail split. Engineering cannot get there alone, because
"don't stack these" is a design decision; this is [§13.1's channel](#shared-goal) paying for itself.
When the conversation happens at mock time, the answer is a better composition; when it happens at
build time, the answer is a partition.

## <a id="hard-patterns"></a>13.4 Other patterns that fight containment

Stacked unbounded regions are the most common offender, but the same analysis (walk the states, find
who moves) catches a family of patterns worth recognizing on sight, in review, before they are
built:

| Pattern                                   | Why it shifts                                                                                                                             | Stable version                                                                                                                  |
| ----------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **Stacked unbounded lists/tables**        | Regions of unknown size compete for one axis; whoever loads first wins.                                                                   | Partitioned panes with internal scroll; or cap one region.                                                                      |
| **Wizard dialogs sized per step**         | Each frame has drastically different content, so the dialog resizes (and re-centers!) on every step: the world moves between every click. | One frame sized for the largest step (smaller steps center inside it), or a top-anchored dialog that only ever grows downward.  |
| **Banners/alerts injected above content** | Appears after first paint and pushes the entire page down exactly when the user starts reading.                                           | Reserved banner slot in the chrome, or overlay/toast that floats.                                                               |
| **Images and embeds without dimensions**  | Height is unknown until the asset loads; every image shifts everything below it.                                                          | Aspect-ratio boxes reserved in CSS (`next/image` requires dimensions for exactly this reason).                                  |
| **Accordions/rows that expand inline**    | Expanding one row relocates every row after it; collapse and the page snaps back.                                                         | Fine when user-initiated (expected motion); unstable when expanded state is data-driven on load. Never auto-expand after paint. |
| **Type-dependent detail panels**          | A panel that renders wildly different content by record type changes size when the record loads.                                          | One panel frame with a designed layout per type, all sharing the frame.                                                         |

The wizard case deserves the spelled-out version because it hides so well in a comp. Each step is
mocked as its own artboard, each artboard is individually beautiful, and no artboard shows the
_transition_: a short confirmation step does not need the space the split-pane review step needs, so
the dialog snaps from 720px wide to 400px and back, re-centering each time, and the user's eyes
chase the buttons around the screen. The stable versions cost one design decision: size the frame
once for the largest step and let smaller steps breathe inside it, or anchor the top edge so growth
only ever extends downward. Both are decisions about the _set_ of steps, which is precisely what a
per-artboard mock never forces anyone to make.

```mermaid
flowchart LR
  subgraph PS["Sized per step"]
    direction LR
    W1("Step 1 · pick items<br/>mid-size dialog"):::neutral
    W1 --> W2("Confirm?<br/>small dialog, re-centered"):::amber
    W2 --> W3("Step 3 · split-pane review<br/>large dialog, re-centered again"):::red
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style PS fill:#ffffff,stroke:#e0e0e0,color:#b3261e,rx:8px,ry:8px
  classDef neutral fill:#ffffff,stroke:#c9c9c9,color:#171717
  classDef amber fill:#fdf3e3,stroke:#b45309,color:#8a5a00
  classDef red fill:#fdecea,stroke:#d93025,color:#b3261e
```

```mermaid
flowchart LR
  subgraph OF["One frame for the flow"]
    direction LR
    X1("Step 1 · pick items"):::green
    X1 --> X2("Confirm?<br/>centered inside the same frame"):::green
    X2 --> X3("Step 3 · split-pane review<br/>same frame; the buttons never move"):::green
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style OF fill:#ffffff,stroke:#e0e0e0,color:#157a4c,rx:8px,ry:8px
  classDef green fill:#e7f5ee,stroke:#2ea06d,color:#157a4c
```

> The same three-step flow, mocked per artboard versus designed as a set. In the top row every step
> is individually fine and the flow is chaos: the frame and the actions relocate on each click. In
> the bottom row the frame is sized once for the largest step, sparse steps center inside it, and
> the buttons stay put.

### <a id="wizard-shell"></a>Building the one frame: wizard drawers and dialogs

The design rule above has an engineering twin: **one component per flow.** **`React`**
**`Very important`** The drawer or dialog's shell (its container, header, tab bar, footer) is static
across every step, and only the inner content region changes as the user progresses. Never unmount
and remount three different drawers as the step changes; that rebuilds, re-lays out, and re-animates
the exact structure the user is mid-flow inside of. The goal here is the same as everywhere else in
the UI: **hold constant what is static and unchanging, maximize that structure, and minimize the
dynamic.** The one component that _is_ mounted and unmounted is the drawer itself: it's a floating
element, so it lives in its own dynamically imported file, mounted on open and unmounted on close
([§8.4](08-bundle-size-code-splitting.md#triggers)). Everything below applies verbatim to dialogs;
drawers just make the vertical geometry more interesting.

#### <a id="wizard-shell-bad"></a>The wrong shape: a drawer per step

The failure mode is worth seeing before the fix. Give each step its own drawer component and the
flow tears itself down on every advance: React sees a different element type each time, so it
unmounts the entire tree the user is standing in and mounts a lookalike.

```mermaid
flowchart LR
  D1("PickLearnersDrawer<br/>whole structure: header + content + footer"):::bad
  D1 -->|"unmount, remount"| D2("ReviewConflictsDrawer<br/>whole structure: header + content + footer"):::bad
  D2 -->|"unmount, remount"| D3("ConfirmAssignmentsDrawer<br/>whole structure: header + content + footer"):::bad
  linkStyle default stroke:#b3261e,stroke-width:1.5px
  classDef bad fill:#fdecea,stroke:#b3261e,color:#b3261e,stroke-dasharray:5 4
```

> A drawer per step. The dashed red box is the entire drawer, and every frame is a near-clone of its
> neighbors (same header, same content frame, same footer), yet all of it is unmounted and remounted
> on every click because the element type changed. The user pays for the duplication in replayed
> animations, lost focus, and reset scroll, and the code pays for it in three copies of the same
> shell.

**AssignLearnersFlow.tsx - a drawer per step: the frame rebuilds on every click** ✕

```tsx
'use client';
const DRAWERS = [PickLearnersDrawer, ReviewConflictsDrawer, ConfirmAssignmentsDrawer] as const;

export function AssignLearnersFlow({ programId, onClose }: Props) {
  const [step, setStep] = useState(0);

  /* A different drawer component per step. Each advance unmounts the
     entire drawer the user is standing in (container, header, footer,
     open animation, scroll position) and mounts a lookalike. */
  const StepDrawer = DRAWERS[step];
  return <StepDrawer programId={programId} onNext={() => setStep(s => s + 1)} onClose={onClose} />;
}
```

> The anti-pattern in one line: `DRAWERS[step]` changes the element type, so React reconciles by
> teardown. Each of the three drawers also duplicates the header and footer internally, which means
> "make the buttons match across steps" is now a maintenance task instead of a guarantee.

#### <a id="wizard-flow"></a>Wizard flows: one shell, a swappable step

The correct shape mounts one drawer for the whole flow. The shell (container, header, footer)
renders once per open; between the static pieces sits a **static content region**
(`flex min-h-0 grow overflow-hidden`) that is itself part of the frame. Only the step rendered
_inside_ that region changes, and the inner frame is what decides how to use the reserved space: cap
at it and scroll, or take all of it and center.

```mermaid
flowchart LR
  EM("empty / loading state<br/>fills full height & width; content centered"):::amber
  LS("list state<br/>at most full height; scrolls inside"):::amber
  EM -->|"slots in"| C1
  LS -->|"slots in"| C1
  subgraph SW["Wizard drawer · fills viewport height; disallows overflow"]
    direction TB
    h1("Drawer header · static"):::blue
    h1 --> r1("content region · static: reserves & fills the space<br/>for the dynamic content below"):::blue
    r1 --> C1("step content · dynamic"):::amberdash
    C1 --> f1("Footer: Previous / Next · static"):::blue
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style SW fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amber fill:#ffffff,stroke:#b45309,color:#8a5a00
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

> The wizard-flow anatomy. The outer double-headed arrow: the drawer fills the viewport height and
> disallows overflow, so the frame itself can never grow or scroll. The inner double-headed arrow:
> the static blue content region is what reserves and fills the space between the header and the
> footer, so nothing shifts when the step changes. Either kind of step content then slots into that
> region: the empty or loading state fills the full height and centers its content, while the list
> state caps at the available height and scrolls inside it. The region is fixed; only what fills it
> changes.

**AssignLearnersDrawer.tsx - one shell for the whole flow; only the step swaps** ✓

```tsx
'use client';
/* Mounted on open, unmounted on close, dynamically imported by its
   trigger (§8.4). The steps live in their own files. */
const STEPS = [PickLearners, ReviewConflicts, ConfirmAssignments] as const;

export function AssignLearnersDrawer({ programId, onClose }: Props) {
  const [step, setStep] = useState(0);
  const Step = STEPS[step];

  return (
    <Drawer onClose={onClose}>
      <div className='flex max-h-full grow flex-col overflow-hidden'>
        {/* Static: rendered once per open; never changes per step. */}
        <DrawerHeader title='Assign learners' onClose={onClose} />

        {/* Static container: reserves everything between the header and
            the footer and never changes. Only the step INSIDE it swaps;
            the step's inner frame decides how to use the space. */}
        <div className='flex min-h-0 grow flex-col overflow-hidden'>
          <Step programId={programId} />
        </div>

        {/* Static: the buttons never move under the user's cursor. */}
        <DrawerFooter>
          <Button onClick={() => setStep(s => s - 1)} disabled={step === 0}>
            Previous
          </Button>
          <Button onClick={() => setStep(s => s + 1)}>
            {step === STEPS.length - 1 ? 'Finish' : 'Next'}
          </Button>
        </DrawerFooter>
      </div>
    </Drawer>
  );
}
```

> Three steps, one drawer. The shell (container, header, footer) renders when the drawer opens and
> is never rebuilt; advancing the wizard changes `STEPS[step]` and nothing else. The wrong version
> mounts a different drawer per step, and the user watches the frame they were standing in tear down
> and reassemble on every click.

**PickLearners.tsx - dynamic content slotting into the static frame** ✓

```tsx
'use client';
export function PickLearners({ programId }: { programId: string }) {
  const { data: learners } = useLearners(programId);

  /* Unknown or empty: the static container already reserved the space.
     Take all of it (h-full + min-h-full) and center the children within
     it: the centering is free because the height is real and fixed. */
  if (!learners || learners.length === 0) {
    return (
      <div className='flex h-full min-h-full items-center justify-center'>
        {learners ? 'No learners to assign.' : <Spinner />}
      </div>
    );
  }

  /* List content: caps at the reserved height and scrolls inside it.
     No grow, no min-h-0: the container already owns the geometry. */
  return (
    <ul className='max-h-full overflow-y-auto'>
      {learners.map(l => (
        <LearnerRow key={l.id} learner={l} />
      ))}
    </ul>
  );
}
```

> Both fill modes of the inner frame, against the same reserved space. A spinner or empty message
> takes the full height (`h-full`) and centers within it; a list caps at that height (`max-h-full`)
> and scrolls inside it with `overflow-y-auto`; and in neither case does the drawer's frame move a
> pixel. The panel showing its own loading indicator is the legitimate case
> ([§16.7](16-dedupe-caching.md#when-client)): the drawer is the container, and its content was
> never knowable before the click.

#### <a id="tabbed-flow"></a>Tabbed flows: tabs in the static shell

When the "steps" aren't ordered, the shell gains a tab bar and loses the footer, and the doctrine
doesn't change: the tab bar is part of the static frame, the content region below it is a static
container, and only the panel inside that region swaps.

```mermaid
flowchart LR
  EM("empty / loading state<br/>fills full height & width; content centered"):::amber
  LS("list state<br/>at most full height; scrolls inside"):::amber
  EM -->|"slots in"| C2
  LS -->|"slots in"| C2
  subgraph TD["Tabbed drawer · fills viewport height; disallows overflow"]
    direction TB
    h2("Drawer header + tab tiles · static<br/>active tab is the darker tile"):::blue
    h2 --> r2("content region · static: reserves & fills the space<br/>for the dynamic content below"):::blue
    r2 --> C2("tab content · dynamic"):::amberdash
  end
  linkStyle default stroke:#737373,stroke-width:1.5px
  style TD fill:#ffffff,stroke:#e0e0e0,color:#0757ba,rx:8px,ry:8px
  classDef blue fill:#eaf3fe,stroke:#0070f3,color:#0757ba
  classDef amber fill:#ffffff,stroke:#b45309,color:#8a5a00
  classDef amberdash fill:#fdf3e3,stroke:#b45309,color:#8a5a00,stroke-dasharray:4 3
```

> The tabbed anatomy: the same two double-headed arrows (the drawer fills the viewport height and
> disallows overflow; the static blue content region reserves and fills the space below the tab
> bar), with the active tab shown as a darker filled tile rather than an underline. The user skips
> around freely, and just as in the wizard-flow case, either kind of content slots into the same
> fixed region: only the amber inner frame ever changes.

**ProgramDetailsDrawer.tsx - tabbed flow: static tabs, same doctrine** ✓

```tsx
'use client';
const TABS = { details: DetailsTab, schedule: ScheduleTab, history: HistoryTab } as const;

export function ProgramDetailsDrawer({ programId, onClose }: Props) {
  const [tab, setTab] = useState<keyof typeof TABS>('details');
  const Tab = TABS[tab];

  return (
    <Drawer onClose={onClose}>
      <div className='flex max-h-full grow flex-col overflow-hidden'>
        <DrawerHeader title='Program details' onClose={onClose} />

        {/* Static: the tab bar holds still; the user skips around freely. */}
        <TabList value={tab} onChange={setTab} />

        {/* Static container: everything below the tabs, stretched to the
            bottom. Only the tab panel INSIDE it swaps. */}
        <div className='flex min-h-0 grow flex-col overflow-hidden'>
          <Tab programId={programId} />
        </div>
      </div>
    </Drawer>
  );
}
```

> The tabbed cousin: no footer, tabs pinned at the top, and the same flex-grow region absorbing
> everything beneath them. Tab identity in `useState` is correct here, not a violation of
> [§9.3](09-server-resolvable-state.md#tabs): these tabs live inside a transient overlay, not a
> page, which is exactly the ladder's bottom rung. One drawer, three tabs, and only `TABS[tab]` ever
> changes.

## <a id="seed-data"></a>13.5 Seed data is part of the discipline

There is a development-side habit that keeps all of the above honest: **test with data volumes that
vary wildly.** **`Very important`** A dev database seeded with three tidy rows per table is the
engineering version of the happy-path comp: every layout looks contained because nothing ever has
enough content to fight. The failure modes in this chapter only become visible when the seed data
forces them: one table with 1 row above a table with 50; a program title that wraps to three lines;
a list that is legitimately empty; a page where one region resolves instantly and its sibling takes
two seconds.

So seed generously and unevenly, on purpose: some entities with 0 children, some with 1, some with
5, some with 50 or 500. Make the skew part of the fixture set rather than something you construct by
hand once and lose. And when a layout survives the skewed seed _and_ a throttled network, it has
actually earned the word "stable": the states design signed off on and the states the seed data
forces are, together, the whole state space.

> **The checklist, for design reviews**
>
> For every data-driven region in the mock: (1) What renders before the data? (2) What does 0 / 1 /
> 50 items look like? (3) When it's bigger than its space: grow, scroll, paginate, or truncate? (4)
> Which regions arrive at different times, and does the page look intentional in both orders? (5)
> Does anything already painted ever move? If a question has no answer, the mock isn't done; if the
> answer is "it moves," the design isn't stable.

## <a id="rules"></a>The rules

| Rule                                                                                                                                                        | Scope       | Importance           |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------- | -------------------- |
| **Keep the engineering/UX channel open, in both directions:** containment concerns surface while a design is still a design, not after the layout is built. | **`UI/UX`** | **`Critical`**       |
| Every data-driven region in a mock needs its **pre-data, empty, sparse, and overflowing states** answered before it is approved.                            | **`UI/UX`** | **`Critical`**       |
| **Regions of unknown size must not compete for one axis.** Partition the space, cap one region, or change the composition.                                  | **`UI/UX`** | **`Critical`**       |
| Overlays and dialogs get **one frame per flow**, sized for the largest step; steps change inside the frame.                                                 | **`UI/UX`** | **`Very important`** |
| Seed data **skewed on purpose** (0 / 1 / 5 / 50 / 500) so unstable layouts fail in development, not in front of users.                                      | **`UI/UX`** | **`Very important`** |

> **Where to go deeper**
>
> [web.dev: Cumulative Layout Shift](https://web.dev/articles/cls) - the metric itself, with the
> field data on how shifts are scored; useful for the engineering half of the conversation.
> [web.dev: Optimize CLS](https://web.dev/articles/optimize-cls) - the standard remediation catalog
> (dimensions on media, reserved space for late content).
> [Next.js docs: \<Image>](https://nextjs.org/docs/app/api-reference/components/image) - why the
> component demands width/height: reserved space as an API requirement.
> [React docs: \<Suspense>](https://react.dev/reference/react/Suspense) - fallbacks are UI you
> design, not UI you get.

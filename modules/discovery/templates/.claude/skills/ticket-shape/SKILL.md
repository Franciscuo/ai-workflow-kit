---
name: ticket-shape
description: How a tracker ticket body is written in this repo — which of the three shapes a ticket takes given its type, what every section of each has to carry, and the style rules that apply to every body regardless of who wrote it. Read this before writing or rewriting any ticket description, whether by hand, through /{{PREFIX}}:ticket, or as a wayfinder child ticket. The type is decided elsewhere (wayfinder picks research/prototype/grilling/task, /{{PREFIX}}:ticket picks Bug/Story/Task); this maps type to shape — Question, Default, or Hypothesis.
---

# Ticket shape

This is the **body contract**: the single source for ticket bodies when the discovery module is installed. The base `/{{PREFIX}}:ticket` follows it for every body it drafts.

**The type is decided elsewhere; the shape follows from it here.** `wayfinder` decides which wayfinder type a map child is. `/{{PREFIX}}:ticket` decides whether a standalone issue is a Bug, a Story (a feature or an improvement) or a Task, and owns the workflow around it — classify, gather evidence, check for duplicates, stop for approval, create. Neither of them decides how the description reads. That is this file, and it is why the shape table below is keyed by type.

| Producer | Decides | Writes |
| --- | --- | --- |
| `/{{PREFIX}}:ticket` | Bug / Story / Task | Standalone issues. Nothing is created without an explicit "go" |
| `wayfinder` | `research` / `prototype` / `grilling` / `task` | Children of a map |

A contract living inside one of them would drift the moment the other was edited.

## Title

One line, concrete, no ticket-speak filler. "Order list shows a cancelled order as active until the next sync" beats "Fix order state handling".

## The ticket stands on its own

A reader gets the full context, the why, and the expected outcome from this ticket alone, without opening a sibling or a linked issue. If the real spec lives in a document or another ticket, read it while drafting and **inline what this ticket needs** — never write "see {{TRACKER_KEY}}12" or "per the plan". Other identifiers may appear only as pointers (an out-of-scope boundary: "push notifications → {{TRACKER_KEY}}31"), never as required reading.

**One exception, and only one: a wayfinder child may lean on its map.** The map is loaded first by design — it is the low-resolution view every session orients to before choosing a ticket — so a Question-shape body does not restate the destination or the decisions already made. It still may not lean on a *sibling* ticket. Everything a standalone `/{{PREFIX}}:ticket` issue produces stands entirely alone, because nothing is loaded before it.

## Pick the shape from the type

Three shapes. The type decides, and only one row leaves anything to judgement.

| Type | Shape | Why that one |
| --- | --- | --- |
| Bug / Story / Task | **Default** | It carries a Problem or a Goal — something to fix or build, verified by acceptance criteria |
| `research` | **Question** | Resolved by a subagent that returns findings; the main session posts them as a comment after the developer's yes. Steps would prescribe its method |
| `prototype` | **Question** | The artifact is the output; the verdict is recorded on resolution, not predicted in the body |
| `grilling` | **Question** | A live conversation, one question at a time. A body with steps pre-empts it |
| `task` | **Question** *or* **Hypothesis** — ask below | The only type that splits |
| A `/{{PREFIX}}:ticket` issue whose work is putting something to the test | **Hypothesis** | An acceptance run or a manual check is not a Problem and not a Goal |

### The one judgement call — `task`

A task ticket is manual work that unblocks a decision, and it comes in two kinds. Ask one question of the work:

> **Can anything here come back wrong or unusable?**

**No** — it is a chore. Provisioning access, signing up for a service, moving data, registering a config block. It either happens or it doesn't; there is no result to record beyond what it produced. **Question shape**, with a checklist.

**Yes** — something is being put to the test, and the ticket has to say what a wrong answer looks like **before** anyone runs it. **Hypothesis shape.** This covers both an acceptance run confirming a belief you expect to hold *and* a measurement whose result is unknown — the prior differs, the structure does not.

That same question is the only reason a `/{{PREFIX}}:ticket` issue ever leaves the default shape. It is not asked of `research`, `prototype` or `grilling`: those resolve through a subagent, an artifact, or a conversation, and the answer lands in a resolution comment rather than in the body.

---

## Question shape — one section

```markdown
## Question

<the decision or investigation this ticket resolves, sized to one agent session>
```

The answer is **not** part of the body — it is posted as a resolution comment when the ticket closes, and gisted onto the map's *Decisions so far*. Assets are linked from the issue, not pasted in.

Two additions, each for one type:

- **`research`** — if a downstream decision needs the answer in a particular form, say so inside the question: *"…and whether that field is present on the event itself, because the next state cannot be set without it."* That is the usability condition, stated where the subagent will read it. Do not add sections for it.
- **`task`, chore kind** — follow the question with the checklist the human runs, in order, with exact commands. Terminal work is HITL here: the agent writes the checklist, the human runs it.

## A prototype attaches its artifacts and records its verdict

**Both, every time, before the ticket closes. Neither is optional and neither substitutes for the other.**

The prototype's code lives in `prototypes/<ticket-key>/` (a README with the question and the one run command) on the branch `discovery/<map-key>` (or `discovery/<ticket-key>` with no map), committed at the ticket's resolution STOP. It never changes production code; folding the winner into real code is `/{{PREFIX}}:build`'s job, from the recorded decision.

1. **List every variant that was built**, including the ones that lost, each with its path under `prototypes/<ticket-key>/`, plus a screenshot where the tracker accepts images. A prototype is a comparison, and a verdict with only the winner listed cannot be re-read later — nobody can tell what it beat or why the alternatives were worse. Keep each round as its own file rather than overwriting it, and name them so the loser is obviously a loser: *Round 1 — A vs B vs C (rejected)*, *Round 2 — D vs E (E chosen)*.
2. **Record the verdict as a resolution comment**: which one, why, and what the choice does *not* settle. State the reasoning even when it contradicts what the ticket's author argued for — especially then.

A branch alone is not an artifact. The comment names files and paths, not just a branch: if the page is worth reacting to, it is worth still being readable in six months from the ticket and the merged discovery PR.

### The failure this removes

A prototype ticket closes with a verdict comment and **no attachments at all**. Three treatments were built, round 1 was overwritten in place by round 2, and every page lived on one unpushed local branch. The decision was recorded; the thing the decision was made against was one `git branch -D` from being unrecoverable. The rule that came out of it: every time a prototype runs, the pages go up — always.

## Default shape — exactly four sections, in this order

1. **Context** — what part of the system this lives in and why it matters. 2-4 sentences. Name the real components, endpoints, events, files. If this is a subtask of a bigger effort, restate in one line the problem that effort exists to solve.
2. **Problem** (bug) or **Goal** (story or task) — what is wrong or what should exist. Concrete: the input, the wrong outcome, the field, the count. Not "state is sometimes stale" but "`status` is only written on the nightly job, so an order cancelled at 10:00 still shows `active` in `GET /api/orders/:id` until 02:00".
3. **A dynamic section — title it for what the implementer actually needs.** Not a fixed heading; pick it per ticket:
   - Backend/event ticket → `Which event and what it returns` (event, fields, the exact response shape)
   - Frontend ticket → `Endpoint it calls` (method, path, response shape, what updates it)
   - Bug → `Evidence` or `How to reproduce` (the payload, the sequence, the log line)
   - Unknown platform behaviour → `What would settle it` (the experiment, not a guess)
   - Contract change → `What changes` (the before and after of the type or endpoint)
4. **Acceptance criteria** — a short checklist of observable behaviour someone can verify against a running system. Each item is an outcome you can see: the list shows the order as `cancelled` within 10 seconds of the cancel; the confirmation email arrives once, not twice; the card closes on its own when the action is completed elsewhere.
   - **Not process milestones.** "PR merged", "deployed", "service refactored", "tests pass" are implementation steps, not acceptance criteria. They belong in the Goal, not here — nobody can check them against a running system and they say nothing about whether the thing works.
   - **Frame as the outcome, not the task.** "A cancelled order disappears from the active list at the next refresh" — not "wire up the cancel event".
   - For a change with no visible surface, the observable can be an API response or a row, but state it as the outcome ("`GET /api/orders` returns `status: cancelled`"), not the internal step.
   - Ban "works correctly", "is robust", "handles edge cases".

## Anything with a screen says what it looks like

**A ticket labelled `frontend` or `fullstack` may not be written without one of these three. No exceptions, whatever shape it is.**

1. **A design to point at** — a prototype's verdict, a document, a linked artifact. Name it, and name which variant won if there was more than one.
2. **A section of visual indications**, when the change is small enough not to need a design: the exact strings, the states an element moves through, where it sits relative to what is already on screen, and what it looks like in each state. Small means *a delta on something already drawn*. A new element with its own layout is not small.
3. **One line saying it changes nothing visible** — for a refactor or a data change behind an unchanged screen. Say it explicitly, so the next reader knows the design is absent on purpose rather than forgotten.

Acceptance criteria about truthfulness are not a design. "The row shows the latest status", "the draft survives a reload", "the empty state claims nothing the backend cannot know" — every one of those can pass on a screen nobody would want to look at. They are necessary and they are not sufficient.

### A design is quoted as values, never paraphrased

**When a prototype exists, the ticket carries the RESOLVED VALUES, not a description of them.** A ticket that says "the blocked row carries a rail and a hue tint" cannot be checked, and it does not stay true.

Three rules, and all three exist because all three were broken at once:

1. **Name the variant.** A prototype built over many rounds is layered overrides, and which round is in force depends on the variant it selects. Deleted rounds can still be in the file as base rules that later selectors override. A ticket that points at "the prototype" without naming the variant points at every round at once.
2. **Quote resolved values in a table** — the tokens, the surfaces, the measured sizes. Extract them mechanically (a script that reads the winning variant's computed values into a spec file) rather than reading them off by eye. Say in the ticket which file wins if the two ever disagree.
3. **Make at least one acceptance criterion mechanical.** "Matches `design/<screen>.spec.json`, or is listed in the divergence table with a reason" is checkable. "Looks like the design" is not.

<!-- <<FILL: if the repo has a design system or a design-token export, name the command that extracts resolved values here. If not, delete the parenthetical in rule 2 and keep the rule. -->

**A local path is not a pointer.** A local route, `localhost:<port>`, anything under `.claude/worktrees/` — none of it resolves for anyone else, and a tracker attachment may be unreadable to anything without a session. The artifact belongs in the repo or attached where everyone can open it.

#### The failure this removes

A ticket is written describing an early round of a prototype. The winning variant came later and **deleted two of the elements the ticket describes** — changes made days before the ticket. It gets built exactly as written: the deleted elements go in, and a layout fix is engineered to compensate for one of them, solving a problem the design had already removed.

Nothing catches it. The tests pass, the screenshots look plausible, and the reviewer agents review against the same stale prose. It surfaces only because the developer asks "is this actually the final design?" — and a clean-context agent handed just the ticket text answers that two developers building from it would not produce the same screen.

The same ticket names a concept (a grouping) that does not exist on that screen and belongs to a later ticket. A reader could not build it and could not tell that it was out of scope.

### The failure this removes

A ticket turns a screen into something new. Its five acceptance criteria are all about truthfulness and exactly one is about layout. It passes all five, and the screen is still weak — because **no ticket in that milestone owned how anything looked**, and the mockups it inherited were rough sketches that fix *what information appears and in what order*, never how it reads.

The bill arrives in one sitting on a real device: an input below the fold and untappable, a keyboard that dismisses itself, a page that scrolls instead of the list, a panel with no way back, and a list that will not sit at its newest item. Five defects, none visible to the test suite, none visible on a desktop browser at desktop width, all found by a person holding the thing.

The point is not that those were missed. It is that the ticket gave nobody anything to miss them against.

## Hypothesis shape — exactly four sections, in this order

This shape has no Problem and no Goal. It has something being put to the test, a way to test it, and a record. Acceptance criteria are not a separate section: the Expected outcome column *is* the criteria, stated per step.

1. **Context** — what has been exercised and what has not, and why the gap matters now. Say what the existing tests or experiments actually prove and where they stop. Name the code carrying the risk with `file:line`, not just the feature: "`tick()` at `src/clock.ts:47` treats a dead process as outranking every other signal — a one-way door to `dead`" beats "process handling is untested".
2. **Hypothesis** — one sentence for what is being tested overall, then the numbered items that carry the actual risk. Each takes **one of two forms**, and both are hypotheses:
   - **A belief you expect to hold** — "H1: the captured id really is the upstream request's id". Used when the claim exists and you think it is true.
   - **The condition for a usable answer** — "H1: the two notification cases are separable by `type`". Used when the answer is unknown. Say what result would make it *unusable*, because that is the outcome the ticket exists to catch.

   Either form names three things: **the mechanism** with its `file:line`, **what depends on it**, and **what breaks if it comes back wrong**. An item nobody could observe failing is not a hypothesis — cut it. Two to five; if there are more, the ticket is two tickets.
3. **Steps to reproduce** — in run order, with the exact commands and any setup (env vars, shell helpers, how many terminals). Every step says **which hypothesis it tests**. A step already exercised synthetically, or under conditions that do not match the real thing, is marked as such — it is not signed off, and saying so is the whole reason this ticket exists. If a cheap check would invalidate the whole run, put it before step 1.
4. **Expected outcome** — per step, the observable: the state value, the field name, the exact string, the timing bound. Then two closing lines that are not optional:
   - The **known limits**, listed explicitly, so a documented limitation is never recorded as a failure.
   - **Any step that fails is a bug, not a limitation to document** — unless it is on that list.

   State the resolution condition too: every step recorded with what it actually did. **"Looked fine" is not a result** — put that sentence in the ticket.

## Style rules (non-negotiable)

These apply to all three shapes and to every producer.

- Plain sentences, plain words. Evidence, not adjectives. Banned: leverage, robust, comprehensive, ensure, seamless, crucial, delve.
- Short sections. Under ~250 words unless the evidence genuinely needs more — a hypothesis-shape ticket usually does, and that is fine.
- No emoji, no AI attribution, no "Generated with" footer, no scaffolding beyond the headings. The ticket reads like the developer wrote it.
- **Mark what is unverified.** If the ticket rests on a claim that is documented but never measured, say so in the body. A design built on a limitation that turns out not to exist is the cost of skipping this.
- **No secrets or personal data.** Tokens, API keys, internal addresses, customer data, real file paths from someone's home directory — none of it goes in a ticket. Refer to `<token>` or `~/...`. This holds even when quoting a payload captured during drafting.

<!-- <<FILL: add the company's own data rules here (PHI, PII, PCI, customer names) if they are stricter. -->

## The failure this removes

An acceptance task is written as a bare checklist: register the integration, use the product for an hour, work the twelve-row table. It tells the human what to type and nothing about what would count as a failure — so the only result it can produce is "looked fine", which proves nothing. It has to be reconstructed into hypotheses before it can be run, and the reconstruction is what surfaces that one counter was already suspect and that a key event had only ever fired under the wrong conditions.

Question shape with a checklist is right for a chore. It is wrong for anything that can come back wrong — and `task` covers both, which is why it is the one type that splits.

## Who reads this

- `/{{PREFIX}}:ticket` — the body of any standalone issue it drafts, when the discovery module is installed.
- `wayfinder` — every map child, whichever type it assigned.
- Any hand-written or rewritten ticket body.

This skill does not create, update, or post anything. It says how a body reads; `/{{PREFIX}}:ticket` and the tracker (see `.claude/skills/wayfinder/TRACKER.md`) do the writing.

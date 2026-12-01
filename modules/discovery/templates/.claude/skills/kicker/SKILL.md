---
name: kicker
description: Work out how to tackle a ticket before any work starts — which skill, command or agent it routes to, and whether it is takeable at all. The wayfinder type label is the decision; project, milestone and estimate are not. Read this when a ticket is named and the next move is not obvious ("let's do {{TRACKER_KEY}}14", "what should I pick up", "is this a build ticket"), and before reaching for /{{PREFIX}}:build on anything.
---

# Kicker

A ticket has been named. Before anything else: **what kind of work is this, and where does it go?**

The answer is already on the ticket. Wayfinder gives every ticket it charts a wayfinder type label (`research`, `prototype`, `grilling`, `task`, or the map label), and that label — not the ticket's title, not its milestone, not how the body reads — picks the route. This skill reads the ticket, checks it is takeable at all, and hands back one route with its first command and its closing move.

**Kicker recommends. It does not run the route and it does not claim the ticket.**

- The commands it points at — `/{{PREFIX}}:build`, `/{{PREFIX}}:ticket`, `/{{PREFIX}}:docs`, `/{{PREFIX}}:refresh-agents`, `/wayfinder` — are human-invoked only. Kicker prints the command for the developer to run; recommending a route and taking it in the same breath is how a wrong route gets three steps in before anyone reads it.
- Claiming (as `TRACKER.md` defines it) is the first act of *working* a ticket. A ticket claimed by a session that then hands back a recommendation and stops is a ticket that looks taken and isn't.

## Step 1 — read the ticket

Read it **with its relations**. The exact call is in `.claude/skills/wayfinder/TRACKER.md`.

**A read that does not ask for relations comes back with the relations key absent — not empty, absent.** Skip it and every ticket looks unblocked, so kicker's core judgement is wrong in the one direction that costs you a session.

Five fields decide everything:

| Field | What it settles |
| --- | --- |
| labels | **The route.** One wayfinder type label, or one from the optional `by` group, or none |
| parent | Whether it hangs off a map — the map's Notes and Order apply to it |
| status / claim | Not admitted yet (e.g. a backlog state) · unclaimed · claimed by someone — the claimed and unclaimed states are whatever `TRACKER.md`'s contract table defines (a status on some trackers, a label on others) |
| blocked-by relations | Takeable now, or waiting |
| description | Can pin a type to HITL, or carry an explicit checklist |

### The fields that decide nothing

Project, milestone, estimate, due date, cycle/sprint. **A decision ticket can carry all five, exactly like a build ticket does.** A manual acceptance task with a project, a milestone, an estimate, a due date and an urgent priority looks identical to real build work on every field except the label.

The milestone is actively misleading here: a decision carries the milestone of the *earliest phase its answer can change*, so a decision can sit in an earlier milestone than its own parent map. Read the label.

### The two optional label groups

**Both groups are optional.** A repo that never created them routes non-wayfinder tickets by content instead (see Step 3). Where they exist: at most one from each group per ticket (the tracker may or may not enforce it — see `TRACKER.md`).

| Group | Children | What it settles |
| --- | --- | --- |
| `by` | `solo` · `pair` · `human` | **Who does the work.** `solo` an agent end to end · `pair` built by an agent but needs the developer's hands or eyes somewhere · `human` the developer's work, the agent only prepares it |
| `stack` | `frontend` · `backend` · `fullstack` | Where the change lands. Decides nothing about routing; it is how the developer scans a board |

<!-- <<FILL: if the company already has an equivalent label scheme, map it onto `by` here instead of adding new labels. -->

## Step 2 — is it takeable at all

The most useful recommendation is often "not this one".

- **Blocked-by is non-empty** (and any blocker is still open) → don't start it. Name what blocks it and route to that instead.
- **Claimed** (as `TRACKER.md` defines) → another session may be on it right now; confirm before double-working.
- **Not admitted yet** (a backlog state, where the tracker has one) → say so rather than starting it.

**No ticket named, or nothing takeable?** Read the map's **Order** section before computing the frontier ticket by ticket. It is one read instead of a list plus one read per candidate, and it carries the reasoning the dependency graph cannot — sequence, points, and *why there*. The per-ticket frontier query in `TRACKER.md` is the fallback when the Order section is stale.

## Step 3 — the route

| Ticket | Route | Closing move |
| --- | --- | --- |
| map **with open children** | `/wayfinder <map>` — work through it. **One ticket per session** | The map, not a ticket. Done when no open tickets and no fog |
| map **with no open children** (and no fog) | Discovery PR first if `discovery/<map-key>` exists (wayfinder's "When the map is done"), then `/{{PREFIX}}:build <map>` — it reads the closed children's resolution comments into the spec's "Decisions (from map)" section | Merged PR, then the map closed |
| `research` (AFK reading, gated posting) | Fan out — see below. **The one type you may resolve several of in a session** | Findings as a resolution comment, posted after the developer's yes |
| `prototype` (HITL) | `prototype` skill — pick the LOGIC or UI branch from the question. `/{{PREFIX}}:docs` (diagram only) when the artifact to react to is a flow. **Reviewed on a wide screen**: variants side by side at real device width, never stacked | **Attach every page built, losers included**, then record the verdict — which, why, and what it does not settle. Files live in `prototypes/<ticket-key>/` on the `discovery/` branch; a branch alone is not an artifact; see `ticket-shape` |
| `grilling` (HITL) | `grilling` + `domain-modeling`, one question at a time. The default type | Resolution comment |
| `task` (always HITL) | Investigate read-only, write the checklist, the human runs it — see below | What was done, plus any facts later tickets depend on |
| `solo` | Build work an agent takes end to end. Code → `/{{PREFIX}}:build <key>`; a measurement or a config repair is done directly, no PR needed if it produces no diff | Merged PR, or a resolution comment when there is no diff |
| `pair` | Same work, but it needs the developer's hands somewhere — a device, a GUI, a login, or a judgement only a human makes by looking. **Build it anyway**; stop at the part that needs them and say exactly what you need | Same as above, plus the human-verified evidence |
| `human` | The developer's work, not the agent's. Prepare whatever makes it one action for them — the exact commands, the file, the link — and stop | Whatever they report back, recorded on the ticket |
| **No label at all**, no map parent | Route by content. A code change → `/{{PREFIX}}:build <key>`. Anything else → ask the developer what it is before starting (and, if the `by` group exists, which of `solo` / `pair` / `human`) | — |
| Doesn't exist yet | `/{{PREFIX}}:ticket` — drafts it, the developer approves before it is created. The body contract is the `ticket-shape` skill | — |
| Loose idea, too big for one session | `/wayfinder` to chart a map | — |

Resolving any wayfinder ticket is three writes in order — comment, close, then append to the map's **Decisions so far** — all shown together and written only after the developer's yes (wayfinder's Gates). The third is the one that gets forgotten, and a map whose index is stale stops being loadable at low resolution. Exact calls in `TRACKER.md`.

### Read the map's Notes before routing a map child

The Notes block can override the default. Wayfinder is *plan, don't do* unless an effort says otherwise; Notes name skills every session should consult, the standing reviewers, the documents that are the record, and standing preferences. Route against that, not against the label alone.

### Research fan-out

**Check the `record` skill before spending a session on any of these.** It is the directory of what has already been measured, decided or read, and which ticket carries the evidence. A plan can be written around a question whose neighbouring facts were sitting in a resolution comment nobody opened. One read, and it is often "already answered, here is the ticket".

| The question is about | Ask |
| --- | --- |
| What {{PLATFORM}} does — its APIs, payloads, limits, failure modes | `{{PREFIX}}-platform-expert` (tags each claim documented or measured) |
| What this repo's code does in an area | the `{{PREFIX}}-<area>` agent that owns those paths (cites `file:line`) |
| Whether something is on-thesis, in scope, or in the right phase | `{{PREFIX}}-product` |
| Anything outside this machine — third-party docs, APIs, specs | `research` skill, as a background agent |

<!-- <<FILL: replace the `{{PREFIX}}-<area>` row with one row per domain agent you create, each with the paths it owns. -->

### Task tickets

`task` is the one type that *does* rather than decides, and it earns its place by unblocking a decision. Two things fix how it is worked:

- **Every task is HITL.** The agent may investigate read-only, then writes a precise checklist — steps, what counts as done, which facts to record — and the human runs it. Signing up, provisioning access, moving data, registering hooks, pushing, credentials, production, anything touching `~/.claude/settings.json`: never done by the agent alone.
- **Proving something against the running system is not `/{{PREFIX}}:build`.** Run it against the real system, then post ONE comment on the issue with a verdict per acceptance criterion (ACCEPTED / REJECTED / BLOCKED, each with the evidence verbatim), after the developer approves the text. A database read or a synthetic call alone never earns ACCEPTED.

### Where the route ends

```
loose idea → /wayfinder → the way is clear
                            → /{{PREFIX}}:build (feature-dev spec → /{{PREFIX}}:planner → SOUND → spec gate)
```

`/{{PREFIX}}:planner` reviews plans and never writes them; `/{{PREFIX}}:build` runs the planner itself before its spec gate. Neither is a ticket route on its own.

## What kicker hands back

Short, and always these five:

```
{{TRACKER_KEY}}6 · 02 · <ticket title>
  type      task (HITL — terminal work), child of map {{TRACKER_KEY}}5
  takeable  no — already claimed; it blocks {{TRACKER_KEY}}12 and {{TRACKER_KEY}}7
  route     run the steps in the body against the real system, then the evidence comment on {{TRACKER_KEY}}6 (approval first)
  closes    resolution comment + close + one line on {{TRACKER_KEY}}5's Decisions so far (after a yes)
```

Then stop. The developer runs the command.

## The failure this removes

`/{{PREFIX}}:build` gets started on a manual acceptance task — human in the loop, nothing to build — with the label saying so on the ticket since it was created. What made it *look* like build work was everything the label is not: a project, a milestone, an estimate, a due date, an urgent priority, and a title that opens with a number. The developer catches it in one line: "this is not a build ticket, the label says task". Kicker is that line, run before the work instead of after.

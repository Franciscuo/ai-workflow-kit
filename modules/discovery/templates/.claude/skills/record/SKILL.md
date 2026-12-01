---
name: record
description: The directory of everything {{ORG_NAME}} has already measured, decided or read — which of the five stores holds it, and which ticket carries the evidence. Read this before investigating anything, before saying "we never looked at that", and before re-running an experiment. Answers "did we already measure X", "where is the reasoning for Y", "which ticket proved Z". It routes; it does not restate the findings.
---

# The record

Knowledge on this project is spread across five different stores. **This file is the directory.** It does not hold the findings — it holds where they are, so nothing gets re-measured because nobody knew it existed.

**The failure this removes:** a build plan is written asserting a platform has no way to do something. Two agents review it. The answer had never been measured — but the *shape* of the question, and three neighbouring facts that would have reframed it, were already sitting in resolution comments on tickets nobody thought to open. One measurement later the plan changes shape. **Look here first.**

<!-- <<FILL: this file starts as a skeleton. Fill the stores table with this repo's real stores at install. The two "measured" and "decided" tables start EMPTY — do not seed them with guesses. They fill as tickets resolve (see "Keeping this true"). Delete each <<FILL>> comment once its section holds real content. -->

## The five stores, and what each is authoritative for

| Store | Holds | Authoritative for | How to read it |
| --- | --- | --- | --- |
| **The agents** (`{{PREFIX}}-product`, `{{PREFIX}}-platform-expert`, `{{PREFIX}}-<area>`) | Knowledge, distilled | Everything, at low resolution | **Ask them, do not read their files.** They cite their own sources |
| **Tracker documents** <!-- or Confluence / committed docs/ --> | The travelling record | Design, contracts, install, what is already certain | <!-- the read call: list documents, then get one --> |
| **Tracker tickets** (`{{TRACKER_KEY}}*`) | The evidence | *Why* a thing is true — the run, the payload, the verbatim quote | Resolution **comment**, not the body |
| **`.claude/worklog/`** | Session narrative | Traps, gotchas, what to do next, what broke | `INDEX.md` first — one line per topic |
| **`docs/research/`** <!-- or wherever /research writes --> | Primary-source reads | Third-party code and specs read at the source | Grep it. Notes still on an open `discovery/<map-key>` branch are not on {{MAIN_BRANCH}} yet: `git log --all -- docs/research/` |

<!-- <<FILL: confirm each store exists in this repo. If one does not (e.g. the team keeps no tracker documents), keep the row and write "none yet — <where it will go>". Five stores is the concept; the names are this repo's. -->

### The order to search, and it is not negotiable

1. **Ask the right agent.** `{{PREFIX}}-platform-expert` ({{PLATFORM}}), `{{PREFIX}}-product` (scope and thesis), and the `{{PREFIX}}-<area>` agent that owns the paths in question. Code agents cite `file:line`. One question, and you are usually done.
2. **If you need the evidence rather than the claim** — the actual payload, the exact timing, the verbatim quote — go to the ticket named below and read its **resolution comment**. Ticket bodies are the question; comments are the answer.
3. **If you are about to hit a rake** — a tool that behaves oddly, a command that silently does nothing — grep `.claude/worklog/INDEX.md`. That is where the traps live and they are not in the tracker.
4. **Only then** run something new.

**Never treat an agent as final.** They are snapshots and they drift. For anything that becomes code, verify against the official reference or the code itself. That rule is written into `{{PREFIX}}-platform-expert` too.

<!-- <<FILL: list the actual domain agents in step 1, one per area, with the paths each owns. -->

## What is measured, and which ticket proves it

Platform behaviour. Every row has a resolution comment with the run in it.

| The question | Ticket |
| --- | --- |
| <!-- e.g. what the upstream API returns when the session token expires mid-request --> | <!-- {{TRACKER_KEY}}NN --> |

## What is decided, and which ticket holds the reasoning

Product decisions. The reasoning, not just the verdict.

| The question | Ticket |
| --- | --- |
| <!-- e.g. what the list shows while a write has not landed yet --> | <!-- {{TRACKER_KEY}}NN --> |

**Maps are the index of their own children.** Each map carries a **Decisions so far** section — one line per closed ticket, with the reason. **Read the map's Decisions before opening any of its children**; that is what it is for, and it is faster than any search.

<!-- <<FILL: list each wayfinder map here by name and key once one exists. -->

## The documents, by what you would go looking for

- **Platform facts already settled** → <!-- document title -->
- **What the screens look like and why** → <!-- document title, prototype verdicts -->
- **The build now in flight** → `.claude/specs/<branch>.md` (local to the developer's checkout, never in the tracker)
- **Discovery artifacts not merged yet** (`CONTEXT.md`, `docs/adr/`, `docs/research/`, `prototypes/<ticket-key>/`) → the `discovery/<map-key>` branch, until its PR merges
- **Running and installing** → <!-- document title -->

## The traps, and where they are written down

These cost real time and most of them are not in the tracker. All in `.claude/worklog/`.

- **The tracker's own sharp edges** — the ones in `.claude/skills/wayfinder/TRACKER.md` under "Things that will bite".
- <!-- one line per trap found in this repo: the tool, the silent failure, the fix. E.g. "a test flag the runner silently ignores, so a bounded run is actually the whole suite". -->

## Keeping this true

Add a row when a ticket resolves; the ticket's own closing move already includes patching its map. **A row here is a pointer and stays one line** — the moment this file starts restating findings it becomes a sixth store that can disagree with the other five, which is the one thing it exists to prevent.

`/{{PREFIX}}:refresh-agents` keeps the agents true; this file is kept true by hand, at resolution time. If a row points at a ticket whose answer was later overturned, point at the ticket that overturned it.

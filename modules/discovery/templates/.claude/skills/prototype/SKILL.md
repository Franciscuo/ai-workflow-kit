---
name: prototype
description: Build a throwaway prototype to answer a design question. Use when the user wants to sanity-check whether a state model or logic feels right, or explore what a UI should look like.
---

# Prototype

A prototype is **throwaway code that answers a question**. The question decides the shape.

## Pick a branch

Identify which question is being answered — from the user's prompt, the surrounding code, or by asking if the user is around:

- **"Does this logic / state model feel right?"** → [LOGIC.md](LOGIC.md). Build a tiny interactive terminal app that pushes the state machine through cases that are hard to reason about on paper.
- **"What should this look like?"** → [UI.md](UI.md). Generate several radically different UI variations on a single route, switchable via a URL search param and a floating bottom bar.

The two branches produce very different artifacts — getting this wrong wastes the whole prototype. If the question is genuinely ambiguous and the user isn't reachable, default to whichever branch better matches the surrounding code (a backend module → logic; a page or component → UI) and state the assumption at the top of the prototype.

## Rules that apply to both

1. **Throwaway from day one, and clearly marked as such.** The code lives in `prototypes/<ticket-key>/`, with a README stating the question and the one run command. It never changes production code. The only edit allowed outside that folder is the UI branch's mount of the switcher in a host page (see [UI.md](UI.md)), gated to non-production builds and reverted before the discovery PR.
2. **One command to run**, written in the prototype's README — `npx tsx prototypes/<ticket-key>/main.ts`, `python prototypes/<ticket-key>/main.py`, or whatever runs a script in this repo. Never edit `package.json` or the task runner for it. The user must be able to start it without thinking.
3. **No persistence by default.** State lives in memory. Persistence is the thing the prototype is _checking_, not something it should depend on. If the question explicitly involves a database, hit a scratch DB or a local file with a clear "PROTOTYPE — wipe me" name.
4. **Skip the polish.** No tests, no error handling beyond what makes the prototype _runnable_, no abstractions. The point is to learn something fast.
5. **Surface the state.** After every action (logic) or on every variant switch (UI), print or render the full relevant state so the user can see what changed.
6. **Capture it when done.** The prototype is a **primary source**: `prototypes/<ticket-key>/` is committed on the branch `discovery/<map-key>` (or `discovery/<ticket-key>` with no map) at the ticket's resolution STOP, which the `wayfinder` skill owns — never on {{MAIN_BRANCH}}. The resolution comment records the verdict (which, why, what it does not settle) and lists every variant with its path under `prototypes/<ticket-key>/`, plus screenshots where the tracker accepts images. A branch alone is not an artifact: name files and paths. Folding the winner into real code is `/{{PREFIX}}:build`'s job, from the recorded decision — never the prototype's.

---

*Adapted from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT, © 2026 Matt Pocock).*

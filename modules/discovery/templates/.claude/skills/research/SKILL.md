---
name: research
description: Investigate a question against high-trust primary sources and capture the findings as a Markdown file in the repo. Use when the user wants a topic researched, docs or API facts gathered, or reading legwork delegated to a background agent.
---

Spin up a **background agent** to do the research, so you keep working while it reads.

Its job:

1. Investigate the question against **primary sources** — official docs, source code, specs, first-party APIs — not a secondary write-up of them. Follow every claim back to the source that owns it.
2. **Return** the findings as a single Markdown note, citing each claim's source. The background agent does not write files or post anywhere.

The main session then writes the note where the repo already keeps such notes — `docs/research/` unless the repo has its own convention — on the branch `discovery/<map-key>` (or `discovery/<ticket-key>` with no map), and commits it at the ticket's resolution STOP, which the `wayfinder` skill owns. Never commit it on {{MAIN_BRANCH}}.

---

*Adapted from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT, © 2026 Matt Pocock).*

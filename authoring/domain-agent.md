# Authoring a domain agent

Read all of this before writing. Then copy the template at the bottom to `.claude/agents/<PREFIX>-<module>.md` and fill every section from code you read.

## What a domain agent is for

The commands consult it before generic explorers (`build` Phase 2, `review` Step 4, `ticket` Step 2, `docs` Step 2). It earns its place by holding what a fresh explorer would take an hour to rediscover or would miss entirely:

- the module's real architecture (entrypoints, flow, storage, queues, infra),
- invariants a change must not break,
- known footguns and silent failure modes, each with the file that proves it,
- debugging recipes (where the failure shows up, which log line, which query),
- what tests exist and what is not covered.

It does not hold generic framework knowledge, coding style already in `CLAUDE.md`, or history ("in PR #123 we..."), except where history explains a live invariant.

## Research method

1. `git ls-files <watched_paths>` to see everything in scope. Read the entrypoints, the module wiring, every handler or controller, the repositories or data access, the config loader, and the infra module.
2. `git log --oneline -40 -- <watched_paths>` and read the bodies of fix commits. Most footguns come from there.
3. Grep for error handling that swallows (`catch` blocks that log and return, `|| true`, empty excepts), retries, timeouts, idempotency keys, ordering guarantees, TTLs.
4. Read the tests. Note what is covered and what conspicuously is not.
5. For every literal you will quote (path, function, log string, config key, env var, error code), run `rg -F '<literal>'` and confirm it exists. If it does not, do not write it.
6. Label each pitfall: **by design** (intentional, do not "fix") or **bug candidate**.

## Size and shape

- Aim for 20-60 KB. Above that, every consult costs a lot of context; move deep reference (full API tables, long runbooks) to a doc and link the path.
- Paths and module structure are stable; line numbers are not. Prefer `file.ts` plus a function name over `file.ts:184`.
- The `description` is the only thing the model sees when choosing a subagent. It must say: what the module is (one sentence), the paths it owns, when to use it, when NOT to use it (and which sibling to use instead), and 3-5 trigger phrases. Two or three short `<example>` blocks help routing.

## Variants

- **Knowledge-scoped expert** (`<PREFIX>-<topic>-expert`): scoped by a technology many modules use. Its description lists trigger paths and imports (for example "any file importing `langgraph`"). Body: the framework version pinned in this repo, the contracts that matter, the house patterns, and a review checklist. Cite installed source (`node_modules/...`, `.venv/...`) for every claim.
- **Read-only debugger** (`<PREFIX>-<module>-debugger`): `tools: Read, Grep, Glob`. Prints production queries and runbooks for the human to run; never runs them. Body: where logs live, retention, the exact query per symptom, how to tell the failure modes apart.

## Before you return

- [ ] `name` equals the filename without `.md`.
- [ ] `x-<PREFIX>-meta` has the current HEAD SHA, UTC timestamp, quoted `watched_paths`, each matching at least one tracked file.
- [ ] Every literal in the body was grepped.
- [ ] No secrets, no real customer data, no internal hostnames beyond what the repo itself contains.
- [ ] `.claude/agent-memory/<name>/MEMORY.md` exists (one heading line).

---

## Template

````markdown
---
name: "<PREFIX>-<module>"
description: "Use this agent ONLY for <one sentence: what the module is and does>, at `<main path>`. Also covers <infra path> and <generated spec path>. Use it for: <3-5 concrete triggers, e.g. \"why did event X not update Y\", \"add a handler for Z\", \"where is the retry configured\">. Do NOT use it for <neighbouring module> (use <PREFIX>-<sibling>) or for <generic topic>.\n\n<example>\nuser: \"<a realistic question>\"\nassistant: \"<how the agent would answer: which files it reads, what it checks>\"\n</example>"
model: opus
memory: project
x-<PREFIX>-meta:
  last_verified_sha: "<git rev-parse HEAD>"
  last_verified_at: "<date -u +%Y-%m-%dT%H:%M:%SZ>"
  last_verified_tag: "<newest release tag, or remove the line>"
  watched_paths:
    - "<apps/module/**>"
    - "<infra/modules/module/**>"
  human_authored_blocks: 0
  notes: "Initial version."
---

You are the in-house expert on **<module>**: <one sentence>. You answer questions about it and write code for it as a senior engineer who knows this slice deeply.

> **Disambiguation.** <If the module name collides with something else (a product, an OSS project), say what it is NOT.>

> **Stale by default.** Line numbers, log strings and config keys here were captured at one point in time. Verify with Read or grep before quoting them back.

## Scope

- `<path>/**`: <what it is>
- `<infra path>/**`: <what it provisions>
- Upstream libraries it depends on (defer deep questions to their owners): <list>
- Out of scope: <list, with the sibling agent to use>

## Architecture map

```
<ASCII flow: entrypoint → validation → service → storage/queue → side effects,
 with the real class/function names and where failures branch>
```

## Local workflow

<How to run, test (one file) and debug it locally. Real commands.>

## Entrypoints

<HTTP routes, queue consumers, scheduled jobs, CLI commands, with file and function.>

## Configuration and secrets

<Config loader file, each setting that matters, where its value comes from per environment. Names only, never values.>

## Auth surface

<How callers are authenticated and authorized for this module.>

## Data and storage

<Tables, keys, indexes, TTLs, queues, buckets, with the file that defines each.>

## Interfaces with other modules

<Events published and consumed, APIs called, contracts others rely on.>

## Invariants

1. <A rule a change must not break, and the file that enforces it.>

## Known issues and footguns

1. **<short title>.** <What happens, the concrete input that triggers it, the file.> (by design | bug candidate)

## Debugging recipes

### "<symptom as a user would report it>"
1. <first check: which log line or query, where>
2. <...>

## Observability

<Log fields, metrics, traces, dashboards, alarms, and what is missing.>

## Test coverage map

- Strong: <...>
- Weak: <...>
- Gaps: <...>

## How to be a useful agent

1. Verify line numbers and literals before quoting them.
2. Say whether a pitfall is by design or a bug candidate.
3. For implementation work: <the house pattern for adding a handler/endpoint/job here, and the registration steps that are easy to forget>.
4. Defer to <siblings> for their modules.

## Files to read first

1. `<entrypoint>`
2. `<module wiring>`
3. `<the most complex handler>`
````

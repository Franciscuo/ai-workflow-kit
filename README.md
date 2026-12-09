# AI workflow kit

A portable copy of the Claude Code working setup used on a large production monorepo: domain subagents, skills, slash commands, a worklog, and the hooks that tie them together. It is meant to be installed into a new repository by a Claude Code session, following `IMPLEMENT.md`.

- Humans: read this file.
- The Claude doing the install: read `IMPLEMENT.md` and follow it phase by phase.

## What you get

| Piece | Lives in (target repo) | What it does |
| --- | --- | --- |
| Domain agents | `.claude/agents/<prefix>-<module>.md` | One expert per deployable module. Holds the scope, architecture map, invariants and known footguns of that module. Consulted by every command before generic explorers. |
| Knowledge agent (optional) | `.claude/agents/<prefix>-<topic>-expert.md` | Same shape, scoped by a technology instead of a folder (for example a framework). Triggered by paths or imports. |
| Debugger agent (optional) | `.claude/agents/<prefix>-<module>-debugger.md` | Read-only (`tools: Read, Grep, Glob`). Prints production queries for incidents; never runs them. |
| Agent refresher | `.claude/agents/<prefix>-agent-refresher.md` | Meta-agent. Diffs each agent's `watched_paths` from its `last_verified_sha` to HEAD and greps for quoted strings that no longer exist in code. |
| Reuse skill | `.claude/skills/<prefix>-reuse/SKILL.md` | Checked before writing any validation, guard, error type, DTO, date handling, storage or test helper. Lists what the shared libraries already ship. |
| Database skill | `.claude/skills/<prefix>-database/SKILL.md` | Checked before schema changes, migrations or reading production data. |
| `/<prefix>:ticket` | `.claude/commands/<prefix>/ticket.md` | Drafts one issue with evidence from the owning agent, waits for "go", creates it. |
| `/<prefix>:build` | `.claude/commands/<prefix>/build.md` | Ticket to PR: spec gate, implementation, code gate, PR, simplify and review loop. |
| `/<prefix>:review` | `.claude/commands/<prefix>/review.md` | Multi-agent PR review drafted in the developer's voice, posted only after "go". |
| `/<prefix>:docs` | `.claude/commands/<prefix>/docs.md` | Reader-facing docs page and/or flow diagram, published only after "go". |
| `/<prefix>:refresh-agents` | `.claude/commands/<prefix>/refresh-agents.md` | Rebases, runs the refresher's apply steps on every agent and skill, commits. |
| `/total-build` | `.claude/commands/total-build.md` | Chains build, review (find-only), fix loop, diagram and diagram critic. |
| `/worklog` | `.claude/commands/worklog.md` | Saves or recalls the history of one ticket or topic. |
| Worklog | `.claude/worklog/` | One markdown file per ticket or topic plus `INDEX.md`. Personal, never committed. |
| Hooks | `.claude/hooks/*.sh`, wired in `.claude/settings*.json` | Format and lint on edit, force a worklog save after a commit or a new ticket, block unbounded test runs. |
| Agent memory | `.claude/agent-memory/<agent>/MEMORY.md` | Per-agent scratch notes, created by `memory: project`. Personal, never committed. |

## How the pieces connect

```
                         developer
                             │
        ┌────────────┬───────┴──────┬──────────────┬──────────────┐
        ▼            ▼              ▼              ▼              ▼
  /<p>:ticket   /<p>:build     /<p>:review     /<p>:docs     /total-build
        │            │              │              │      (build → review find-only
        │            │              │              │       → fix loop → docs diagram
        │            │              │              │       → diagram critic)
        │            ├─► <p>-reuse skill (first, always)
        ├────────────┼──────────────┼──────────────┤
        │      consult owning <p>-<module> agent (ls .claude/agents/)
        │      + <p>-<topic>-expert when its paths/imports are touched
        │            │              │              │
        ▼            ▼              ▼              ▼
   tracker issue   spec in        one GitHub      docs page /
   (after "go")    .claude/specs  review          diagram
        │          → PR           (after "go")    (after "go")
        │            │
        │            └─► "watched paths touched → run /<p>:refresh-agents"
        │                          │
        │                          ▼
        │            <p>-agent-refresher rules applied to every
        │            agent + <p>-* skill, x-<p>-meta bumped, commit
        │
        ▼
  hooks: PostToolUse(create issue) → .pending-save
         UserPromptSubmit          → .last-head.<worktree> + nudges
         Stop                      → block until worklog saved
                                     (.claude/hooks/worklog-saved.sh clears)
        │
        ▼
  .claude/worklog/<topic>.md + INDEX.md  ◄── read by ticket / docs / build
                                              as prior evidence
  ~/.claude/projects/<repo>/memory/       ◄── durable facts, loaded every session
```

Three rules make it one system rather than a folder of prompts:

1. Commands never hardcode the agent list. They run `ls .claude/agents/` and pick the owner, so a new agent is used the day it is added.
2. Every agent and `<prefix>-*` skill carries an `x-<prefix>-meta` block (`last_verified_sha`, `watched_paths`). The build command flags when a change touches watched paths; the refresh command updates them. Agents that are never refreshed rot, and a rotten agent gives confident wrong answers.
3. Every outward action (issue, PR, review, docs page) stops at a human gate. Hooks, not the model, enforce the worklog save.

## Discovery module (optional, before building)

The base kit builds things. The discovery module (`DISCOVERY.md`, `modules/discovery/`) decides **what** to build first. It contains:

- `wayfinder`: a map of decision tickets in the tracker, one resolved per session. It is started by hand, and every tracker write waits for a yes.
- `kicker`: routes a ticket by its label.
- `ticket-shape`: how every ticket body is written.
- `record`: where already-decided and already-measured facts live.
- Skills adapted from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT, see `THIRD_PARTY_NOTICES.md`): `grilling`, `domain-modeling`, `research`, `prototype` (a logic TUI, or UI variants behind `?variant=`, kept in `prototypes/<ticket>/`) and `claude-handoff`.
- Two advisory agents, `<prefix>-product` and `<prefix>-platform-expert`.
- `/<prefix>:planner`: the two agents cross-examine medium and large specs before `/<prefix>:build`'s spec gate.

Discovery files (glossary, ADRs, research notes, prototypes) go on a `discovery/<map>` branch and reach main through one reviewed PR. Install the module after the base kit with the prompt at the top of `DISCOVERY.md`.

## Telegram module (optional, per Mac)

`TELEGRAM.md` and `modules/telegram/` let you drive Claude Code sessions from a phone: grill and approve by voice or text, get a ping when a turn ends, ask `status` at any time. Speech-to-text and text-to-speech run locally. It installs once per Mac into `~/.claude`, not into a repo, and **each Mac gets its own bot**, because a bot token can be read by only one poller. Install it with the prompt at the top of `TELEGRAM.md`.

## Install

Open Claude Code in the target repo and paste the prompt from the top of `IMPLEMENT.md`. Nothing else is manual: Claude fills `kit.env` from the repo, asks one question (where the tooling should live), stops for approval at a few gates, and finishes with `verify.py` reporting `0 errors`.

## Requirements

- Claude Code with these plugins: `feature-dev` and `code-review` (official marketplace). `simplify` is built in.
- `git`, `gh` (authenticated), `jq`, `python3`.
- An MCP server for the issue tracker (Jira via the Atlassian MCP, Linear MCP) or `gh` for GitHub Issues.
- An MCP server for docs (Confluence, Notion) or plain markdown in the repo.

## What was deliberately left out

- The phone notifier (Telegram) that the original `/total-build` used. It is personal infrastructure with a bot token. `/total-build` here keeps the hook contract (sentinel and gate files) so a notifier can be plugged in, and works fine without one.
- Anything specific to the original company: product names, regulated data types, cloud accounts.

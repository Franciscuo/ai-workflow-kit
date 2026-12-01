# CLAUDE.md

Guidance for Claude Code in this repository. Team-shared and committed. Personal preferences go in `CLAUDE.local.md`.

## Repository overview

<<FILL: what the product is in 2-3 sentences, the repo layout (apps, libraries, infra), languages and frameworks, and the build tool.>>

## Prerequisites and setup

<<FILL: runtime versions, package registry auth, local services (docker compose), env files. Real commands.>>

## Common commands

<<FILL: a table of real commands: serve one app, build, lint one project, test one file (bounded), regenerate clients/SDKs, run migrations. Copy them from package.json / Makefile / CI, do not invent.>>

## Architecture

<<FILL: the big picture as it is: deployable units, how they talk (HTTP, queues, events), shared libraries and their import aliases, auth model, data stores, external integrations (a table: system, purpose, where it binds in code).>>

## Conventions enforced by tooling

<<FILL: what lint/format/commit-lint actually enforce: banned imports and their replacements, naming rules, module boundaries, commit message format, branch naming.>>

## Domain glossary

<<FILL: in-code terms with a specific meaning here. Only terms a newcomer would misread.>>

## Deployment

<<FILL: how a merge reaches each environment, which steps are manual, how releases are tagged.>>

## AI tooling (Claude Code)

This repo ships Claude Code configuration under `.claude/`:

- **Domain agents** (`.claude/agents/{{PREFIX}}-*.md`): one expert per module, holding its invariants and footguns. Consult the owning agent before changing a module. List them with `ls .claude/agents/`.
- **`{{PREFIX}}-agent-refresher`**: keeps the agents in sync with the code. Each agent's `x-{{PREFIX}}-meta` block records the commit it was verified against and the paths it watches.
- **Skills**: `{{PREFIX}}-reuse` (check before writing any validation, guard, error, DTO, date, storage or test helper) and `{{PREFIX}}-database` (check before schema or migration work).
- **Commands**: `/{{PREFIX}}:ticket`, `/{{PREFIX}}:build`, `/{{PREFIX}}:review`, `/{{PREFIX}}:docs`, `/{{PREFIX}}:refresh-agents`, `/total-build`. Each stops for human approval before creating, pushing or publishing anything.
- **Hooks** (`.claude/settings.json`): format and lint each edited file; block unbounded test runs.
- After a large merge that touches an agent's watched paths, run `/{{PREFIX}}:refresh-agents` and open a PR with the result.

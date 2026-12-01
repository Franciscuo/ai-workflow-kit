# Authoring the skills

The scaffold copies two skeletons: `.claude/skills/<PREFIX>-reuse/SKILL.md` and `.claude/skills/<PREFIX>-database/SKILL.md`. Replace every `<<FILL: ...>>` with facts from this repo.

## How skills differ from agents

- A skill is loaded into the **current** conversation when its `description` matches the task. It is a checklist or reference the main session follows.
- An agent runs in its **own** context and returns an answer. It is a consultant.
- Use a skill for "do this check before writing X"; use an agent for "know everything about module Y".

The `description` decides when a skill fires. Start it with "Use BEFORE ..." and list the concrete actions that should trigger it.

## `<PREFIX>-reuse`: how to research it

1. Find the shared libraries: workspace path aliases (`tsconfig.base.json` paths, `pyproject` packages, Go modules), and folders named `common`, `shared`, `core`, `utils`, `lib`.
2. Read each barrel or public export file.
3. For each export that is cross-cutting (validation, auth, errors, HTTP response helpers, query parsing, dates, storage, logging, test setup, request context), count importers: `rg -l "<ExportName>" apps/ src/ | wc -l`. Keep the ones with real use.
4. For each row, pick one real caller to copy, and note the import path exactly as callers write it.
5. Look for traps: `git log --oneline -60 -- <shared lib paths>` and read fix commits; look for helpers with surprising argument order or defaults.
6. Set `watched_paths` to the shared libraries' source folders, so the refresher notices when the inventory goes stale.

## `<PREFIX>-database`: how to research it

1. Schema source of truth and ORM: the schema file or model folder.
2. Migrations: the folder, the generate command (in `package.json`, `Makefile`, or docs), and the apply path per environment. Read the CI/CD workflows to find out whether deploys apply migrations. Do not assume.
3. Read the last 10 migrations for patterns (raw SQL for indexes, backfills).
4. Read-only access to shared environments: look in docs, runbooks, scripts. If you cannot find an approved path, write "No documented read-only path; ask the team" instead of inventing one.
5. Invariants: compare the schema to migration SQL (indexes only in SQL), look for missing foreign keys, JSON columns, soft deletes.

If the repo has no database, delete the skill folder and remove the `<PREFIX>-database` line from `.claude/commands/<PREFIX>/build.md`.

## Adding more skills later

Good candidates are short checklists that must run before a class of change: "before adding a feature flag", "before changing infra permissions", "before adding a queue consumer". Name them `<PREFIX>-<topic>`, add the `metadata.x-<PREFIX>-meta` block, and the refresh command will maintain them automatically.

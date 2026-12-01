# {{ORG_NAME}}: my personal notes

Personal and gitignored. Team guidance is in `CLAUDE.md`; do not put my preferences there.

## Before you write code here

Invoke the **`{{PREFIX}}-reuse`** skill first. The shared libraries already ship pipes, guards, decorators, error helpers and test helpers; the recurring failure is building a second one because nobody looked.

If a `{{PREFIX}}-*` agent owns the module you are touching (`ls .claude/agents/`), consult it before the generic explorers. It holds the invariants and footguns.

## Commits and PRs

- No `Co-Authored-By` AI trailer.
- Comments say what the code does, not why. No decisions, tradeoffs, ticket refs or names. Two lines max, only when not obvious.
- PR descriptions follow the sections in `/{{PREFIX}}:build`. Short sections, evidence not adjectives, no hard-wrapped lines.
- Never merge a PR. Getting it mergeable is the end of the job.

## Investigating

- For a recurring error, find the root cause. Do not reach for a retry or backoff first.
- Do not propose new scheduled jobs or infra just to power a dashboard.

## Resource limits

- Never run the whole test suite, a repo-wide build, or repo-wide lint unless I ask.
- One test file at a time: `{{TEST_ONE_FILE_CMD}}`. The output must end with `{{TEST_ONE_FILE_PROOF}}`; if it shows more, the filter did not apply.
- One heavy process at a time. No parallel test or build runs.
- The `test-guard.sh` hook blocks the known-bad command shapes.

## Worklog

`.claude/worklog/` holds one markdown file per ticket or topic, plus `INDEX.md`. Personal, never committed.

- When the conversation switches to a new ticket or topic, save the outgoing one first (`/worklog save`).
- After a commit, a push, a PR or a created ticket, save before ending the turn. The Stop hook enforces this; after saving (or for work not worth an entry) run `.claude/hooks/worklog-saved.sh`.
- Write what a future session can act on: findings, decisions, file paths, commands, PR and ticket refs, open items. Not a play-by-play.
- To recall past work ("what did we do on ENG-55", "around March 10"), search `INDEX.md` and the worklog first, then the raw transcripts under `~/.claude/projects/`.

## Memory

- Auto-memory holds durable facts (true beyond one ticket), one fact per file. The worklog holds per-ticket history.
- Keep each `MEMORY.md` index line under ~150 characters. The index is truncated past ~24 KB and the cut lines are silently lost.

## Things that bite in this repo

(Empty at install. Add one line per footgun as you meet it; move each to a domain agent or skill once confirmed.)

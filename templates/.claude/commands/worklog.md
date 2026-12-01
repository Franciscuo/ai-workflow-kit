---
description: Save the current conversation topic to the worklog, or recall a past one (by ticket, topic, or date)
argument-hint: "[save | <ticket key> | <topic words> | <date or date range>]"
---

The worklog lives at `.claude/worklog/` in the main checkout (not in a worktree). It holds one markdown file per ticket or topic, plus `INDEX.md` with one line per file. It is personal and never committed.

Argument given: "$ARGUMENTS"

## Save (argument empty or `save`)

1. Identify the ticket or topic of this conversation. Ask only if it is genuinely ambiguous.
2. Look it up in `INDEX.md`. If a file exists, append a `## <today YYYY-MM-DD>` section. Otherwise create `<ticket-key-lowercase or short-slug>.md` from the template below.
3. Write what a future session needs to continue without this conversation: what was asked, what was found and decided (root causes, file paths, commands, PR and commit refs, ticket keys), and what is still open. Not a play-by-play.
4. Update the file's `last:` and `status:` and its `INDEX.md` line (newest first).
5. Put durable facts (true beyond this ticket) in auto-memory instead, one fact per memory file.
6. Run `.claude/hooks/worklog-saved.sh`.

Topic file template:

```markdown
---
ticket: <KEY or ->
topic: <one line>
started: <YYYY-MM-DD>
last: <YYYY-MM-DD>
status: <open | in-progress | pr-open | blocked | done>
---

## <YYYY-MM-DD>

- **Asked:** <one line>
- **Found:** <facts with file paths and evidence>
- **Decided:** <decision and the reason in one line>
- **Done:** <commits, PRs, tickets, commands run>
- **Open:** <what is left, who owns it>
```

## Recall (argument names a ticket, topic or date)

1. Search `INDEX.md`, then grep the files under `.claude/worklog/`, matching the ticket key, topic words, or the dates in frontmatter and `##` headings.
2. If nothing matches, grep the raw session transcripts under `~/.claude/projects/<this repo's absolute path with every / replaced by ->/*.jsonl`. They are deleted after about 30 days.
3. Summarize what was done and what is open, and offer to continue it.

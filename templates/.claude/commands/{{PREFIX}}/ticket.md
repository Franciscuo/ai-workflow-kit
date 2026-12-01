---
description: "Draft one issue (feature, bug, or support) with evidence from the owning {{PREFIX}}-* domain agent, STOP for developer approval, then create it in {{TRACKER}}. Nothing is created without an explicit 'go'."
argument-hint: "<free-text description of the feature, bug, or problem>"
# Creates issues in a shared tracker. Only a human starts this.
disable-model-invocation: true
---

You are running the `/{{PREFIX}}:ticket` workflow for a developer.

Their input is: `$ARGUMENTS`

If `$ARGUMENTS` is empty, stop and print:

```
Usage: /{{PREFIX}}:ticket <free-text description of the feature, bug, or problem>

Projects: {{TRACKER_PROJECTS}}

The ticket is drafted here first. Nothing is created until you approve.
```

One strict human gate: **nothing is created in the tracker until the developer approves the draft.** "go" / "approved" / "create it" means create; anything else means iterate or cancel.

---

## Step 1: Classify

Infer three things. All three appear in the draft header and the developer can override any of them.

- **Module:** which module owns this. Derive candidates from `ls .claude/agents/` plus the frontend apps; never trust a hardcoded list. Cross-cutting or unknown is a valid answer.
- **Project:** one of {{TRACKER_PROJECTS}}. If ambiguous, pick the likelier one and flag the call.
- **Type:** Bug (broken behavior, wrong data, error in logs), Story (new capability or user-visible change), Task (chore, cleanup, config, ops, support follow-up). Check the type exists in that project before drafting; fall back to Task and say so.

## Step 2: Gather evidence (timeboxed)

- **Domain agent:** if a `{{PREFIX}}-<module>` agent owns the module, consult it with the `Agent` tool. Ask for what the ticket needs: the exact endpoints, files and log lines involved, the invariants a fix must respect, known footguns, and for bugs where the failure shows up. Skip it for vague or cross-cutting tickets.
- **Repo:** two or three greps for the concrete artifacts the description mentions (paths, error codes, log strings, routes).
- **Worklog:** check `.claude/worklog/INDEX.md`. If a past session investigated this, reuse its findings.

If the evidence is not at hand, write the ticket with what is known and put the open question in the body. This command drafts tickets; it does not investigate.

## Step 3: Duplicate check

One search across the projects for open issues with 2-3 key terms. Show near-matches (key, summary, status) under "Possibly related". A match does not block the draft; the developer decides.

## Step 4: Draft

**Summary:** one concrete line. "Webhook handler drops OrderUpdated events as unknown_event_type" beats "Investigate event handling issue".

**Description:** the ticket must stand on its own. If the real spec lives in a parent or sibling issue, read it and inline what this ticket needs. Other keys appear only as pointers to out-of-scope work, never as required reading.

**If `.claude/skills/ticket-shape/SKILL.md` exists** (discovery module), it is the single source for the body: write the shape it names for this type (Bug, Story or Task) and skip the four sections below.

Otherwise, exactly four sections, in this order:

1. **Context:** where in the system this lives and why it matters. 2-4 sentences with real service, table and endpoint names.
2. **Problem** (bug, support) or **Goal** (feature): the input, the wrong outcome, the log line, the count. Not "sometimes fails".
3. **A section titled for what the implementer needs:** `Backend endpoint` (method, path, shapes, auth) for a frontend ticket; `Evidence` or `How to reproduce` for a bug; `Affected data` (table, counts, the query) for a data issue; `Where it goes` (module, files, patterns to copy) for a backend feature; `Impact` for support.
4. **Acceptance criteria:** observable behavior a tester can check on a running system. Never process steps ("PR merged", "deployed", "tests pass"). Frame each as an outcome. Ban "works correctly", "is robust", "handles edge cases".

Style: plain words, evidence not adjectives, under ~250 words unless evidence needs more. Banned: leverage, robust, comprehensive, ensure, seamless, crucial, delve. No emoji, no AI attribution. **Never include {{SENSITIVE_DATA}}**; say "3 affected accounts" or use a placeholder.

## Step 5: Approval gate (STOP)

Present the header (project, type, module, close calls), the full draft, and possibly-related issues.

```
**What you can do:**
- Reply 'go' (or 'approved' / 'create it') → I'll create the ticket
- Reply 'edit <section>: <what to change>' → I'll redraft and re-present
- Reply 'switch to <project>' or 'make it a Bug/Story/Task' → reclassify
- Reply 'cancel' → nothing is created
```

Never create without an unambiguous yes.

## Step 6: Create (only on approval)

Keep only the row for `{{TRACKER}}`:

| Tracker | How |
| --- | --- |
| jira | Atlassian MCP `createJiraIssue` (resolve `cloudId` with `getAccessibleAtlassianResources` if needed). Site `{{TRACKER_SITE}}`. |
| linear | Linear MCP create/save issue tool in the chosen team. |
| github | `gh issue create --repo {{REPO_SLUG}} --title ... --body-file <scratch file>` |

Create ONE issue with the approved project, type, summary and description, using the four section titles as headings. Do not set assignee, sprint, epic or priority unless asked. If the tool says "not authenticated", tell the developer to run `/mcp` and stop.

## Step 7: Report

Print the key and URL plus project and type. Follow-up edits go to the same issue, never a second one. (The worklog hook will ask for a save before the turn ends.)

---

## Guard rails

- Nothing is created, and nothing is commented on existing issues, before the Step 5 approval.
- One run creates one ticket. If the input holds several problems, say so at the gate.
- Acceptance criteria are product behavior, never process.
- {{SENSITIVE_DATA}} never appear in any field.
- No bot attribution. The developer owns these words.
- Never edit or delete issues other than the one this run created.

## What this command is NOT

- Not an investigation tool. Investigate as normal work first, then run it.
- Not `/{{PREFIX}}:build`. Building is a separate step the developer starts.

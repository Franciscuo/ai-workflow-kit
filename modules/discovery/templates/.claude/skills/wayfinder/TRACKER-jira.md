# Wayfinding operations on Jira

<!-- <<FILL: scaffold.py installs only this file, renamed TRACKER.md, when TRACKER=jira. Every other file in the kit cites TRACKER.md, never this filename.

This adapter was DESIGNED from the Linear one, not measured on a live Jira. Every block marked "verify" below has to be run once against the real instance before the first map is charted, and the result written into this file (with the date). Use throwaway issues in a sandbox project if one exists (ask the developer); otherwise ask before touching the real project. Do not chart a map on unverified calls: a wrong claim here makes every ticket look takeable or invisible. -->

How this repo expresses a map, its tickets, blocking, and the frontier on Jira. **Every write below happens only after the developer's yes** (wayfinder's Gates), except the claim of the ticket the session started on. The tools are the Atlassian MCP's (`getJiraIssue`, `searchJiraIssuesUsingJql`, `createJiraIssue`, `editJiraIssue`, `transitionJiraIssue`, `addOrEditJiraIssueComment`, and `discover` / `executeRead` / `executeWrite` for operations without a primary tool, such as issue links).

**Project:** `{{TRACKER_TEAM}}` (issue keys look like `{{TRACKER_KEY}}12`). **cloudId:** resolve once per session with `getAccessibleAtlassianResources` and pass it as a top-level argument on every call.

## The contract, mapped

| Wayfinder concept | Linear | Jira |
| --- | --- | --- |
| Map | issue + `wayfinder-map` label | issue + `wayfinder-map` label (Epic, Story or Task — see below) |
| Ticket | child issue (`parentId`) | child issue via the `parent` field, or a Sub-task — depends on the project type |
| Type | `wayfinder-<type>` label | `wayfinder-<type>` label (Jira labels cannot hold spaces; avoid the colon) |
| Blocking | native `blockedBy` | the **"Blocks"** issue link type |
| **Claim** | status → `In Progress` | transition → `In Progress` |
| **Unclaimed** | status `Todo` | status `To Do` (or the project's first open status) |
| Frontier | list + `get_issue(includeRelations)` per candidate | JQL + read `issuelinks` per candidate |
| Resolution | comment, then `Done`, then patch the map | comment, then transition to `Done`, then edit the map description |
| Out of scope | `Canceled` | a `Won't Do` / `Cancelled` resolution if the workflow has one; else `Done` + label `wayfinder-out-of-scope` |

## How this instance is set up

<!-- <<FILL: measure and fill every row. Use the Jira UI or a read through the MCP; write the date. -->

| | |
| --- | --- |
| **Project type** | <team-managed or company-managed> — decides how children attach (below) |
| **Issue types** | <e.g. Epic · Story · Task · Bug · Sub-task> — is there a **Sub-task** type at all? Some projects have none |
| **Statuses / transitions** | <the workflow, with the transition NAMES or ids from `To Do` → `In Progress` → `Done`> |
| **Required fields on transition** | <e.g. Story Points required before moving to In Progress or Done> — a transition that needs a field fails until the field is set |
| **Assignee** | <does assignee carry a signal here? If everything is assigned from creation, status is the claim> |

## One-time setup

Jira labels are created by first use — there is no "create label" step, so the first map or ticket write creates them. **Show the developer these names and ask before that first write**, then never vary them:

| Label | Meaning |
| --- | --- |
| `wayfinder-map` | The map itself. One per effort |
| `wayfinder-research` | A fact a decision waits on |
| `wayfinder-prototype` | HITL — build something rough to react to |
| `wayfinder-grilling` | HITL — conversation. The default |
| `wayfinder-task` | HITL — manual work that unblocks a decision |
| `wayfinder-out-of-scope` | Only if the workflow has no cancel resolution (see Out of scope) |

Optional label groups the `kicker` skill can use (`by-solo` · `by-pair` · `by-human`; `stack-*`) are not part of setup; use them only if the developer asks.

<!-- <<FILL: verify with searchJiraIssuesUsingJql `project = {{TRACKER_TEAM}} AND labels = wayfinder-map` that a label typo does not silently create an extra label. A misspelt label is a new label in Jira, with no error. -->

## The map

**Which issue type holds the map.** It needs children. In a team-managed project any standard issue can be a parent of Sub-tasks, and Epics parent standard issues through the `parent` field. In a company-managed project, Epics parent standard issues; standard issues parent only Sub-tasks.

<!-- <<FILL: verify and pick ONE of:
  (a) map = Epic, tickets = Stories/Tasks with `parent` = the Epic. Works when Sub-task is missing. Cost: the Epic also collects build work if anyone parents build tickets to it — keep build tickets OFF the map Epic (see "Things that will bite").
  (b) map = Story/Task, tickets = Sub-tasks. Works only when the project has a Sub-task type.
Write the choice here and delete the other. -->

**Create:**
```
createJiraIssue({ cloudId, projectKey: "{{TRACKER_TEAM}}", issueTypeName: "<Epic|Task>",
                  summary: "<destination, as a name>",
                  description: "<the map body, markdown>",
                  additional_fields: { labels: ["wayfinder-map"] } })
```

<!-- <<FILL: verify how the MCP takes labels on create (top-level vs additional_fields) and whether description is accepted as markdown or must be ADF. Write the working shape here. -->

**Load:**
```
getJiraIssue({ cloudId, issueIdOrKey: "{{TRACKER_KEY}}12", fields: ["summary","description","labels","status"] })
```
Read the description. Do **not** fetch every child body at load time — the map is an index.

**Update Decisions-so-far / the fog:** `editJiraIssue({ cloudId, issueIdOrKey, fields: { description } })` with the **full** new body. Jira has no patch: read the description immediately before writing it, insert the line, write it back, and re-read. Two sessions editing the same map at once can lose a line — say so when running tickets in parallel.

## Tickets

**Create** as a child of the map:
```
createJiraIssue({ cloudId, projectKey: "{{TRACKER_TEAM}}", issueTypeName: "<Story|Task|Sub-task>",
                  summary: "<the question, as a name>",
                  description: "## Question\n\n<the decision this resolves>",
                  parent: "{{TRACKER_KEY}}12",
                  additional_fields: { labels: ["wayfinder-grilling"] } })
```

<!-- <<FILL: verify the parent parameter name and that the child shows under the map in the Jira UI. -->

**Wire blocking** in a second pass, once the keys exist. Use the native **Blocks** link so the dependency shows on both issues in the UI. There is usually no primary tool for links: find it with `discover` ("create issue link") and run it with `executeWrite`.

```
discover({ query: "create a Jira issue link between two issues" })
executeWrite({ name: "<the operation discover returned>", cloudId,
               inputs: { type: "Blocks", inwardIssue: "{{TRACKER_KEY}}15", outwardIssue: "{{TRACKER_KEY}}13" } })
```

<!-- <<FILL: verify the DIRECTION once. In Jira's "Blocks" type, outward = "blocks", inward = "is blocked by". Create one link between two throwaway issues, read both with getJiraIssue fields ["issuelinks"], and write here which side ends up "is blocked by". Getting this backwards inverts the whole frontier. -->

**Claim**, before any work:
```
transitionJiraIssue({ cloudId, issueIdOrKey: "{{TRACKER_KEY}}15", transition: { id: "<In Progress transition id>" } })
```

<!-- <<FILL: verify the transition id (list available transitions for an issue first) and whether it requires a field such as Story Points. If it does, set the field with editJiraIssue BEFORE transitioning, or the claim fails. -->

> **Status is the claim, not the assignee.** On a team where every ticket is assigned at creation, assignee carries no signal. `To Do` is unclaimed, `In Progress` is claimed. It still guards the case this exists for: several Claude Code sessions running at once.

## The frontier

Open, unblocked, unclaimed children. JQL gives open and unclaimed in one call:

```
searchJiraIssuesUsingJql({ cloudId,
  jql: "parent = {{TRACKER_KEY}}12 AND statusCategory = \"To Do\" ORDER BY rank",
  fields: ["summary","labels","status","issuelinks"] })
```

Unblocked needs the links. For each candidate, read `issuelinks` and keep it only if every **"is blocked by"** issue has `statusCategory = Done`.

<!-- <<FILL: verify that issuelinks comes back on the search result with the linked issue's status. If it does not, fall back to one getJiraIssue per candidate with fields ["issuelinks"]. Also verify whether the instance supports `issue in linkedIssues(...)` or a plugin JQL function for blockers; if it does, write the one-query frontier here. -->

**The trap carried over from Linear:** if a read does not ask for `issuelinks`, the key is absent and every ticket looks unblocked. Absent is not empty. Ask for the field every time, and treat a missing `issuelinks` key as a bug in the call.

Keep the map's Order section accurate anyway: it records *why* the sequence is what it is, which the link graph does not.

## Resolving

Three writes, in this order, after the developer's yes:

```
addOrEditJiraIssueComment({ cloudId, issueIdOrKey: "{{TRACKER_KEY}}15", body: "<the answer, in full>" })
transitionJiraIssue({ cloudId, issueIdOrKey: "{{TRACKER_KEY}}15", transition: { id: "<Done transition id>" } })
editJiraIssue({ cloudId, issueIdOrKey: "{{TRACKER_KEY}}12", fields: { description: "<map body with one new line under Decisions so far>" } })
```

The answer goes in a **comment**, never in the description — the description is the question, and it has to stay readable as the question after the ticket closes.

## Out of scope

After the developer's yes, close the ticket with the workflow's cancel resolution (`Won't Do`, `Cancelled`) so it is distinct from a decision that was made. If the workflow has no such resolution, transition to `Done` and add the label `wayfinder-out-of-scope`. Then add one line to the map's **Out of scope** section with the gist, the reason, and a link.

## Assets and documents

A prototype page, a research note, a diagram: it lives on the `discovery/` branch (prototypes in `prototypes/<ticket-key>/`); link it by path and branch, and attach screenshots where useful. **A local path in a description is a defect** — `/proto/x.html`, `localhost:3000`, anything under `.claude/worktrees/` resolves for nobody else.

<!-- <<FILL: ask the developer where long-lived prose lives here — Confluence, committed `docs/`, or the issue itself — and write the rule in one paragraph. If Confluence: a page per document, linked from the issue as a remote link, and the page is authoritative from the moment it exists. -->

## Things that will bite

- **A misspelt label is a new label**, with no error. Copy the names from One-time setup; never type them from memory.
- **Build tickets are NOT children of the map.** If they were, the frontier JQL would return build work — and the frontier answers *what should I decide next*, not *what should I do next*.
- **Keep the map out of sprints.** It stays open for the whole effort; a map in a sprint drags through every burndown as permanently incomplete.
- **`labels` on edit replaces the whole set** unless the MCP offers an add operation. Read the labels first, write the full set back.
- **Transitions can need fields.** A `transitionJiraIssue` that fails with a field error needs `editJiraIssue` first (often Story Points), then the transition again.
- **No description patch.** Every map update is read–modify–write of the whole body; concurrent sessions can drop a line.
- **Description format.** Jira Cloud stores rich text (ADF). Markdown sent through the MCP may be converted; tables and code blocks may not survive the round trip. Read back after the first write and note what changed.
- **A rejected tool call can still have taken effect.** After declining a create at the permission prompt, search before retrying.
- **Custom field ids differ per site.** Never hardcode `customfield_*` from another instance; resolve them here and write them in the setup table.
- **Nothing deletes an issue through the MCP by default.** A throwaway ends with the cancel resolution, not deleted.

<!-- <<FILL: add every trap you hit while verifying the blocks above. Delete this comment when the file has no unverified blocks left. -->

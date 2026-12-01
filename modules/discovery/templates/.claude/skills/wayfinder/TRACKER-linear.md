# Wayfinding operations on Linear

<!-- <<FILL: scaffold.py installs only this file, renamed TRACKER.md, when TRACKER=linear. Every other file in the kit cites TRACKER.md, never this filename.
Before the first map, MEASURE only the operations below, once: label list/create, map create, child create, blocking wire, read with includeRelations, claim, comment, close. Use a throwaway issue in a sandbox team if one exists (ask the developer); otherwise ask before touching the real team. Linear cannot delete issues through the MCP, so the throwaway ends as Canceled. Never set a milestone on it (a milestone can be set but never unset through the MCP). Write what you measured and the date in "Measured on this workspace", then delete this comment. -->

How this repo expresses a map, its tickets, blocking, and the frontier. Every tool below is `mcp__linear__*`. **Every write below happens only after the developer's yes** (wayfinder's Gates), except the claim of the ticket the session started on.

**Team:** `{{TRACKER_TEAM}}`. Resolve it with `list_teams` rather than hardcoding an id.

## The contract, mapped

| Wayfinder concept | Linear |
| --- | --- |
| Map | issue + `wayfinder-map` label |
| Ticket | child issue (`parentId` = the map) + one `wayfinder-<type>` label |
| Blocking | native `blockedBy` / `blocks` relations |
| **Claim** | status → `In Progress` |
| **Unclaimed** | status `Todo` |
| Resolution | comment, then status `Done`, then patch the map |
| Out of scope | status `Canceled`, plus one line in the map's "Out of scope" |

Status names are per-team: resolve them with `list_issue_statuses({ team: "{{TRACKER_TEAM}}" })` and replace `Todo` / `In Progress` / `Done` / `Canceled` above if this team names them differently.

## Measured on this workspace

<!-- <<FILL: one row per operation measured at install, with the date. Where the UI and the MCP disagree, the MCP is the one that runs. -->

| Operation | Result | Date |
| --- | --- | --- |

## One-time setup

The labels do not exist by default. **List first** with `list_issue_labels({ team: "{{TRACKER_TEAM}}" })` (creating a duplicate name fails), **show the developer the names you are about to create and ask**, then create each with `create_issue_label` on the `{{TRACKER_TEAM}}` team:

| Label | Colour | Meaning |
| --- | --- | --- |
| `wayfinder-map` | `#8b5cf6` | The map itself. There is one per effort |
| `wayfinder-research` | `#06b6d4` | A fact a decision waits on |
| `wayfinder-prototype` | `#f59e0b` | HITL — build something rough to react to |
| `wayfinder-grilling` | `#22c55e` | HITL — conversation. The default |
| `wayfinder-task` | `#8a8a94` | HITL — manual work that unblocks a decision |

Optional label groups the `kicker` skill can use (`by`: solo / pair / human; `stack`) are not part of setup; create them only if the developer asks.

**Linear cannot delete a label through the MCP.** A label created by mistake stays until someone removes it in the UI. Decide the names before creating.

## The map

**Create:**
```
save_issue({ team: "{{TRACKER_TEAM}}", title: "<destination, as a name>",
             description: "<the map body>", labels: ["wayfinder-map"] })
```
Do **not** pass `id` — passing one updates an existing issue instead of creating a new one, silently.

**Load:**
```
get_issue({ id: "{{TRACKER_KEY}}12" })          // the low-res view: description only
```
Read the description. Do **not** fetch every child body at load time — that is the whole point of the map being an index.

**Update Decisions-so-far / the fog:** prefer `save_issue({ id, patch: [...] })` when appending one line — it will not clobber a concurrent session's edit. `save_issue({ id, description })` replaces the whole body.

## Tickets

**Create** as a child of the map:
```
save_issue({ team: "{{TRACKER_TEAM}}", parentId: "{{TRACKER_KEY}}12",
             title: "<the question, as a name>",
             description: "## Question\n\n<the decision this resolves>",
             labels: ["wayfinder-grilling"] })
```

**Build tickets are NOT children of the map.** If they were, the frontier query would return build work, and the frontier answers *what should I decide next*, not *what should I do next*.

**Wire blocking** in a second pass, once the ids exist. Linear has native dependencies, so use them — the frontier then renders in Linear's own UI without opening the map:
```
save_issue({ id: "{{TRACKER_KEY}}15", blockedBy: ["{{TRACKER_KEY}}13", "{{TRACKER_KEY}}14"] })
```
`blockedBy` and `blocks` are **append-only** — they never remove existing relations. To remove one, use `removeBlockedBy` / `removeBlocks`.

**Claim**, before any work:
```
save_issue({ id: "{{TRACKER_KEY}}15", state: "In Progress" })
```

> **Status is the claim, not the assignee.** The original skill claims by assignee. On a team where every ticket is assigned the moment it is created, assignee carries no information. `Todo` is unclaimed, `In Progress` is claimed — that is what the field already means, and it still guards the case the rule exists for: several sessions running at once.

## The frontier

Open, unblocked, unclaimed children. Linear cannot express "unblocked" as a filter, so it is two steps:

```
list_issues({ parentId: "{{TRACKER_KEY}}12", state: "Todo", includeArchived: false,
              fields: ["id","title","labels","status","statusType","priority"] })
```

`state: "Todo"` does the unclaimed filter. For unblocked, ask each candidate one at a time:

```
get_issue({ id: "{{TRACKER_KEY}}19", includeRelations: true })
→ relations: { blocks: [], blockedBy: [{id:"{{TRACKER_KEY}}18", ...}], relatedTo: [], duplicateOf: null }
```

> **`includeRelations` defaults to `false`, and without it the relations key is absent entirely — not empty, absent.** An agent that reads relations without the flag sees no blockers on anything and hands back every open ticket as takeable. If a ticket comes back with no `relations` key at all, that is a bug in your call, not a fact about the ticket.

`list_issues` has no relation field, so the frontier is one list call plus one `get_issue` per candidate. If that ever gets expensive, the map's Order section is the cheaper read.

## Resolving

Three writes, in this order, after the developer's yes. The ticket is already `In Progress` from the claim:

```
save_comment({ issueId: "{{TRACKER_KEY}}15", body: "<the answer, in full>" })
save_issue({ id: "{{TRACKER_KEY}}15", state: "Done" })
save_issue({ id: "{{TRACKER_KEY}}12", patch: [{ op: "insert_before",
  anchor: "\n## Not yet specified",
  text: "\n- [<ticket title>](<url>) — <one-line gist>\n" }] })
```

The answer goes in a **comment**, never in the description — the description is the question, and it has to stay readable as the question after the ticket closes.

## Out of scope

After the developer's yes: `save_issue({ id, state: "Canceled" })` — a cancelled issue is unambiguously off the frontier and distinct from a decision that was made — then one line in the map's **Out of scope** section with the gist, the reason, and a link.

## Assets

Linear cannot hold a binary file in a way everyone can read. A prototype folder on the `discovery/` branch, a research note, a diagram: link it.
```
save_issue({ id: "{{TRACKER_KEY}}15", links: [{ url: "<url>", title: "<what it is>" }] })
```
`links` is append-only. For prototype pages, see the `ticket-shape` skill: every page built is linked by its path in `prototypes/<ticket-key>/`, losers included.

## Documents

The `record` skill may name Linear Documents as a store. The calls:

- **List before creating**: `list_documents({ projectId })` — an MCP write that looked like it failed may already have landed.
- **Create**: `save_document({ title: "<the document's own H1>", project: "<project name>", content: "<markdown>" })`. Exactly one parent (`project`, `issue`, `initiative`, `cycle` or `team`) is required.
- **Update**: `save_document({ id, patch: [...] })`.

Markdown round-trips with cosmetic normalisations (bullets, table separators, escaped `[D]`). **One real loss:** an escaped pipe `\|` inside a table cell comes back unescaped.

<!-- <<FILL: ask the developer which store is authoritative for prose (Linear Documents, the docs tool, or committed docs/) and write the answer here. If it is not Linear Documents, delete this section. -->

## Things that will bite

- **`save_issue` with an `id` updates; without one it creates.** There is no separate create call. A stray `id` on a create silently overwrites another ticket.
- **`labels` replaces the whole set.** Omit it to leave labels alone; passing `["wayfinder-task"]` on a ticket that also had `Bug` removes `Bug`.
- **`list_issues` defaults to `includeArchived: true`.** Pass `false` or archived tickets appear in the frontier.
- **Send real newlines** in `description` and `body`, not escaped `\n`.
- **A rejected tool call can still have taken effect.** A create declined at the permission prompt can still exist on the service. **After declining a create, list before retrying.**
- **Nothing deletes an issue or a label through the MCP.** The nearest lever for an issue is `Canceled`. Real deletion is UI-only.
- **A milestone can be set but never unset through the MCP.** Wayfinder never sets one.
- **A `patch` can reformat other parts of the same description.** Read the map back after a patch that touches a table.

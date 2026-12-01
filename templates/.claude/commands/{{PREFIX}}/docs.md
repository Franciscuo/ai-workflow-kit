---
description: "Document a feature, tool or workflow as a docs page, a page with a flow diagram, or a diagram on its own (it picks the mode). Operational content only. Nothing is published until the developer approves."
argument-hint: "<topic, repo path, PR number, or existing page URL> [--diagram-only] [--no-diagram] [--repo-twin <path.md>]"
---

You are running the `/{{PREFIX}}:docs` command for a developer.

Their input is: `$ARGUMENTS`

If `$ARGUMENTS` is empty, stop and print:

```
Usage: /{{PREFIX}}:docs <what to document> [--diagram-only] [--no-diagram] [--repo-twin <path.md>]

  /{{PREFIX}}:docs the release versioning flow          page
  /{{PREFIX}}:docs how an order becomes an invoice       page + diagram (it branches)
  /{{PREFIX}}:docs 1234                                  page about PR 1234
  /{{PREFIX}}:docs --diagram-only the retry lifecycle    diagram, nothing published

Nothing is published until you approve.
```

One strict human gate: **nothing is created or updated in {{DOCS_TOOL}} (or committed) until the developer approves.** Diagram-only runs publish nothing.

---

## Step 1: Pick the mode (say it in one line before anything else)

| Mode | Produces | Runs |
| --- | --- | --- |
| `page` | a page, no picture | 2, 3, 4, 6, 7 |
| `page+diagram` | a page with one flow diagram | all |
| `diagram` | a diagram and a link or file, nothing published | 2, 5, 6 |

- Flags win: `--diagram-only` → `diagram`; `--no-diagram` → `page`.
- "draw", "diagram", "flowchart", "show me the flow" with no mention of a page → `diagram`.
- An existing page URL → `page` or `page+diagram` against that page.
- Otherwise a page; it earns a diagram only if the subject **branches** (more than one outcome path, or a decision the reader makes). A linear list of steps does not.

If the call is close, say so in the draft header.

## Step 2: Gather evidence

Every claim comes from code you read or behavior you verified. Never document intentions.

- If a `{{PREFIX}}-<module>` agent owns the subject (`ls .claude/agents/`), consult it first for invariants and footguns.
- Read the real files: commands, workflows, configs, the exact names that will appear on the page.
- Check `.claude/worklog/INDEX.md` for past sessions that already verified the behavior.
- Timebox it. If the behavior is unknown, stop and say it needs investigating first.

## Step 3: Duplicate check (page modes)

One search in `{{DOCS_SPACE}}` for the key terms. If a page covers the subject, update it instead of creating a sibling. Show near-matches in the draft header.

## Step 4: Draft the page (page modes)

Structure, in order, dropping empty sections:

1. **TL;DR:** 2-3 sentences in an info panel: what the reader does and what happens.
2. **Flow diagram** (`page+diagram` only), right under the TL;DR.
3. **Table of contents** only with 4+ sections.
4. **What you do:** numbered steps, real commands in code ticks.
5. **How it works:** short steps or bullets for the system side; only what the reader needs to trust it.
6. **Reference tables:** where things live, value → outcome. Short cells.
7. **Warnings:** one panel per footgun that breaks something if ignored.
8. **Troubleshooting / FAQ:** question, 1-3 sentence answer.

Style: one idea per bullet, short plain sentences, no em-dashes or ellipses, every literal in code ticks and copy-pasteable, no emoji, no AI attribution. Banned: leverage, robust, comprehensive, ensure, seamless, crucial, delve.

**Operational content only.** Exclude provenance ("shipped in PR #X", ticket links, "Related" sections), design history and rejected alternatives, and reassurances about problems the reader will never hit. That lives in the PR and the ticket. **No {{SENSITIVE_DATA}}.**

**Repo twin** (`--repo-twin <path>`): a short markdown file with "What you do" and the reference tables. It must not contradict the page. Committed only on approval, as `docs(<scope>): <subject>`.

## Step 5: The diagram (`page+diagram` and `diagram`)

Rules:

- Show the real mechanism: every node is a function, service, queue, table or decision that exists in code, labelled with its exact name.
- Every branch, early return and error path the reader can hit is drawn.
- Colour has meaning and a legend: green = succeeded, orange = an exit somebody chose (skipped, ignored on purpose), red = failure. It must still read in greyscale (use shape or a label too).
- Arrows follow the real call or data direction.

Format:

- **Mermaid (default).** Write the source, render it to PNG with `npx -y @mermaid-js/mermaid-cli -i flow.mmd -o flow.png`, and attach the PNG. Do not rely on the docs tool rendering Mermaid macros; check once, many sites do not.
- **Excalidraw** (if an Excalidraw MCP is connected and the picture is worth more than editability): generate the scene from a deterministic script in the scratchpad, never hand-written JSON, and keep the script path for reruns.

**Verify the render.** Open the PNG (or the rendered view) and look at it. A tool reporting success proves nothing. Then check it against the code once more: every label verbatim, no branch missing.

## Step 6: Approval gate (STOP)

Header: the mode and why, create vs update, title, space, twin path, near-duplicates. Then the draft (or a tight summary with key sections inline) and/or the rendered diagram, plus anything you could not verify.

Page modes:

```
**What you can do:**
- 'go' (or 'approved' / 'publish') → I'll publish (and commit the twin)
- 'edit <section>: <change>' → I'll redraft
- 'keep <thing>' → I'll put back something the operational-only rule cut
- 'add a diagram' / 'drop the diagram' → switch mode
- 'cancel' → nothing is published
```

Diagram mode:

```
**What you can do:**
- 'looks good' → done, the file/link is yours
- 'change <what>' → I'll redraw and re-verify
- 'put it on a page' → switch to page+diagram
- 'cancel' → nothing is kept
```

## Step 7: Publish (page modes, only on approval)

Keep only the row for `{{DOCS_TOOL}}`:

| Docs tool | How |
| --- | --- |
| confluence | Atlassian MCP `createConfluencePage` / `updateConfluencePage` in space `{{DOCS_SPACE}}`. Attach the diagram PNG to the page. Updating keeps the page id and title unless a retitle was asked. |
| notion | Notion MCP create/update page under `{{DOCS_SPACE}}`. Upload the PNG as an image block. |
| repo | Write `{{DOCS_SPACE}}/<slug>.md` with the PNG next to it; `git add` explicit paths; commit `docs(<scope>): <subject>`. |

Report the URL (or path) and version.

---

## Guard rails

- Nothing published or committed before approval.
- State the mode first and never widen it silently.
- Update over create; one run touches one page.
- A claim you could not verify is marked unverified or left out.
- A diagram is verified only after you looked at the render.
- No {{SENSITIVE_DATA}}, no AI attribution. Never edit pages other than the target.

## What this command is NOT

- Not a design-doc or ADR generator. Decision history belongs in PRs and tickets.
- Not `/worklog`. Session findings go there.
- Not an investigation tool.

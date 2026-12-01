# Wayfinding operations on GitHub Issues

<!-- <<FILL: scaffold.py installs only this file, renamed TRACKER.md, when TRACKER=github. It was DESIGNED from the Linear adapter, not measured on this repo. Before the first map, run every block marked "verify" once against {{REPO_SLUG}} on a throwaway issue (ask the developer first; use a sandbox repo if one exists), write what you saw and the date next to it, then close the throwaway as not planned (or ask the developer to delete it) and delete this comment. -->

How this repo expresses a map, its tickets, blocking, and the frontier on GitHub Issues. Every call goes through `gh` (authenticated) against `{{REPO_SLUG}}`. Issue keys are `#<number>` (written `{{TRACKER_KEY}}123` in the other skills), and an issue's link is its URL. **Every write below happens only after the developer's yes** (wayfinder's Gates), except the claim of the ticket the session started on.

## The contract, mapped

| Wayfinder concept | GitHub |
| --- | --- |
| Map | an issue with the label `wayfinder-map` |
| Ticket | a **sub-issue** of the map |
| Type | a label: `wayfinder-research`, `wayfinder-prototype`, `wayfinder-grilling` or `wayfinder-task` |
| Blocking | the issue's **"blocked by"** dependency |
| **Claim** | add the label `wayfinder-claimed` (issues have no In Progress state without a Project) |
| **Unclaimed** | open, and without `wayfinder-claimed` |
| Resolution | a comment, then close as *completed* |
| Out of scope | close as *not planned*, plus one line under the map's "Out of scope" |

## One-time setup

1. **List first**: `gh label list --repo {{REPO_SLUG}} --limit 200`. Creating a label that already exists fails.
2. **Show the developer the missing names and ask.** The full set: `wayfinder-map`, `wayfinder-research`, `wayfinder-prototype`, `wayfinder-grilling`, `wayfinder-task`, `wayfinder-claimed`.
3. On the yes, create each missing label with its own command and report any error — never swallow one:
   ```bash
   gh label create wayfinder-map --repo {{REPO_SLUG}}
   ```
   (one line per missing label; if a command fails, stop and show its output).

## The map

- **Create**: `gh issue create --repo {{REPO_SLUG}} --title "<destination, as a name>" --label wayfinder-map --body-file <map.md>`.
- **Load**: `gh issue view <n> --repo {{REPO_SLUG}} --json number,title,body,url`. Read the body only, not every child.
- **Update** "Decisions so far" or the fog: `gh issue edit <n> --body-file <map.md>`. Re-read the body right before writing, because another session may have appended a line since you loaded it.

## Tickets

1. **Create** the ticket as an issue, with its type label and a body in the `ticket-shape` Question shape: `gh issue create --label wayfinder-grilling --title "<the question, as a name>" --body-file <q.md>`.
2. **Attach it to the map as a sub-issue**. The API takes the child's numeric **id**, not its number:
   ```bash
   ID=$(gh api repos/{{REPO_SLUG}}/issues/<child-number> --jq .id)
   gh api -X POST repos/{{REPO_SLUG}}/issues/<map-number>/sub_issues -F sub_issue_id=$ID
   ```
   <!-- <<FILL: verify. The sub-issues endpoint, the numeric id, and whether sub-issues are enabled on this repo/org. -->
3. **Wire blocking** in a second pass, once every issue has an id:
   ```bash
   gh api -X POST repos/{{REPO_SLUG}}/issues/<blocked-number>/dependencies/blocked_by -F issue_id=<blocker-id>
   ```
   <!-- <<FILL: verify. The issue-dependencies endpoint and field name. If dependencies are not available on this repo, fall back to one line in the ticket body, "Blocked by #<n>", and read it back with gh in the frontier query. Write down which one you used. -->
4. **Claim** a ticket before any work: `gh issue edit <n> --add-label wayfinder-claimed`.

## The frontier

The frontier is the map's open sub-issues that have no `wayfinder-claimed` label and whose blockers are all closed:

```bash
gh api repos/{{REPO_SLUG}}/issues/<map-number>/sub_issues --jq '.[] | select(.state=="open") | {number, title, labels: [.labels[].name]}'
# for each candidate without wayfinder-claimed:
gh api repos/{{REPO_SLUG}}/issues/<n>/dependencies/blocked_by --jq '.[] | {number, state}'
```

<!-- <<FILL: verify both reads, including whether an empty blocked_by list comes back as [] or as an error. -->

Take the first takeable one, in the order the map lists them.

## Resolving

After the developer's yes, in this order:

1. `gh issue comment <n> --body-file <answer.md>` posts the resolution comment. Link assets inside it, and never paste them.
2. `gh issue close <n> --reason completed`.
3. Append one line to the map's "Decisions so far": `- [<ticket title>](<url>): <one-line gist>`.

## Things that will bite

- **The sub-issue API wants the id, not the number.** Passing `#12` attaches the wrong issue, or nothing.
- **Labels are case-sensitive in filters.** Create them exactly as above.
- **Closed-as-not-planned still counts as closed** for the "blocked by" check. Rule something out of scope only after re-checking what it blocks.
- **The body is markdown and renders on GitHub**, so the ticket-shape sections show as headings.

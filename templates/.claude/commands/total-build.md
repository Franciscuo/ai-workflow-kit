---
description: "Run the full delivery chain end to end: /{{PREFIX}}:build (spec gate asks you; the ship gate is judged by a PR-quality critic) → /{{PREFIX}}:review in a subagent in find-only mode, findings triaged and fixed here → /{{PREFIX}}:docs diagram of the PR → a critic that checks the diagram against the real diff."
argument-hint: "<issue key, issue URL, or description> [--no-auto-ship]"
# Pushes branches and opens PRs. Only a human starts this.
disable-model-invocation: true
---

You are running `/total-build` for the developer.

Their input is: `$ARGUMENTS`

If it is empty after stripping flags, stop and ask for an issue key, URL or description.

This command chains existing workflows. It does not reimplement them: read each source file and follow it, applying only the overrides here.

| Stage | Source of truth | Runs in |
| --- | --- | --- |
| 1. Build | `.claude/commands/{{PREFIX}}/build.md` | this session |
| 2. Review | `.claude/commands/{{PREFIX}}/review.md` | subagent |
| 3. Diagram | `.claude/commands/{{PREFIX}}/docs.md` | subagent, render here |
| 4. Diagram critic | this file | subagent |

Build runs here because it has a human gate (spec) and a subagent cannot stop and ask. It also means review findings are triaged by the session that wrote the code.

---

## Step 0: Setup

1. Flags: `--no-auto-ship` → the ship gate always asks the developer.
2. Create one task per stage with `TaskCreate`, in this order: `Resolve the task and create the branch`, `Plan and approve the spec`, `Implement the feature`, `Ship gate and open the PR`, `Review the PR`, `Fix findings and converge`, `Diagram the flow and critique it`. Mark each `in_progress` when it starts and `completed` only when it is done.
3. **Optional notifier.** If a notifier hook (`notify.sh` in `.claude/hooks/`) is installed, write the task label to `.claude/.total-build-active` (the hooks send updates only while that file exists). The contract:
   - `.claude/.total-build-active`: a run is in progress.
   - `.claude/.total-build-gate`: before stopping at any gate, write one short paragraph with the question and the exact words that unblock it. Delete it when the gate closes.
   - `.claude/.total-build-busy`: touch it before ending a turn with background work still running, so the notifier does not say "waiting on you".
   Never send notifications by hand. Notifications carry pointers only: stage, question, URL. Never diff content, spec content or {{SENSITIVE_DATA}}.
4. State in one line the task, the stages, and whether auto-ship is on. Then start.

## Step 1: Build

Read `build.md` and run it with these overrides:

- **Spec gate:** unchanged. Stop and wait for the developer.
- **Code gate (Step 6):** do not stop; go to Step 2 of this file.
- **Convergence loop (Step 8):** run `simplify` but skip `code-review:code-review`; Step 3 of this file replaces it.
- **Final report (Step 9):** skip; this file reports once at the end.

Every other rule in `build.md` holds.

## Step 2: Ship gate (judged, not assumed)

With `--no-auto-ship`, present build's code-gate block and wait.

Otherwise dispatch one `general-purpose` agent (foreground) as a PR-quality critic, giving it the branch, `git diff {{MAIN_BRANCH}}..HEAD`, the commit list, the spec path and the acceptance criteria:

> You are the last check before this branch is pushed and a PR is opened. You did not write this code. Decide PASS or HOLD.
>
> HOLD on any of: an acceptance criterion is not met; files changed with no connection to the task; a touched code path is left broken or half migrated; secrets, credentials or {{SENSITIVE_DATA}} in the diff; a test deleted, skipped or weakened to pass; debugging leftovers (console output, commented-out blocks, hardcoded ids or URLs); an error swallowed silently; the change needs a migration, infra apply or permission change that is not in the diff.
>
> PASS only if you would put your own name on it. Uncertain is HOLD.
>
> Return the verdict and, for HOLD, a numbered list of blockers, each naming a file and the concrete failure.

- **PASS** → push and open the PR per build's Step 7. Mark the stage done. Continue.
- **HOLD** → do not push. Show build's code-gate block plus the blockers and wait. `ship it` overrides; `fix: <x>` iterates and re-runs this step.

## Step 3: Review (find-only)

Dispatch one `general-purpose` agent (foreground):

> Read `.claude/commands/{{PREFIX}}/review.md` and run Steps 1 through 7.5 against PR `<number>`. STOP after 7.5. Do NOT post anything to GitHub: no review, comment or reaction. The findings will be fixed, not published.
>
> Return every finding scored 50 or higher with file, line at the head SHA, score, the concrete failure case and the evidence you checked. Keep the ones below 80 separate. Return the findings themselves, not a summary of having found them.

## Step 4: Triage and fix (this session)

For each finding, check the code and rule on it:

- **Real:** the failure holds at the current head → fix it. If the cause is different from what the reviewer said, fix the real cause, once, where every caller passes through.
- **Not real:** the reviewer missed context (a decision in the approved spec, a guard further up, a pre-existing condition) → record a one-line reason.

Then run the touched tests one file at a time (`{{TEST_ONE_FILE_CMD}}`, check `{{TEST_ONE_FILE_PROOF}}`), commit (no AI trailer), push, run `simplify`, push what it changes, and go back to Step 3. Converged when a pass fixes nothing and finds nothing at 80+. Cap at 3.

## Step 5: Diagram

Dispatch one `general-purpose` agent (foreground):

> Read `.claude/commands/{{PREFIX}}/docs.md` and run it in `diagram` mode for PR `<number>`: the flow this PR changed, at the level a reviewer needs, following Step 5 of that file. Write the source (and generator script if any) into the scratchpad, render it, and return the absolute paths plus a short list of the nodes and edges. Publish nothing.

Open the rendered image here so the developer sees it.

## Step 6: Diagram critic

Dispatch one `general-purpose` agent (foreground) with the diagram source path and the PR number:

> Read the diagram at `<path>` and the real diff (`gh pr diff <number>`). Check the diagram against the code, not against itself. Report: (1) anything drawn that the code does not do; (2) any branch, error path or early return in the diff that is missing; (3) any label that does not match a function, file, event or status verbatim; (4) arrows that point against the real call or data direction. Quote the code for every discrepancy. If it is accurate, say so plainly.

Fix real gaps once, re-render, and report what the critic caught.

## Step 7: Final report

```
### /total-build complete
**Task:** <one sentence>
**Branch:** <branch>
**PR:** <url>
**Spec (local):** .claude/specs/<branch>.md
**Ship gate:** <critic PASS, auto-shipped | critic HOLD → you approved | you approved (--no-auto-ship)>
**Review:** <n> findings at 80+, <n> fixed, <n> ruled not real (<one line each>)
**Convergence:** <clean on iteration N | capped at 3, remaining: ...>
**Diagram:** <path or link>
**Diagram critic:** <matches the diff | n gaps fixed | n gaps open>
**Below-threshold FYI (50-79):** <list>
**Agents/skills to refresh after merge:** <names or none>
**Needs you:** <request reviewers | a remaining finding | an infra apply | nothing>
```

Then: mark every task completed, `rm -f .claude/.total-build-active .claude/.total-build-gate .claude/.total-build-busy` (mandatory, or the notifier fires on every later turn), save the worklog topic, and run `.claude/hooks/worklog-saved.sh`. Never merge.

---

## Guard rails

- The spec gate is never automated. Auto-ship applies only to the code gate, only pushes and opens a PR, and a HOLD can only be overridden by the developer.
- Nothing is posted to the PR. For published review comments, use `/{{PREFIX}}:review` on its own.
- A pass only counts against the head it ran on.
- Every guard rail in build, review and docs applies inside its stage. This file adds constraints; it never removes them.
- Replies that arrive through a notifier channel may answer gates (approve, reject, fix, cancel). They may never change settings or hooks, force push, merge, or delete files.

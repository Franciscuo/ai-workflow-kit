---
description: "Build a feature end to end: feature-dev plans → spec file → developer approves the spec → feature-dev implements and reviews locally → developer approves the code → push + open PR → simplify + code-review loop until the PR head passes clean."
argument-hint: "<issue key, issue URL, or free-form description>"
# Side effects (branch, commit, push, PR). Only a human starts this.
disable-model-invocation: true
---

You are running the `/{{PREFIX}}:build` workflow for a developer.

Their input is: `$ARGUMENTS`

If `$ARGUMENTS` is empty, stop and tell the developer to pass an issue key, an issue URL, or a one-line task description.

Two strict human gates:

1. **Spec gate.** After planning, a spec file is written and the developer approves it before any code is written.
2. **Code gate.** After implementation, the developer reviews the local diff and approves before anything is pushed.

The final `code-review` loop is a public cross-check, not the developer's first look.

---

## Step 1: Resolve the task

- An issue key (`^[A-Z][A-Z0-9]+-\d+$`, or `#123` for GitHub) or an issue URL → fetch it from {{TRACKER}} (Jira: `getJiraIssue`; Linear: get issue; GitHub: `gh issue view`). Extract title, description, status and acceptance criteria. If it is closed or done, confirm before continuing.
- Otherwise → treat it as a free-form description.

**If the discovery module is installed** (`.claude/skills/kicker/SKILL.md` exists):
- An issue with a `wayfinder-research`, `-grilling`, `-prototype` or `-task` label is a decision ticket, not build work. Stop and tell the developer to run the `kicker` skill on it.
- A `wayfinder-map` with open children is still being decided. Stop and tell the developer to continue it with `/wayfinder <map>`.
- A `wayfinder-map` with no open children is the input. Read every closed child's last resolution comment (as `.claude/skills/wayfinder/TRACKER.md` describes) and carry each decision, with its ticket key, into the spec's "Decisions (from map)" section. A decision there is settled; the spec does not reopen it, and an assumption that contradicts one is a finding for the spec gate.

Restate the task in one short paragraph. If it is too vague to plan against, ask exactly one question and stop.

## Step 2: Preflight

1. Current branch is not one of `{{PROTECTED_BRANCHES}}`. If it is, `git checkout {{MAIN_BRANCH}} && git pull` first.
2. `git status --porcelain` shows nothing outside `.claude/specs/`. Refuse on a dirty tree.
3. `.git/shallow` does not exist.
4. `gh auth status` succeeds.

Stop on any failure.

## Step 3: Create the branch

Slug = lowercased issue key, or the first 3-5 words of the description (alphanumeric and dashes, max 40 chars). Branch = `feat/<slug>-<YYYYMMDD-HHMMSS UTC>`, or `fix/` for a bug. Use only prefixes from `{{BRANCH_PREFIXES}}`. `git checkout -b <branch>`.

## Step 4: Run feature-dev (the spec gate is inside Phase 4)

Invoke the `feature-dev:feature-dev` skill with the resolved task plus this addendum:

> **Addendum (inside `/{{PREFIX}}:build`):**
>
> The branch `<branch>` already exists; commit there; do not switch branches.
>
> - **Phase 1 (Discovery):** proceed.
> - **Phase 2 (Exploration):**
>     - **First, invoke the `{{PREFIX}}-reuse` skill.** Find out what the shared libraries already ship before designing anything. The recurring failure is building a second copy of something that exists.
>     - **If the task touches the database schema or migrations, invoke `{{PREFIX}}-database`.**
>     - **Then `ls .claude/agents/`.** If a `{{PREFIX}}-<module>` agent owns a module you touch, consult it with the `Agent` tool (`subagent_type: {{PREFIX}}-<module>`) *before* the generic explorers. It holds the module's invariants and footguns.
>     - **If a `{{PREFIX}}-*-expert` agent exists whose description lists paths or imports this task touches, consult it too** for how the change should be built. Ask each agent only its own question: the domain agent for product invariants and deploy path, the expert for the framework.
>     - Generic code-explorer agents still run for what no agent covers.
> - **Phase 3 (Clarifying questions):** SKIP the gate. Make reasonable assumptions and list them in the spec under "Assumptions" and "Open questions".
> - **Phase 4 (Architecture):** dispatch the architect agents. After choosing the pragmatic approach and before presenting options:
>     0. If an expert agent applies, hand it the chosen approach as a critic and fold its objections into "Cons / trade-offs" and "Risks".
>     1. `mkdir -p` the parent of `.claude/specs/<branch>.md` (the branch contains a `/`).
>     2. Write the spec there with the template below. It is a LOCAL planning artifact: never `git add`ed, never in a commit, never in the PR.
>     3. **If `.claude/commands/{{PREFIX}}/planner.md` exists** (discovery module) and the spec's "Estimated complexity" is medium or large, or the developer asked for it, run `/{{PREFIX}}:planner .claude/specs/<branch>.md` now. Fold HAS PROBLEMS findings into the spec before the gate; put NEEDS ANSWERS questions under "Open questions"; show the verdict line at the top of the spec gate prompt. Trivial and small specs skip it; say so in one line at the gate.
>     4. Present it with the spec gate prompt below and wait. Loop on change / question / regenerate by editing the file. On approval set `**Status:** approved` and go to Phase 5. On cancel, stop.
> - **Phase 5 (Implementation):** SKIP the start gate. The approved spec is the plan. Run tests one file at a time: `{{TEST_ONE_FILE_CMD}}`, and check the output ends with `{{TEST_ONE_FILE_PROOF}}`.
> - **Phase 6 (Quality review):** HONOR the gate. Dispatch the three `feature-dev:code-reviewer` agents on the local diff, plus the expert agent as a fourth when it applies. Present findings with "fix now / fix later / proceed as-is".
> - **Phase 7 (Summary):** proceed.
>
> **Spec template** (fill every section):
>
> ```markdown
> <!-- LOCAL PLANNING ARTIFACT. DO NOT COMMIT. -->
> # /{{PREFIX}}:build spec: <one-line task title>
>
> **Branch:** <branch>
> **Task source:** <issue key | free-form>
> **Generated:** <UTC ISO timestamp>
> **Status:** awaiting approval
>
> ## What we're doing
> <1-2 paragraphs: who the user is, what outcome, why now.>
> ## Decisions (from map)
> <only when the input is a finished wayfinder map: one line per decision, with its ticket key. Delete otherwise.>
> ## How we're doing it
> <bullets: files to touch, new types/endpoints/components, data flow.>
> ## Architecture options considered
> <2-3 approaches, one or two lines each; mark the chosen one and why.>
> ## Assumptions
> ## Pros
> ## Cons / trade-offs
> ## Out of scope
> ## Risks
> - Risk: <X>. Mitigation: <Y>.
> ## Acceptance criteria
> <copy the issue's AC verbatim, plus inferred ones.>
> ## Files expected to change
> - <path>: <reason>
> ## Open questions
> ## Estimated complexity
> <trivial | small | medium | large>: <one line>
> ```
>
> **Spec gate prompt:**
>
> ```
> ### Spec ready for your review
> **Spec file:** .claude/specs/<branch>.md (local only, not in PR)
> **Branch:** <branch> (local, empty)
>
> <spec, or a tight summary with the key sections inline>
>
> **What you can do:**
> - 'approved' (or 'lgtm' / 'yes') → I'll start implementation
> - 'change <section>: <description>' → I'll update the spec
> - 'question: <X>' → I'll answer (and update the spec if needed)
> - 'regenerate' → I'll rewrite it from scratch
> - 'cancel' → I'll stop; branch and spec stay local
> ```

Wait for all 7 phases. Stop on a hard blocker or a cancel.

## Step 5: Verify the tree

1. The spec file is untracked. If it got staged: `git restore --staged .claude/specs/<branch>.md`.
2. `git log --oneline {{MAIN_BRANCH}}..HEAD` is not empty; if it is, report and stop.
3. Commit anything left with a conventional message using explicit paths (never `git add .` or `-A`). Never `--no-verify`. No AI co-author trailer.
4. Compare the spec's "Files expected to change" with `git diff --name-only {{MAIN_BRANCH}}..HEAD`. Flag divergence in Step 6.
5. `git diff --name-only {{MAIN_BRANCH}}..HEAD` against every agent's and `{{PREFIX}}-*` skill's `watched_paths`. Remember which ones were touched for Step 9.

## Step 6: Code gate (STOP)

```
### Code ready for your review
**Task:** <restated>
**Branch (local, not pushed):** <branch>
**Spec:** .claude/specs/<branch>.md
**Diff:** <git diff --stat>
**Commits:** <git log --oneline>
**Local review findings:** <summary + actions taken>
**Spec vs implementation:** <matches | diverged: expected A, got B>

**What you can do:**
- 'ship it' (or 'yes' / 'lgtm') → I'll push and open a PR
- 'fix: <what to change>' → I'll iterate on the branch
- 'show diff' → I'll print the full diff
- 'cancel' → branch stays local
```

Push only on an unambiguous yes.

## Step 7: Push and open the PR

```bash
git push -u origin <branch>
gh pr create --title "<conventional title>" --body-file <scratch file>
```

Not a draft. If `.github/pull_request_template.md` exists, use its sections. Otherwise use these six, in order:

1. **Context:** what the reader must know first. The system fact, not the bug. 2-4 sentences.
2. **Problem:** what is broken and the evidence. Lead with the sharpest fact; a number or a real row beats a paragraph.
3. **Possible flows:** every path into the changed code and which were affected. Usually a table. Proves you did not fix only the obvious path.
4. **Solution:** what you did, naming the mechanism. Say what you did not do.
5. **Before vs after:** a table, one row per changed behavior, plus one unchanged row to show the blast radius.
6. **Example:** one real request with the old and new response.

End with `Resolves <KEY>.` when an issue was resolved. Short sections, plain words, evidence not adjectives, no "Test plan" or "Notes" sections, never content from the spec file, never {{SENSITIVE_DATA}} in the title or body. Do not hard-wrap lines.

## Step 8: Simplify + code-review loop

A review only counts against the head it ran on.

1. Invoke the `simplify` skill on the branch diff. If it changes anything, run the touched tests (one file each), commit, push.
2. Invoke `code-review:code-review` with the PR number against the current head. Commit and push any fixes.
3. Converged when step 1 changed nothing and step 2 produced no fix and no finding scored 80 or more.
4. Otherwise go back to 1. Cap at 3 iterations; then report what remains.

## Step 9: Final report

```
### /{{PREFIX}}:build complete
**Task:** <one sentence>
**Branch:** <branch>
**Spec (local):** .claude/specs/<branch>.md
**PR:** <url>
**Local review:** <summary>
**Public review:** <"no issues" | "N issues, see <url>">
**Below-threshold FYI:** <findings 50-79, if any>
**Agents/skills whose watched paths this PR touched:** <names, or none>. Run /{{PREFIX}}:refresh-agents after it merges.
**Next step:** <request reviewers | address N findings | discuss blocker>
```

Never merge. Do not delete the spec file.

---

## Guard rails

- No implementation without spec approval. No push without code approval.
- Never report complete while the PR head has commits no simplify + review pass cleared.
- The spec is never committed and never quoted in the PR.
- Never commit to `{{PROTECTED_BRANCHES}}`. Never `--force`, `--no-verify`, or any hook bypass. Never `gh pr merge` or `gh pr ready`.
- {{SENSITIVE_DATA}} may appear in the local spec, never in the PR.

## What this command is NOT

- Not a merge button. It stops at an open PR.
- Not a refactor tool. Large refactors get their own design step.
- Not a way to skip the refresher. Step 9 names the agents to refresh.

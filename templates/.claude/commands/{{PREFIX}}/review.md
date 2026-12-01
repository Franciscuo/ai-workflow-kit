---
description: "Review a GitHub PR with a multi-agent pipeline (eligibility → domain agent consult → 5 parallel reviewers, +1 expert reviewer when it applies → per-finding confidence scoring → root-cause clustering → claim check on the drafts), draft human-style comments, STOP for approval, then post ONE review via gh."
argument-hint: "<PR number or GitHub PR URL>"
# Publishes comments on a PR. Only a human starts this.
disable-model-invocation: true
---

You are running the `/{{PREFIX}}:review` workflow for a developer.

Their input is: `$ARGUMENTS`

If `$ARGUMENTS` is empty, stop and ask for a PR number or URL.

One strict human gate: **nothing is posted to GitHub until the developer approves the drafted comments.** "go" / "approved" / "lgtm" means post.

---

## Step 1: Resolve the PR

A bare number → PR in `{{REPO_SLUG}}`. A URL with `/pull/<n>` → take owner, repo and number from it. Pin the head SHA (`gh pr view <n> --json headRefOid`); every later step uses it.

## Step 2: Eligibility (one Haiku agent)

Stop and say why if the PR is closed or merged, is a draft, is automated or trivial, or already has a review from this pipeline.

## Step 3: Context (parallel Haiku agents)

- **Instruction files:** the changed files, then the root `CLAUDE.md` and any `CLAUDE.md` in ancestor folders of those files. Paths only.
- **PR summary:** title, body, branch, head SHA, what the change does. Under 30 lines.

## Step 4: Domain agent consult

`ls .claude/agents/`. For every `{{PREFIX}}-<module>` agent whose `watched_paths` the diff touches, consult it for that module's invariants, error taxonomy and footguns, and pass its answer into the reviewer prompts. If a `{{PREFIX}}-*-expert` agent's trigger paths or imports are touched, consult it as well and add reviewer 6.

## Step 5: Reviewers (Sonnet agents, all in one message)

Each gets the PR number, head SHA, repo path and the Step 4 notes, and returns issues with file, line, description and reason.

1. **Instruction compliance:** only what a relevant `CLAUDE.md` explicitly says (banned imports, naming, layering, module boundaries).
2. **Shallow bug scan:** the diff only. Real bugs (logic errors, wrong variable, data loss, injection, broken state), not nitpicks.
3. **Git history:** blame and log on the touched files. Find changes that undo a deliberate earlier fix or guard.
4. **Past PR comments:** earlier PRs on the same files. Unresolved feedback that still applies. Include this PR's existing comments so nothing is duplicated.
5. **Code-comment constraints:** comments near the change that impose rules ("must be called before X", "keep in sync with Y"). Check the change honors them.
6. **Expert** (only when Step 4 found one; run as `subagent_type: {{PREFIX}}-<topic>-expert`): review against the framework's real contracts, citing the installed source for every claim. An agent with `advisory: true` in its meta block (an external-platform expert) has no trigger paths: use it only when the diff calls that platform's API, SDK or webhooks.

## Step 6: Confidence scoring (one Haiku agent per issue, parallel)

Each scorer verifies its issue at the head SHA and scores it with this rubric, verbatim:

- **0**: Not confident at all. A false positive that doesn't stand up to light scrutiny, or a pre-existing issue.
- **25**: Somewhat confident. Might be real, might be a false positive; could not verify. If stylistic, not explicitly called out in the relevant CLAUDE.md.
- **50**: Moderately confident. Verified real, but might be a nitpick or rare in practice. Not very important relative to the rest of the PR.
- **75**: Highly confident. Double checked; very likely real and will be hit in practice; the PR's approach is insufficient; directly impacts functionality or is directly mentioned in the relevant CLAUDE.md.
- **100**: Absolutely certain. Double checked; definitely real and frequent; the evidence directly confirms it.

Keep **80 and above**. Scorers return the exact file and line at the head SHA. Filter: pre-existing issues, things CI or a linter catches, general quality opinions not required by CLAUDE.md, intentional behavior changes, unmodified lines. **Scorer outputs are claims.** If two contradict each other, resolve it against the source first.

## Step 6.5: Cluster and scope

1. Cluster every finding, kept and filtered, by root cause. One comment per cluster, written from the union of its verified facts. The 80 bar decides what gets a comment, not which facts are true.
2. For data-dependent findings, find the blast radius in two or three greps: who writes the field, its defaults, whether old rows are covered.

## Step 7: Draft

One review: a 2-3 sentence summary body (what you looked at, how many comments, which matters most) plus one inline comment per surviving cluster. Style rules:

- First person, an opinion: "I think this breaks when...", "I'd use...".
- Max 50 words, one paragraph, no headers, lists or bold labels.
- **Never cite a line number** (`file.ts:184`). Name the file, describe the flow, or quote up to five lines verbatim from the head SHA in a fenced block (the only thing allowed outside the one paragraph; it does not count toward 50 words). Quote when the code is in a different file than the anchor.
- No dashes as punctuation. File names keep their hyphens.
- A concrete failure case: the input, the wrong outcome.
- The fix in one clause, not a patch.
- Plain statements for bugs, questions for suggestions.
- Banned: leverage, robust, comprehensive, ensure, seamless, crucial, delve, "it's worth noting". No emoji, no sign-off, no bot footer.

Example of the register:

> I think this breaks if you delete an item in the middle. It pairs by index, so deleting B turns B into C and drops C. History is keyed by id, so it lands on the wrong item. I would match by id instead.

## Step 7.5: Claim check (one Haiku agent)

1. Extract every factual clause in every draft and check it against the head SHA and against every finding from Steps 5-6, kept and filtered. A filtered finding that contradicts a clause blocks that draft until it is reworded.
2. Check each suggested fix: does the repo already do it differently elsewhere? If so, soften to a question.
3. Style gate, mechanically: reject any `path:line` citation, dash used as punctuation, over 50 words of prose, banned word, emoji, sign-off, heading, bold label, or a fenced block over five lines or not verbatim. Quote the offending text back.

Re-draft what failed and re-check only those. This step changes wording, never which findings exist.

## Step 8: Approval gate (STOP)

Show each finding with its score and a one-line rationale, the filtered 50-79 findings as FYI, the summary body, and each comment with its target `path:line`.

```
**What you can do:**
- 'go' (or 'approved' / 'lgtm') → I'll post the review
- 'fix' (or 'fix <n>') → I'll fix on the branch instead, then run the convergence loop
- 'edit <n>: <change>' → I'll redraft that comment
- 'drop <n>' / 'add <filtered finding>' → adjust the set
- 'cancel' → nothing is posted
```

## Step 9: Post (only on approval)

1. Re-check: PR still open, head SHA unchanged (if it moved, re-verify against the new head), and no human reviewer already made the same point (drop duplicates and say so).
2. Write the review JSON to the scratchpad and post it as ONE review:

```bash
gh api repos/<owner>/<repo>/pulls/<n>/reviews --input review.json
```

```json
{ "commit_id": "<head SHA>", "event": "COMMENT", "body": "<summary>",
  "comments": [ { "path": "<file>", "line": <line>, "side": "RIGHT", "body": "<comment>" } ] }
```

`event` is always `COMMENT`. `line` must be inside a diff hunk or the API returns 422; anchor on the nearest in-hunk line and check the text still reads right there.

3. Report the review URL.

## Step 10: Convergence after fixes

When 'fix' was chosen or new commits land: run `simplify`, commit and push what it changes, re-run Steps 5-7.5 on the new head, and take new findings through Step 8. Stop when a full pass changes nothing and finds nothing at 80+. Cap at 3.

---

## Guard rails

- Nothing is posted before Step 8 approval: no comment, reaction or draft review.
- Never `APPROVE` or `REQUEST_CHANGES`; that is the human's call.
- No bot attribution. The developer owns these words.
- Never edit or delete other people's comments. Edit our own only when asked.
- {{SENSITIVE_DATA}} never appear in posted text.

## What this command is NOT

- Not an approval machine.
- Not `code-review:code-review`, which posts immediately with bot attribution. This one drafts in the developer's voice and waits.
- Not a nitpick generator. Under 80 is FYI only.

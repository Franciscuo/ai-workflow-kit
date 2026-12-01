---
description: "Rebase the current branch onto origin/{{MAIN_BRANCH}} (unless already on it), then refresh every {{PREFIX}}-* agent and skill (list derived at run time) with the {{PREFIX}}-agent-refresher apply pipeline, and commit. Aborts the rebase on conflict; no push, no PR."
argument-hint: "(no arguments)"
# Side effects (rebase, commit). Only a human starts this.
disable-model-invocation: true
---

You are running `/{{PREFIX}}:refresh-agents`: rebase onto the latest main branch, bring every domain agent and `{{PREFIX}}-*` skill up to date with HEAD, and commit.

`$ARGUMENTS` is ignored.

## Architecture

This runs **in the main session on the current branch**. It does NOT spawn `{{PREFIX}}-agent-refresher` as a subagent: that agent declares `isolation: worktree` and never commits, so its edits would not land here. Read `.claude/agents/{{PREFIX}}-agent-refresher.md` and execute its **apply mode** yourself. That file is the single source of truth for how drift is detected and rewritten; this command only adds the rebase and the commit.

**Derive the scope; never hardcode it.** A hardcoded list once skipped a newly added agent for two months.

```bash
ls .claude/agents/*.md .claude/skills/{{PREFIX}}-*/SKILL.md 2>/dev/null \
  | grep -v '/{{PREFIX}}-agent-refresher\.md$'
```

Every file in that list with an `x-{{PREFIX}}-meta` block is in scope, **except advisory agents** (`advisory: true` in the block): they describe no code, so there is nothing to diff. List them in the report as `advisory, not refreshed here (last verified <last_verified_at>)` and never change their meta block. Their bodies are refreshed by asking the developer or re-reading the docs. Agents carry it at the top level of the frontmatter; skills carry it under `metadata:`. A file without the block is reported as "needs bootstrap" and skipped. The refresher itself is always excluded; changes to it need a human PR.

## Step 0: Preflight (hard refusals)

1. Current branch is one of `{{PROTECTED_BRANCHES}}`, or HEAD is detached → refuse and stop.
2. `git status --porcelain -- .claude/agents/ .claude/skills/` is not empty → refuse: commit or stash first so the refresh commit is clean.
3. Other uncommitted changes → warn and continue.
4. `.git/shallow` exists → refuse; drift results would be wrong.

## Step 1: Rebase

If on `{{MAIN_BRANCH}}`, skip and say so. Otherwise:

```bash
git fetch origin {{MAIN_BRANCH}}
git rebase origin/{{MAIN_BRANCH}}
```

On conflict: `git rebase --abort`, print the conflicting files and the manual command, and stop. Never resolve conflicts yourself.

Capture `HEAD=$(git rev-parse HEAD)`.

## Step 2: Refresh each file

Follow the refresher's apply mode. In summary (the refresher file wins on any detail):

1. Read `x-{{PREFIX}}-meta`: `last_verified_sha` is the baseline.
2. Diff the watched paths. **Quote the pathspecs.** The `**` globs are expanded by zsh before git sees them, which silently returns nothing:

   ```bash
   args=(); while IFS= read -r p; do [ -n "$p" ] && args+=("$p"); done < <(<extract watched_paths, one per line>)
   git diff --name-status -M "$BASE".."$HEAD" -- "${args[@]}"
   git log --oneline "$BASE".."$HEAD" -- "${args[@]}"
   ```

   **Zero drift on every file is suspicious.** Before reporting it, confirm one path you know changed (`git log --oneline <oldest baseline>..HEAD --stat`) shows up for its owner.
3. Phantom-claim sweep: grep the whole repo (`rg -F`) for every literal the body quotes (log strings, error codes, config keys, env vars, file paths). Flag what no longer exists.
4. Read the changed files and update the body where the change matters to the agent's readers: renamed paths, changed invariants, new handlers or endpoints, removed behavior. Every new claim is grepped before it is written. Uncertain items become a `> **STALE, verify:**` note, not a guess.
5. Never edit between `<!-- {{PREFIX}}:human-authored:start -->` and `<!-- {{PREFIX}}:human-authored:end -->`; report those as manual fixes.
6. Update the meta block: `last_verified_sha: <HEAD>`, `last_verified_at: $(date -u +%Y-%m-%dT%H:%M:%SZ)`, `last_verified_tag:` newest tag matching `{{PROD_TAG_PATTERN}}` (`git tag --sort=-creatordate | grep -E '{{PROD_TAG_PATTERN}}' | head -1`, omit if none), and one line in `notes:` naming what drifted.

Run independent files in parallel with subagents if there are more than four with drift, one file per subagent, each told to read the refresher file first and to write only its own file. The main session commits.

## Step 3: Commit

1. Show `git diff --stat -- .claude/agents/ .claude/skills/`.
2. No diff → no commit: "Zero drift: all <N> files current against `<short-sha>`." (only after the Step 2 sanity check).
3. Otherwise: `git add .claude/agents/*.md .claude/skills/{{PREFIX}}-*/SKILL.md` and commit
   `chore: refresh <N> {{PREFIX}}-* agents and skills against <short-sha>` (add `(post-rebase onto {{MAIN_BRANCH}})` when Step 1 ran). Follow the repo's commit convention and scope rules. No AI co-author trailer.
4. If a Codex mirror exists (`.codex/agents/`), run its sync script after the commit and report it.
5. No push, no PR.

## Step 4: Report

Branch, baseline → HEAD, whether a rebase happened; per file: changed or unchanged and any manual recommendations; the commit SHA or "no commit".

---

## Guard rails

- Never refresh `{{PREFIX}}-agent-refresher`.
- Never resolve rebase conflicts.
- Never edit human-authored blocks.
- No invented facts: every rewritten claim is backed by a file you read at HEAD.
- Never touch `.claude/agent-memory/`.
- No push, no PR.

## What this command is NOT

- Not a single-agent refresh: ask `{{PREFIX}}-agent-refresher` directly ("refresh <name>, report only").
- Not an audit: ask the refresher "audit all agents, which is most stale?".

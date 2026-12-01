# IMPLEMENT: install the AI workflow kit into this repository

## Prompt to paste into Claude Code (in the target repo)

```
Install the AI workflow kit from https://github.com/Franciscuo/ai-workflow-kit into this repository.
Clone it outside this repo (for example into your scratchpad), read its IMPLEMENT.md completely
before doing anything, then follow it phase by phase. Stop at every gate it defines.
Use subagents where the guide says to. Do not skip the verification phase.
```

`<KIT>` below means the folder where you cloned the kit.

The human does nothing else by hand. You create `kit.env` yourself in Phase 0.

---

You are installing a working setup made of domain subagents, skills, slash commands, a worklog and hooks. The pieces reference each other by name and path. A half-installed kit is worse than none, because the commands will tell the model to consult agents that do not exist. The definition of done is at the bottom; `scripts/verify.py` checks most of it mechanically.

Read `README.md` in the kit first for the map of how the pieces connect.

## Non-negotiable rules for you, the implementer

1. **Every fact in an agent or skill comes from code you read in this repo.** File paths, function names, log strings, config keys, error codes. Never from memory, never from the kit's examples. If you cannot verify it, leave it out or mark it `UNVERIFIED`.
2. **No placeholder survives.** The scaffold leaves `<<FILL: ...>>` markers. `verify.py` fails while any remain.
3. **English everywhere** in files you write.
4. **No secrets** in any file: no tokens, no keys, no `export AWS_...` permission entries in `settings.local.json`. Permission allowlists hold command shapes, never credential values.
5. **One heavy process at a time.** Never run the full test suite or a repo-wide build to verify the kit. The kit does not change product code.
6. **Gates.** Every place this guide says STOP, present what you have and wait for the human's explicit answer.
7. **Comments in hook scripts say what the code does.** Two lines max.

## Phase 0: Preconditions and decisions (one gate)

Check, and report any failure:

- `git status --porcelain` is clean, and the current branch is not protected. Create `chore/ai-workflow-kit` from the main branch.
- `gh auth status` succeeds. `jq` and `python3` exist.
- The `feature-dev` and `code-review` plugins are installed (look for `feature-dev:feature-dev` and `code-review:code-review` in your skill list). If missing, ask the human to install them with `/plugin`; the build and review commands depend on them.
**Create `kit.env` yourself.** Copy `<KIT>/kit.env.example` to `<KIT>/kit.env` (or to the scratchpad if the kit folder is read-only) and fill every value from the repo, not from the human:

- `PREFIX`: a short lowercase name from the repo or product name. `ORG_NAME`: the product name from the README.
- `REPO_SLUG`: from `git remote get-url origin`. `MAIN_BRANCH`: from `git symbolic-ref refs/remotes/origin/HEAD`.
- `PROTECTED_BRANCHES`, `BRANCH_PREFIXES`: from branch-protection rules, commitlint or husky config, CI triggers, and existing branch names (`git branch -r`).
- `PROD_TAG_PATTERN`: from `git tag --sort=-creatordate | head`; empty if there are no release tags.
- `TRACKER` and `TRACKER_CREATE_MATCHER`: from the MCP servers in your tool list (Atlassian → jira, Linear → linear, neither → github). `TRACKER_SITE`, `TRACKER_PROJECTS`: from the MCP (list accessible projects) or issue keys in recent commit messages (`git log --oneline -200`).
- `DOCS_TOOL`, `DOCS_SPACE`: Confluence or Notion if their MCP is connected, otherwise `repo` with `docs/`.
- `SENSITIVE_DATA`: from the domain (health → patient identifiers; finance → account numbers; default: customer names, emails, phones, ids).
- `TEST_ONE_FILE_CMD`, `TEST_ONE_FILE_PROOF`: from the test runner config and `package.json` / `Makefile` / `pyproject.toml`.
- `SOURCE_GLOB`, `SOURCE_EXTS`, `FORMAT_FILE_CMD`, `LINT_FILE_CMD`: from the formatter and linter config and the lint-staged config if present.

Check that the tracker MCP (or `gh`) and the docs MCP respond to one read call.

Then present the filled `kit.env` to the human together with ONE question, with your recommendation first:

> **Where should the team-shared tooling live?**
> 1. **Committed to the main branch (recommended).** Agents, skills, commands, hook scripts and `.claude/settings.json` are versioned and reviewed like code. Personal files (`CLAUDE.local.md`, worklog, `settings.local.json`, agent memory, specs) are gitignored.
> 2. **Local only.** Nothing is committed on any branch. Every kit path is listed in `.git/info/exclude`, and the team hooks go into `settings.local.json`. Back up `.claude/` yourself; `git clean -fdx` deletes it.

Why this matters: the original setup kept its tooling committed on one long-lived branch and excluded everywhere else. Every checkout of another branch silently deleted the agents from disk, and the exclude rule hid that they were gone. Weeks passed with commands telling the model to consult agents that did not exist. Untracked files are never touched by a checkout, so option 2 is safe as long as no branch ever commits them; `verify.py` checks that. Never use "committed on one side branch, excluded on the rest".

Record the answer in `kit.env` as `TOOLING_POLICY=committed` or `TOOLING_POLICY=local`, apply any `kit.env` corrections the human gives, and continue. STOP until answered.

## Phase 1: Scaffold

```bash
python3 <KIT>/scripts/scaffold.py <KIT>/kit.env .
```

It copies `templates/` into the repo, substitutes the `{{VARIABLES}}` from `kit.env` in file contents and paths (including the install commit and timestamp), marks hook scripts executable, copies `kit.env` to `.claude/kit.env`, and appends the personal paths to `.gitignore` (policy `committed`) or every kit path to `.git/info/exclude` (policy `local`). It never overwrites an existing file; it prints `SKIP <path>` instead. Merge those by hand: an existing `CLAUDE.md` or `.claude/settings.json` gets the kit's sections added, not replaced.

Then run `python3 <KIT>/scripts/verify.py .`. Expect only `<<FILL>>` errors at this point.

## Phase 2: Project instructions

- `CLAUDE.md` (team, committed): fill every `<<FILL>>` by reading the repo: real commands from `package.json` / `Makefile` / `pyproject.toml` / CI workflows, the architecture as it is, the module list, conventions enforced by lint config. Keep the "AI tooling" section the scaffold added; it tells teammates what the agents and commands are.
- `CLAUDE.local.md` (personal, ignored): fill the bounded single-test command and the resource limits. Ask the human only if the repo has no obvious single-test command.

## Phase 3: Map the modules (one gate)

A domain agent owns one **deployable unit or one bounded domain**, not one folder. Find them from:

- deploy config (CI deploy matrices, Dockerfiles, serverless/terraform modules, `project.json` / workspace manifests),
- top-level app directories and the libraries only they import,
- the infra module that provisions each unit.

Produce a table: proposed agent name (`{{PREFIX}}-<module>`), one-line domain, `watched_paths` (git pathspecs, quoted, relative to repo root, including its infra and generated spec files), approximate size (`git ls-files <paths> | wc -l`), and owner team if known. Add rows for any knowledge-scoped expert (a framework that many modules use, triggered by imports) and any read-only debugger the human wants.

Aim for 4 to 12 agents. Merge tiny modules; split a module only when two parts deploy separately. STOP and get the list approved.

## Phase 4: Write the domain agents (parallel subagents)

For each approved row, dispatch one subagent (`general-purpose`), all in one message so they run in parallel. Give each one:

- the absolute path of `<KIT>/authoring/domain-agent.md` (template + authoring rules) and tell it to read that file first,
- the agent name, domain line, `watched_paths`, and the repo root,
- the instruction: "Write `.claude/agents/<name>.md` following the template. Every literal you quote (path, function, log string, config key, error code, env var) must be grepped in the repo before you write it. Fill `x-{{PREFIX}}-meta` with `last_verified_sha: $(git rev-parse HEAD)`, `last_verified_at: $(date -u +%Y-%m-%dT%H:%M:%SZ)`. Return the file path, its size in KB, and the 5 most important footguns you found, each with the file that proves it."

When they return:

1. Read each agent's footgun list and spot-check two literals per agent yourself with `rg -F`.
2. Create `.claude/agent-memory/<name>/MEMORY.md` with one line: `# <name> memory (index; one line per note file)`. An agent memory folder without `MEMORY.md` never gets its notes injected.
3. Check the description field of each agent: it must say when to use it, when NOT to use it, and name the paths it owns. That field is the only thing the model sees when choosing a subagent.

## Phase 5: Write the skills

Use `<KIT>/authoring/skills.md`. Two skills, both carrying `metadata.x-{{PREFIX}}-meta`:

- `{{PREFIX}}-reuse`: inventory the shared building blocks the repo already ships (validation pipes, guards, decorators, error helpers, response wrappers, query parsing, date/time helpers, storage clients, test harnesses, logger). For each: what it is for, its import path, and one real caller to copy. Find them by searching the shared libraries' barrel exports and counting importers. Include the 60-second check commands adapted to this repo.
- `{{PREFIX}}-database`: the schema source of truth, how migrations are created and how (and whether) they are applied in each environment, how to read non-local data safely and read-only, and the invariants that bite (missing foreign keys, partial indexes only in migration SQL, JSON columns without validation, id formats). Skip this skill only if the repo has no database; then delete its references from `build.md`.

## Phase 6: Adapt commands and hooks

The scaffold already substituted the variables. Now:

- `ticket.md`, `docs.md`: keep only the adapter rows for the tracker and docs tool in `kit.env`; delete the others. Confirm the MCP tool names exist in your tool list (exact names, including the server prefix).
- `build.md`: confirm the branch naming matches `{{BRANCH_PREFIXES}}` and any commit-lint rule (read `commitlint.config.*`, `.husky/`, CI). Confirm the PR body sections suit the team; keep the six-section default unless a PR template exists in `.github/`, in which case use the template's sections.
- `review.md`: replace `{{REPO_SLUG}}` checks; confirm the CLAUDE.md compliance reviewer reads the right files.
- `.claude/hooks/test-guard.sh`: set the runner pattern and the banned flags for this repo's test runner (the file has worked examples for jest, nx, pytest, go). If the suite is cheap, delete the hook and its settings entry.
- `.claude/hooks/format-lint.sh`: point it at the repo's formatter and linter for one file. It must never block (always `exit 0`).
- The worklog hooks need no change.

## Phase 7: Verify (do not skip)

1. `python3 <KIT>/scripts/verify.py .` prints `0 errors`. Warnings each get a one-line decision.
2. Hook smoke tests, from the repo root:
   ```bash
   echo '{}' | .claude/hooks/worklog-prompt.sh; echo "exit=$?"
   echo '{"stop_hook_active":false}' | .claude/hooks/worklog-stop.sh; echo "exit=$?"
   echo '{"tool_name":"mcp__x__createJiraIssue"}' | .claude/hooks/worklog-flag.sh
   echo '{"stop_hook_active":false}' | .claude/hooks/worklog-stop.sh   # must print decision:block
   .claude/hooks/worklog-saved.sh
   echo '{"stop_hook_active":false}' | .claude/hooks/worklog-stop.sh   # must print nothing
   echo '{"tool_input":{"command":"<a banned test command>"}}' | .claude/hooks/test-guard.sh  # must deny
   ```
3. Ask one domain agent a question whose answer you can check in code ("which file registers the handlers, and what happens on a failure in X?"). Its answer must cite real paths.
4. Invoke `{{PREFIX}}-agent-refresher` in report mode: "audit all agents, report only". Every agent must show 0 commits in scope and 0 phantom claims. A phantom claim here means a domain agent invented or misquoted something; fix it now.
5. Run `/worklog save` once to create the first topic file and `INDEX.md` line for this install.

## Phase 8 (optional): Codex mirror

Only if the team also uses OpenAI Codex. Run `python3 <KIT>/scripts/sync-codex.py .`. It generates `.codex/agents/*.toml` from `.claude/agents/*.md` and symlinks `.agents/skills/<name>` to `.claude/skills/<name>`. It does not search and replace the word "claude" in bodies; the original setup did that and broke every path (`.Codex/agents`). Re-run it after every agent refresh.

## Phase 9: Commit and report (one gate)

- Policy `committed`: stage explicit paths only (`.claude/agents .claude/skills .claude/commands .claude/hooks .claude/settings.json .claude/kit.env CLAUDE.md .gitignore`), never `git add -A`. Show `git status` and `git diff --cached --stat`. STOP for approval, then commit (`chore: add AI workflow tooling`, or the repo's convention) and open a PR with `gh pr create`. Never merge.
- Policy `local`: nothing to commit. Show the symlink list and the exclude lines.

Final report to the human, short:

- agents created (name, size, top footgun each),
- skills created,
- commands available (`/{{PREFIX}}:ticket`, `/{{PREFIX}}:build`, `/{{PREFIX}}:review`, `/{{PREFIX}}:docs`, `/{{PREFIX}}:refresh-agents`, `/total-build`, `/worklog`),
- verify output and anything left UNVERIFIED,
- what the human must do: restart Claude Code so new agents load; run `/{{PREFIX}}:refresh-agents` after big merges.
- optional next step: the discovery module (`DISCOVERY.md`) for deciding what to build before `/{{PREFIX}}:build`: wayfinder maps, grilling, prototypes, and the planner review.

## Definition of done

- [ ] `verify.py` reports 0 errors.
- [ ] Every agent: frontmatter `name` equals filename, description says when to use and when not to, `model`, `memory: project`, `x-{{PREFIX}}-meta` with a SHA that exists and `watched_paths` that each match at least one tracked file.
- [ ] Every agent memory folder has a `MEMORY.md`.
- [ ] Every `{{PREFIX}}-*` skill has `metadata.x-{{PREFIX}}-meta`.
- [ ] Every agent and skill name referenced in a command, agent or skill exists.
- [ ] No dangling symlinks under `.claude/`.
- [ ] Hook smoke tests behave as listed in Phase 7.
- [ ] Refresher report: zero drift, zero phantom claims.
- [ ] No secrets in any settings file.
- [ ] The tooling survives `git checkout <another branch> && git checkout -`: the agent files are still on disk afterwards. Test it.

## Lessons from the original setup (each one cost real time)

| What went wrong | What the kit does instead |
| --- | --- |
| Tooling committed on one branch and excluded elsewhere vanished on checkout. | Phase 0 policy; `verify.py` errors if a local-policy `.claude/agents` is tracked on any branch; the branch-switch test in the definition of done. |
| A refresh command with a hardcoded agent list skipped a new agent for two months. | Every command derives the list with `ls .claude/agents/`. |
| `watched_paths` with `**` were expanded by zsh before git saw them, so every refresh reported "0 changed". | The refresh command builds a quoted array, and treats "zero drift everywhere" as suspicious until one known change is confirmed. |
| Skill symlinks pointed at a folder someone deleted; three skills silently stopped loading. | `verify.py` fails on dangling symlinks. |
| A Codex mirror made by replacing "claude" with "Codex" broke every path. | `sync-codex.py` copies bodies verbatim. |
| The worklog went six weeks without a save because the hooks only fire on a commit or a new ticket. | The prompt hook adds a daily nudge when the tree is dirty and nothing was saved that day. |
| An agent memory folder without `MEMORY.md` never had its notes injected. | Phase 4 creates the index file; `verify.py` checks it. |
| The auto-memory index grew past its size limit and its last lines were cut off. | `CLAUDE.local.md` caps index lines at about 150 characters; `verify.py` warns at 20 KB. |
| A test filter flag was renamed by the runner and silently ignored, so a "single test" ran the whole project and exhausted memory. | `test-guard.sh` denies the known-bad shapes and tells the model to check the "1 suite" line. |
| Temporary cloud credentials ended up in `settings.local.json` as permission entries. | Rule 4; `verify.py` greps for key-shaped strings. |
| Worklog state lived under `CLAUDE_PROJECT_DIR`, so a session in a git worktree would have written it into the worktree and lost it on removal. | The hooks resolve the main checkout with `git rev-parse --git-common-dir` and key `.last-head` per worktree. |

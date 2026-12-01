# DISCOVERY: install the discovery module (decide what to build before building it)

## Prompt to paste into Claude Code (in the target repo)

```
Install the discovery module of the AI workflow kit from https://github.com/Franciscuo/ai-workflow-kit into this repository.
Clone it outside this repo (for example into your scratchpad), read its DISCOVERY.md completely
before doing anything, then follow it phase by phase. Stop at every gate it defines.
Use subagents where the guide says to. Do not skip the verification phase.
```

`<KIT>` below means the folder where you cloned the kit. `<prefix>` is `PREFIX` from `.claude/kit.env`.

---

The base kit (`IMPLEMENT.md`) covers **building**: domain agents, `/<prefix>:ticket`, `/<prefix>:build`, review, docs, and the worklog with its hooks. This module adds the part that comes **before** a build: turning a loose idea into decisions. That means grilling, prototypes, research, a domain glossary, and a map of decision tickets in the tracker. It is the setup one developer used daily on a product repo, built on [mattpocock/skills](https://github.com/mattpocock/skills) (MIT; see `THIRD_PARTY_NOTICES.md`).

## What it adds

| Piece | Kind | What it does |
| --- | --- | --- |
| `wayfinder` | skill, started by hand only | Charts a big, foggy effort as a **map** issue in the tracker. Its **decision tickets** are sub-issues, typed `wayfinder-research / -grilling / -prototype / -task` and wired with "blocks". It resolves one ticket per session. **Every tracker write is shown first and waits for a yes.** |
| `TRACKER.md` | skill file | The operations wayfinder uses: map, tickets, blocking, claim, frontier and resolve. Each tracker has its own adapter (Linear, Jira or GitHub Issues), and the scaffold installs only the one named in `TRACKER`. |
| `kicker` | skill | Given a ticket, reads its label and names the route: research, grilling, prototype, task, `/wayfinder` for an open map, or `/<prefix>:build` for a finished map or build work. It recommends only. It never claims the ticket or starts the command. |
| `ticket-shape` | skill | How every ticket body is written. Decisions use the Question shape. Bugs, stories and tasks use the Default shape. "Put it to the test" tasks use the Hypothesis shape. The base `/<prefix>:ticket` follows it when it is installed. |
| `grilling` | skill (Pocock) | One question at a time through `AskUserQuestion`, a recommended answer first, and previews built from real measured data. |
| `domain-modeling` | skill (Pocock) | Keeps `CONTEXT.md` (the glossary) and `docs/adr/` current while decisions are made. |
| `research` | skill (Pocock) | A background agent reads primary sources and returns a cited note. The note is saved under `docs/research/`. |
| `prototype` | skill (Pocock) | Throwaway code in `prototypes/<ticket-key>/` that answers ONE question. `LOGIC.md` is a pure state machine behind a tiny terminal UI. `UI.md` is 3–5 structurally different variants behind `?variant=` with a floating switcher. It never changes production code. |
| `claude-handoff` | skill (Pocock) | Hands the current conversation to a fresh background agent with a summary. Useful when a map ticket outgrows its session. |
| `record` | skill | Where everything already decided or measured lives, and the order to search it before investigating anything. |
| `<prefix>-product` | advisory agent | The product's decided record: thesis, non-goals, principles, decisions with reasons, phases. |
| `<prefix>-platform-expert` | advisory agent | What `PLATFORM` does. Each claim is tagged [D] documented, [M] measured (version and date), or [C] seen in this repo's code. |
| `/<prefix>:planner` | command | The two advisory agents review a spec independently, then cross-examine each other. The verdict is SOUND, NEEDS ANSWERS or HAS PROBLEMS. |

Changes to the base kit. All are guarded, so a repo without the module behaves exactly as before:
- `/<prefix>:build` Step 1 handles discovery issues. A decision ticket goes back to the developer with a pointer to `kicker`. An open map goes back with a pointer to `/wayfinder`. A finished map becomes the input, and its decisions become the spec's "Decisions (from map)" section.
- `/<prefix>:build` Phase 4 runs `/<prefix>:planner` on the spec before the spec gate. It does this only for medium or large specs, or when the developer asks.
- `/<prefix>:ticket` writes bodies in the `ticket-shape` shapes.
- `/<prefix>:review` and `/<prefix>:refresh-agents` recognise advisory agents, which have no code to watch.

## How it connects to the base kit

```
loose idea
  └─ /wayfinder ── STOP: drafted map + tickets → yes → created in the tracker
       │   one ticket per session; kicker names the route:
       │     research  → research skill / <prefix>-platform-expert   (findings returned as text)
       │     grilling  → grilling + domain-modeling
       │     prototype → prototype: LOGIC.md or UI.md, in prototypes/<ticket-key>/
       │     task      → a checklist the developer runs (always human)
       │   STOP: resolution comment + close + map line + repo files → yes → written
       │   repo files (CONTEXT.md, docs/adr/, docs/research/, prototypes/) are committed on discovery/<map-key>
       ▼
  map done → STOP → one PR from discovery/<map-key>
  └─ /<prefix>:build <map>                       (base kit)
       decisions from the closed tickets → spec "Decisions (from map)"
       → /<prefix>:planner (medium/large specs)  ← this module
       → spec gate → implementation (the prototype's winner is rewritten properly here) → code gate → PR → review loop
```

## Rules for you, the implementer

Same as `IMPLEMENT.md`: facts come from code you read, no placeholder survives (`<<FILL` markers make `verify.py` fail), English everywhere, no secrets, and STOP at every gate. Plus:

1. **Keep the attribution line** at the bottom of `grilling`, `domain-modeling`, `research`, `prototype`, `wayfinder` and `claude-handoff`, and keep `.claude/skills/THIRD_PARTY_NOTICES.md`. `verify.py` fails without them.
2. **No tracker write without a yes.** That includes labels. The only exception is the throwaway issue in Phase 2, and only after asking.
3. **The developer answers for the product.** Fill `<prefix>-product` by grilling them. Never fill it from guesses, or from the README alone.
4. **A subagent cannot ask the developer anything.** Any question a template wants asked is asked in this session, before the subagent is dispatched, and the answer goes into its prompt.

## Phase 0: Preconditions and values (one gate)

- **The base kit is installed**: `.claude/kit.env`, `.claude/commands/<prefix>/build.md` and `.claude/agents/<prefix>-agent-refresher.md` exist. If not, run `IMPLEMENT.md` first. `scaffold.py --module discovery` refuses to run without them.
- **The working tree is clean.** One exception: a `.claude/kit.env` that a base install left untracked (older kit versions did not commit it). It goes into this branch's commit.
- Create `chore/ai-workflow-discovery` from the main branch, or reuse the base install's branch if its PR is still open.
- The tracker MCP (or `gh`, for GitHub) answers one read call. `TRACKER` must be `linear`, `jira` or `github`.
- Fill three values from the repo, in a working copy of `.claude/kit.env`:
  - `TRACKER_KEY`: the key prefix **including its separator**, as written before the number. Use `ENG-` on Jira or Linear (from recent commits or issues, `git log --oneline -200`), and `#` on GitHub.
  - `TRACKER_TEAM`: the Linear team, the Jira project key, or `owner/repo` on GitHub. Wayfinder maps live there.
  - `PLATFORM`: the external system the product depends on most. Find it from the dependencies, SDK clients, env var names and the biggest integration folder. No quotes. If the product is built on Claude Code itself, `PLATFORM=Claude Code`.

Present the three values with one question: **"Is `PLATFORM` right, or is there a second platform that deserves its own expert?"** One expert is the default; a second is a copy of the same template. STOP until answered.

## Phase 1: Scaffold

```bash
python3 <KIT>/scripts/scaffold.py <working kit.env> . --module discovery
```

The script:
- copies the module;
- installs only `TRACKER-<TRACKER>.md`, renamed to `TRACKER.md`;
- fills the module keys in `.claude/kit.env`;
- writes `.claude/discovery.manifest`, the list of files it wrote, which `verify.py` reads;
- follows the tooling policy.

It never overwrites a file. Then:

- **`SKIP .claude/skills/<name>/ (the repo already has this skill)`** means the whole folder was left untouched. STOP and ask which one wins. To take the kit's version, the developer moves theirs aside and you re-run the script. Never merge two skills with the same name.
- **`SKIP .claude/commands/<prefix>/build.md`** (or `ticket.md`, `review.md`, `refresh-agents.md`) is expected, because the base installed them. If they came from an older kit, they lack the discovery hooks. Diff each one against `<KIT>/templates/.claude/commands/{{PREFIX}}/` and merge the paragraphs that mention the discovery module, `ticket-shape` or advisory agents. `verify.py` checks that `build.md` has its hooks.
- Add the module to the "AI tooling" section of `CLAUDE.md`: `/wayfinder`, `kicker`, `/<prefix>:planner`, the two advisory agents, and one line saying that wayfinder writes to the tracker only after a yes.

Run `python3 <KIT>/scripts/verify.py .`. At this point the only errors should be `<<FILL>>` markers in the new files.

## Phase 2: The tracker (one gate)

Open `.claude/skills/wayfinder/TRACKER.md` and follow its "One-time setup".

1. **List the labels that exist.** Show the developer the `wayfinder-*` labels you would create, and create them only after a yes.
2. **Measure the five operations once**: create a parent and a child, attach the child, link "blocks", read it back with relations, claim it, comment, and close. Run them on a throwaway issue, in a sandbox team or project if one exists, and ask before creating it.
   - Write what you measured and the date into `TRACKER.md`, replacing each `<<FILL: verify …>>`. The Jira and GitHub adapters were designed, not measured; this is where they become true for this repo.
   - Linear issues cannot be deleted through the MCP, so set the throwaway to Canceled. Never set a milestone on it.
3. STOP and show the measured table before continuing.

## Phase 3: The advisory agents

1. **Ask first, in this session**: "Which parts of PLATFORM does this product depend on (APIs, webhooks, limits, auth, SDK)?" A subagent cannot ask.
2. Run these two in parallel:
   - **`<prefix>-platform-expert`**, filled by one `general-purpose` subagent. Give it the absolute path of `.claude/agents/<prefix>-platform-expert.md`, `PLATFORM`, the developer's answer from step 1, and the repo root. Instruction: "Fill this agent from PLATFORM's official docs and from how this repo uses it. Tag every claim [D] documented (with the URL), [M] measured (only if you reproduced it: version and date), or [C] observed in this repo's code (path:line). List what is still unmeasured. Remove every <<FILL>> comment. Return the file path and the five claims a reviewer most needs, with their tags."
   - **`<prefix>-product`**, filled in this session with the developer (HITL). Grill them with the `grilling` skill, one question at a time. Use what the README, docs and tracker already say as your recommended answers. Cover the thesis, who it is for, non-goals, principles, decisions already made (each with its reason), phases and where to stop, what is out of the MVP, and open questions. Write the answers into the body as they are decided: the body is the record, never a pointer to a document.
3. Create `.claude/agent-memory/<agent>/MEMORY.md` for both, with one line: `# <agent> memory (index; one line per note file)`.

## Phase 4: The skills

- **`record`**: fill the stores table with this repo's real places and the order to search them: the tracker, `docs/` or the docs tool from `DOCS_TOOL`, `.claude/agents/`, `.claude/specs/`, `.claude/worklog/`, the `discovery/*` branches, and the transcripts. The "measured" and "decided" tables start empty.
- **`research`**: confirm `docs/research/`, or the repo's existing convention.
- **`prototype/LOGIC.md`**: name the one command that runs a script in this repo (`npx tsx`, `python`, `bun`, …).
- **`prototype/UI.md`**: name the routing convention, and the host-page spot where the switcher mounts in non-production builds. If the repo has no UI, keep the file and write that UI prototypes do not apply here.
- **`/<prefix>:planner`**: point "Which phase" at the phase list in `<prefix>-product`. If the product has no phases, delete that bullet.
- **`domain-modeling`**: nothing to fill. It creates `CONTEXT.md` and `docs/adr/` the first time a term or decision is settled, on the discovery branch.

## Phase 5a: Verify now (do not skip)

1. `python3 <KIT>/scripts/verify.py .` prints `0 errors`. Give each warning a one-line decision.
2. In the scratchpad, run a toy LOGIC prototype with its one command and check that it starts and prints its first frame (state on top, keys below). Then delete it. You cannot press keys in it from here.
3. Run the branch-switch test from `IMPLEMENT.md`: after `git checkout <another branch> && git checkout -`, the new skills and agents are still on disk.

## Phase 5b: Verify after a restart

New agents and skills load only when a session starts. Tell the developer to restart Claude Code and paste: `Run Phase 5b of <KIT>/DISCOVERY.md`. In the new session:

1. Run `kicker` on one real open issue. It names a route, and it does not claim the issue: check that the status and labels are unchanged.
2. Run `/<prefix>:planner` on a ten-line sample spec in the scratchpad. Check that both agents ran, that there was a cross-examination round, and that there is a verdict.
3. Ask `<prefix>-platform-expert` one question about PLATFORM itself. The answer should carry tags, with a doc URL for [D].
4. Run `<prefix>-agent-refresher` with "audit all agents, report only". The two advisory agents should be listed as advisory, with no diff and no phantom claims.

## Phase 6: Commit and report (one gate)

- **Policy `committed`**: stage explicit paths only:
  - `.claude/skills/{grilling,domain-modeling,research,prototype,claude-handoff,wayfinder,kicker,ticket-shape,record}`
  - `.claude/skills/THIRD_PARTY_NOTICES.md`
  - `.claude/agents/<prefix>-product.md` and `.claude/agents/<prefix>-platform-expert.md`
  - `.claude/commands/<prefix>/planner.md`
  - `.claude/discovery.manifest` and `.claude/kit.env`
  - `CLAUDE.md`, plus any base command you merged hooks into

  Show `git diff --cached --stat`. STOP for approval, then commit (`chore: add AI discovery workflow`) and open a PR. Never merge.
- **Policy `local`**: nothing to commit. Show the exclude lines.

Report back briefly:
- what was installed;
- the tracker table you measured;
- anything still UNVERIFIED;
- the first real use: `/wayfinder <the next big loose idea>`, or "let's do <KEY>123" on a decision ticket (kicker routes it);
- whether Phase 5b has run yet.

Save the install to the worklog (`/worklog save`).

---
description: "Stress-test a plan before anyone builds it. Runs {{PREFIX}}-product and {{PREFIX}}-platform-expert independently first, then cross-examines them against each other's findings over up to three rounds, and returns one of three verdicts: sound, needs answers, or has problems. It reviews plans; it does not write them."
argument-hint: '<a plan: inline text, or a path to a plan file>'
---

<!-- <<FILL: delete this comment once done.
In Round 0, point "Which phase" at the project's real roadmap / phase document (the `record` skill names where it lives). If the project has no phases, delete that bullet and the Phase line in the report. -->

You are running the `/{{PREFIX}}:planner` review on behalf of a developer.

Their input is: `$ARGUMENTS`

If `$ARGUMENTS` is empty, stop immediately and print:

```
Usage: /{{PREFIX}}:planner <a plan — inline, or a path to a file>

Examples:
  /{{PREFIX}}:planner .claude/specs/<branch>.md
  /{{PREFIX}}:planner <one paragraph describing what will be built and how>

Two reviewers argue about it: {{PREFIX}}-product (is this the right thing) and
{{PREFIX}}-platform-expert (will {{PLATFORM}} actually do this). You get one of:
  SOUND           — build it
  NEEDS ANSWERS   — questions only you can answer
  HAS PROBLEMS    — it contradicts the record, or a claim it rests on is shown wrong
```

This command **reviews** plans. It does not write them — that is feature-dev inside `/{{PREFIX}}:build` Step 4, which writes `.claude/specs/<branch>.md` (local to the developer's checkout, never a tracker document) — and it does not implement them.

**When it runs.** `/{{PREFIX}}:build` calls it only when the spec's "Estimated complexity" is medium or large, or when the developer asks. Run it standalone on any plan, any time.

---

## Round 0: Normalise the plan

Read it (fetch the file if given a path) and restate it in a form both reviewers can attack. If the plan is vague, say so now rather than reviewing a guess.

Extract and state explicitly:

- **Goal** — one sentence.
- **Which phase** it belongs to, per the project's roadmap (the `record` skill names where it lives). A plan that skips a phase is itself a finding.
- **What changes** — files, endpoints, contracts, screens.
- **What it assumes** — every load-bearing claim, especially about what {{PLATFORM}} does. This list is the main input to the platform reviewer.

Also check the plan's *shape*: does it have a goal, a file map, right-sized tasks with independently testable deliverables, and stated global constraints? A plan can be perfectly on-thesis and still be unbuildable because it is one giant undifferentiated task. Report shape problems separately from content problems — they have different fixes.

## Round 1: Independent review, in parallel, no cross-talk

Spawn both reviewers **at the same time, each blind to the other**. This ordering is deliberate: if one sees the other's findings first, it anchors on them, and you get agreement that looks like corroboration but is not.

Use the `Agent` tool.

**`{{PREFIX}}-product`** — ask for:
- Verdict: on-thesis / off-thesis / cannot tell.
- Does it contradict a non-goal, a principle, or a decision already made? Name which.
- Is it in the right phase, and does it put building before seeing (writing code before the user can observe the outcome)?
- What is missing from a product view — a state that has no screen, an outcome the user cannot observe.
- **Questions for the platform reviewer**, if any.
- **Questions for the developer** — things only they can answer.

**`{{PREFIX}}-platform-expert`** — ask for:
- Verdict: the platform does this / does not / needs measuring.
- For every assumption from Round 0: is it **[D]** documented, **[M]** measured, **[C]** observed in this repo's code (how the repo uses {{PLATFORM}}, not what {{PLATFORM}} guarantees), or none of these? None is a finding on its own.
- What will fail *silently* — the most expensive class of bug, because nothing reports it.
- Cheaper or more reliable mechanism available?
- **Questions for the product reviewer**, if any.
- **Questions for the developer**.

Each returns: verdict, findings ranked by severity, and its questions. Findings must cite a source — a doc line, a measured result, a decision. **An uncited finding is an opinion and is labelled as one.**

## Round 2: Cross-examination

Spawn both again. Each now receives:

- its own Round 1 output,
- the other's full findings,
- the other's questions **addressed to it**.

Each must:

1. **Answer** the questions put to it, from its own domain.
2. **Say which of the other's findings it accepts**, and which it disputes — with a reason, not a vibe.
3. **Revise its own findings** in light of what it learned. Withdrawing a finding is a good outcome, not a loss.

The most valuable thing this round produces is the finding neither reviewer could have reached alone: a product decision that is fine in principle and impossible on this platform, or a platform capability that is real but would build the wrong product.

## Round 3: Only if something is still open

Run a third round **only** for the specific points still in dispute — not the whole plan again. Give both the exact disagreement and ask each to argue its side and state what evidence would change its mind.

**Stop at three rounds. Do not force agreement.** Easy questions converge in round 1; genuinely hard ones may not converge at all, and a manufactured consensus is worse than an honest split because it hides the decision from the person who should be making it. If they still disagree, that is the output: name the crux in one sentence, give both positions with their reasons, and hand it to the developer.

Stop early when: both reviewers agree, or a round produces nothing new. Repetition is a termination signal.

## Round 4: Judge and verdict

You are the judge. You did not review; you weigh what the reviewers produced.

- **Weight the platform reviewer on facts, the product reviewer on direction.** Each is authoritative in its own lane and merely opinionated outside it.
- **Treat every finding as a claim, not a fact.** Check the load-bearing ones against the source yourself. A confident reviewer can be wrong, and a plan changed on a wrong report is worse than the original.
- **Flag one class above everything else: an assumption that is documented but never measured.** Designs get built on documented limitations that turn out not to exist, and on documented mechanisms that never fire in practice. List each [D]-only claim the plan rests on as a risk tagged **unmeasured**, with the experiment that would settle it. On its own it makes the verdict at most NEEDS ANSWERS ("accept the risk, or run the experiment first?"), never HAS PROBLEMS.

Then pick exactly one:

| Verdict | When | What the developer gets |
| --- | --- | --- |
| **SOUND** | No blocking findings. Assumptions are [M] or [D+M], or their unmeasured risk is stated and already accepted. | Build it. Plus any non-blocking notes. |
| **NEEDS ANSWERS** | Nothing is wrong, but questions remain that only the developer can answer — including whether to accept an unmeasured risk. | The questions, one at a time, each with options and a recommendation. |
| **HAS PROBLEMS** | It contradicts the record, a claim it rests on is shown wrong by a source, or the reviewers found a real conflict. An unmeasured claim alone is never enough. | Each problem, its source, and the smallest change that would fix it. |

A plan can be **on-thesis and still have problems**, or **off-thesis and technically flawless**. Say which, separately. Collapsing the two is the most common way this kind of review goes wrong.

## Round 5: Report

```
VERDICT: <SOUND | NEEDS ANSWERS | HAS PROBLEMS>

Plan: <one-line restatement>
Phase: <which, per the project's roadmap>

Product ({{PREFIX}}-product): <verdict, one line>
Platform ({{PREFIX}}-platform-expert): <verdict, one line>

Findings, worst first:
  <severity> <finding> — <source> — <smallest fix>

Assumptions and their standing:
  <assumption> — [D] / [M] / [C] / [D+M] / unmeasured

Unresolved between the reviewers:
  <the crux in one sentence, both positions, what would settle it>

Questions for you:
  <one at a time, with options and a recommendation>
```

If the verdict is SOUND, say so plainly and stop. Do not manufacture findings to look thorough — a review that always finds something teaches the developer to ignore it.

---

## Guard rails

- **This command changes nothing.** No files written, no tickets created, no code. It returns a verdict.
- **Round 1 is blind.** Never show one reviewer the other's output before both have answered independently.
- **Never force convergence.** An honest disagreement, clearly stated, is a valid and useful result.
- **Questions of intent go to the developer, never to a reviewer.** The agents may settle facts between themselves; they may not decide what the developer wants.
- **Every finding cites a source** — a doc line, a measured result, a named decision. Uncited findings are labelled opinion.
- **A documented-but-unmeasured assumption is a stated risk, not a block.** It comes back tagged unmeasured, with the experiment attached, and caps the verdict at NEEDS ANSWERS.
- **Verify a load-bearing finding yourself before acting on it.** Reviewers can be confidently wrong.
- Three rounds maximum. Repetition means stop.
- Do not invent severity to justify the run.

## What this command is NOT

- **Not a plan writer.** `/{{PREFIX}}:build` Step 4 writes the spec, then brings it here.
- **Not a decision finder.** If the way is still foggy (open decisions, not a plan), that is the `wayfinder` skill, which comes first.
- **Not a brainstorm.** If the plan does not exist yet, `grilling` (or `/wayfinder` for something bigger than one session) comes first.
- **Not an implementer.** `/{{PREFIX}}:build` continues to its spec gate after a SOUND verdict.
- **Not a code review.** It reviews the plan, not the diff.
- **Not a rubber stamp.** SOUND is a real outcome and should be reachable, but only when nothing was found.

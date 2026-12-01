---
name: grilling
description: Grill the user relentlessly about a plan, decision, or idea. Use when the user wants to stress-test their thinking, or uses any 'grill' trigger phrases.
---

Interview me relentlessly about every aspect of this until we reach a shared understanding. Walk down each branch of the decision tree, resolving dependencies between decisions one-by-one. For each question, provide your recommended answer.

Ask the questions one at a time, waiting for feedback on each question before continuing. Asking multiple questions at once is bewildering.

If a *fact* can be found by exploring the environment (filesystem, tools, etc.), look it up rather than asking me. The *decisions*, though, are mine — put each one to me and wait for my answer.

Do not act on it until I confirm we have reached a shared understanding.

## Ask with `AskUserQuestion`, and put a real case in every preview

**Every question goes through the `AskUserQuestion` tool, one question per call, with a `preview` on every option.** Prose questions make me hold three hypotheticals in my head and compare them from memory. A preview puts them side by side and I answer in seconds.

Five rules, each of which earned its place in a real grilling:

**1. Measure before you ask.** The facts come first — read the code, run the command, query the API — and the previews are built from what you actually found. A typical case: three options in a ticket about how much test output to show are all unanswerable until two numbers exist (how long a passing run's output is, how long a failing one's is). Nobody can choose well without those, and neither number is in the ticket.

**2. The preview shows the consequence, not the option.** Not "output is truncated" — the actual truncated bytes, at roughly phone width, so I can see the file path cut in half and the verdict missing. Draw the screen, print the real string, show the real poll trace. If the option is about something I will look at, show me what I would look at.

**3. Use real data, never invented data.** Fabricated examples are always tidier than reality and they hide exactly the problem worth finding. Real output is where the surprises are: a *passing* test run that prints the literal string ` 0 fail` can disqualify an option (say, "show the line containing 'fail'") on the spot. An invented example would never have contained that.

**4. Every option states its cost, including the one you recommend.** A preview that only sells is useless. Put the trade in the preview text: *"on a 20-failure run you see the last failure and the count, never the first."* If an option is disqualified by the data rather than by taste, say which — I can argue with taste.

**5. Recommend, and put it first.** Label it `(Recommended)` and lead with it. Then be willing to be wrong: when the developer picks a different option than the recommended one, the *reason* they were right often only surfaces because the previews made the trade concrete. **Say so when that happens** rather than letting a bad framing stand.

Between questions, keep looking things up. A question you can answer yourself is a question you should not be asking — and often half the questions only exist because a lookup between rounds turned up something that changed the shape of the next one.

---

*Adapted from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT, © 2026 Matt Pocock).*

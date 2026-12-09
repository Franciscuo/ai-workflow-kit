#!/usr/bin/env python3
"""Offline check of the poller's routing decision. No network.

The bug this pins: a message addressed to a code with no active run fell
through to the single-run "solo" branch, delivering it to whichever session
happened to be alive instead of refusing.

  python3 test_route.py
"""
import importlib.util
import os
import sys

BASE = os.path.expanduser("~/.claude/total-build")
sys.path.insert(0, BASE)

spec = importlib.util.spec_from_file_location(
    "inbox", os.path.join(BASE, "telegram-inbox.py")
)
inbox = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inbox)

V6 = {"code": "V6", "label": "chat", "message_ids": [191, 195]}
K7 = {"code": "K7", "label": "build", "message_ids": [31]}


def check(text, runs, expect, reply_to=None):
    msg = {"text": text}
    if reply_to is not None:
        msg["reply_to_message"] = {"message_id": reply_to}
    run, body, reason = inbox.route(msg, runs)
    got = (run["code"] if run else None, body, reason)
    assert got == expect, "{!r} -> {!r}, wanted {!r}".format(text, got, expect)


# The regression: "B6" is what Spanish voice transcription returns for a spoken
# "V6", and no run has ever had that code.
check("B6 hola, revisa los archivos", [V6], (None, None, "unknown_code"))
check("B6 hola", [V6, K7], (None, None, "unknown_code"))

# Still routes when the code is real.
check("K7 approved", [V6, K7], ("K7", "approved", "code"))
check("[K7] approved", [V6, K7], ("K7", "approved", "code"))

# Solo still carries an unaddressed message.
check("hola, revisa esto", [V6], ("V6", "hola, revisa esto", "solo"))
check("ship it", [V6, K7], (None, None, "ambiguous"))

# A native reply wins over the leading-code check.
check("B6 approved", [V6], ("V6", "B6 approved", "reply_to"), reply_to=191)

# With nothing running, the no-runs branch still owns the message, so the
# status-query reply keeps working.
check("B6 status", [], (None, None, "no_active_runs"))

# Accepted false positive: a bare letter+digit opener is treated as an address.
# Rejecting costs one resend; the alternative is a silent wrong delivery.
check("S3 bucket is failing", [V6], (None, None, "unknown_code"))

# Not code-shaped, so these are unaffected.
check("S3bucket is failing", [V6], ("V6", "S3bucket is failing", "solo"))
check("hola B6", [V6], ("V6", "hola B6", "solo"))

# The code alphabet no longer emits a letter that Spanish speech collapses.
run_spec = importlib.util.spec_from_file_location(
    "tbrun", os.path.join(BASE, "total-build-run.py")
)
tbrun = importlib.util.module_from_spec(run_spec)
run_spec.loader.exec_module(tbrun)
for letter in "VCZILO":
    assert letter not in tbrun.LETTERS, "{} is still allocatable".format(letter)
assert len(tbrun.LETTERS) * len(tbrun.DIGITS) >= 100


# A code-only reply to your own earlier message routes that earlier message.
# Without this, the code arrives with an empty body and the content is lost.
N8 = {"code": "N8", "label": "chat", "message_ids": [700]}
ME = "111111111"
ALLOWED = {ME}

delivered = []
inbox.load_runs = lambda: [N8]
inbox.deliver = lambda run, body, reason, msg, kind="text": delivered.append(
    (run["code"], body, reason, kind))
inbox.say = lambda *a, **k: None
inbox.call = lambda *a, **k: None
inbox.answer_status = lambda *a, **k: False


def handled(msg):
    delivered.clear()
    inbox.handle("tok", "chat", ALLOWED, dict(msg, message_id=901))
    return delivered[0] if delivered else None


mine = {"message_id": 900, "from": {"id": int(ME)}, "text": "revisa la PR 3392"}
bots = {"message_id": 700, "from": {"id": 222222222}, "text": "stage 3 done"}

assert handled({"from": {"id": int(ME)}, "text": "N8",
                "reply_to_message": mine}) == (
    "N8", "revisa la PR 3392", "self_reply", "text")

# The code with a body of its own is what was typed; the parent is not pulled in.
assert handled({"from": {"id": int(ME)}, "text": "N8 dale",
                "reply_to_message": mine}) == ("N8", "dale", "code", "text")

# A bare code with nothing to fall back on routes nothing rather than an empty body.
assert handled({"from": {"id": int(ME)}, "text": "N8"}) is None

# Replying to one of OUR messages with just the code would echo the bot back at
# the model, so it is refused too.
assert handled({"from": {"id": int(ME)}, "text": "N8",
                "reply_to_message": bots}) is None

print("ok: {} routing cases, 4 self-reply cases, alphabet {} codes".format(
    11, len(tbrun.LETTERS) * len(tbrun.DIGITS)))

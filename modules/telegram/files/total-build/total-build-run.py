#!/usr/bin/env python3
"""Allocate and release /total-build run codes, and keep the poller alive.

  alloc --label "CSP-123 thumbnails"   reserve a free code, print it
  release --code K7                    free the code and delete its state
  clean                                release every code except this session's
  ensure-poller                        start the inbox poller if none is running
  ensure-heartbeat                     start the status heartbeat if none is running
  show                                 list active runs

A code is reserved by creating codes/<CODE> exclusively, so two orchestrators
racing at the same instant cannot land on the same one. The notify hook fills
in runs/<session_id>.json later, because only the hook knows the session id.
"""
import os
import random
import subprocess
import sys
import time

BASE = os.path.expanduser("~/.claude/total-build")
RUNS, CODES, INBOX = (os.path.join(BASE, d) for d in ("runs", "codes", "inbox"))
# I/L/O and 0/1 are excluded because they look alike typed. V/C/Z are excluded
# because the codes are read aloud in Spanish, where V is a homophone of B and
# C and Z both merge with S, so voice transcription returns the wrong letter.
LETTERS = "BDFGHJKMNPQRSTWXY"
DIGITS = "23456789"


def alloc(label):
    os.makedirs(CODES, exist_ok=True)
    codes = [a + b for a in LETTERS for b in DIGITS]
    random.shuffle(codes)
    for code in codes:
        try:
            fd = os.open(os.path.join(CODES, code), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            continue
        with os.fdopen(fd, "w") as fh:
            fh.write("reserved {}\n{}\n".format(int(time.time()), label))
        # Start the inbox empty. Orchestrators tail from line 1 to catch messages
        # sent while nothing was listening, so a stale file replays into a run
        # that never received it.
        os.makedirs(INBOX, exist_ok=True)
        open(os.path.join(INBOX, code + ".jsonl"), "w").close()
        return code
    raise SystemExit("no free run codes (all {} in use)".format(len(codes)))


def release(code):
    import json
    # Before the run file goes, or the status message stands at "working" forever.
    subprocess.run(
        ["python3", os.path.join(BASE, "status-heartbeat.py"), "--finalize", code],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False,
    )
    removed = []
    for name in os.listdir(RUNS) if os.path.isdir(RUNS) else []:
        path = os.path.join(RUNS, name)
        try:
            if json.load(open(path)).get("code") == code:
                os.remove(path)
                removed.append(name)
        except (OSError, ValueError):
            pass
    for path in (os.path.join(CODES, code), os.path.join(INBOX, code + ".jsonl")):
        try:
            os.remove(path)
            removed.append(os.path.basename(path))
        except OSError:
            pass
    print("released {}: {}".format(code, ", ".join(removed) or "nothing to remove"))


def clean():
    """Release every reserved code except this session's.

    Stale runs are not harmless clutter: once more than one is active the poller
    stops routing plain messages and answers "Which run?" instead, so a fresh
    session inherits a chat it cannot talk to without typing a code every time.
    Iterates codes/ as well as runs/ because alloc() reserves a code before the
    hook ever writes a run file, so a session that died early leaves a code and
    an inbox behind with no run to find them by.
    """
    import json
    keep = current()
    codes = {c for c in (os.listdir(CODES) if os.path.isdir(CODES) else [])
             if len(c) == 2 and c.isalnum()}
    for name in os.listdir(RUNS) if os.path.isdir(RUNS) else []:
        try:
            code = json.load(open(os.path.join(RUNS, name))).get("code")
        except (OSError, ValueError):
            continue  # unreadable run file, left alone rather than guessed at
        if code:
            codes.add(code)
    for code in sorted(codes - {keep}):
        release(code)
    print("kept " + keep if keep else "kept nothing: no run for this session")


def selftest():
    """clean() deletes files, so it gets a check that runs against a temp tree."""
    import json
    import shutil
    import tempfile
    global RUNS, CODES, INBOX
    real, tmp = (RUNS, CODES, INBOX), tempfile.mkdtemp()
    RUNS, CODES, INBOX = (os.path.join(tmp, d) for d in ("runs", "codes", "inbox"))
    try:
        for d in (RUNS, CODES, INBOX):
            os.makedirs(d)
        mine = os.environ.setdefault("CLAUDE_CODE_SESSION_ID", "test-session")
        here = os.path.realpath(os.getcwd())
        for code, session in (("P5", mine), ("T9", "dead-session")):
            open(os.path.join(CODES, code), "w").write("reserved")
            open(os.path.join(INBOX, code + ".jsonl"), "w").write("{}\n")
            json.dump({"code": code, "session_id": session, "cwd": here},
                      open(os.path.join(RUNS, session + ".json"), "w"))
        # a code reserved by a session that died before the hook wrote its run
        open(os.path.join(CODES, "W9"), "w").write("reserved")
        open(os.path.join(INBOX, "W9.jsonl"), "w").write("{}\n")
        open(os.path.join(RUNS, "corrupt.json"), "w").write("{not json")

        assert current() == "P5", current()
        clean()
        assert sorted(os.listdir(CODES)) == ["P5"], os.listdir(CODES)
        assert sorted(os.listdir(INBOX)) == ["P5.jsonl"], os.listdir(INBOX)
        assert set(os.listdir(RUNS)) == {"corrupt.json", mine + ".json"}, os.listdir(RUNS)
        print("ok: kept P5, released T9 (dead session) and W9 (orphan code)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        RUNS, CODES, INBOX = real


def _spawn(script):
    subprocess.Popen(
        ["python3", os.path.join(BASE, script)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )


def ensure_poller():
    """Idempotent: a second poller exits on the flock, so just try to start one."""
    _spawn("telegram-inbox.py")
    print("poller ensured")


def ensure_heartbeat():
    """Idempotent the same way: a second heartbeat exits on its own flock."""
    _spawn("status-heartbeat.py")
    print("heartbeat ensured")


def current():
    """Code of an active run belonging to THIS session in this directory. Lets
    /telegram and /total-build share one run instead of stranding a code.
    Matching the session too, not just the cwd, stops a new session in the same
    repo from inheriting a dead run's code and replaying its inbox."""
    import json
    here = os.path.realpath(os.getcwd())
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not os.path.isdir(RUNS) or not session:
        return None
    for name in os.listdir(RUNS):
        try:
            run = json.load(open(os.path.join(RUNS, name)))
        except (OSError, ValueError):
            continue
        if (
            os.path.realpath(run.get("cwd", "")) == here
            and run.get("session_id") == session
            and run.get("code")
        ):
            return run["code"]
    return None


def show():
    import json
    if not os.path.isdir(RUNS):
        return
    for name in sorted(os.listdir(RUNS)):
        try:
            run = json.load(open(os.path.join(RUNS, name)))
        except (OSError, ValueError):
            continue
        print("{}  {}  session={}  msgs={}".format(
            run.get("code"), run.get("label"), run.get("session_id", "")[:8],
            len(run.get("message_ids", []))))


def arg(flag):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else None


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    if cmd == "alloc":
        print(alloc(arg("--label") or "run"))
    elif cmd == "release":
        code = arg("--code")
        if not code:
            raise SystemExit("release needs --code")
        release(code)
    elif cmd == "clean":
        clean()
    elif cmd == "selftest":
        selftest()
    elif cmd == "ensure-poller":
        ensure_poller()
    elif cmd == "ensure-heartbeat":
        ensure_heartbeat()
    elif cmd == "current":
        code = current()
        if not code:
            raise SystemExit(1)
        print(code)
    else:
        show()

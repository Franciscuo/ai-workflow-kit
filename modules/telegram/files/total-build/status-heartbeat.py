#!/usr/bin/env python3
"""Keep one live status message per run current in Telegram.

The checklist message in total-build-notify.py only moves when a stage changes,
so a long stretch of work looks identical to a dead session on a phone. This
daemon edits a single status message every minute with a timestamp, so silence
is always distinguishable from a crash.

It is a separate process on purpose: the turn does no work for it. Activity is
read from the session transcript's mtime, which the harness appends to on every
tool call and every assistant message, so nothing has to be instrumented and no
hook runs in the hot path. The only thing the notify hook contributes is
transcript_path and waiting_since, both written on the Stop it already handles.

  working  transcript touched since the last Stop
  waiting  it has not, so the turn ended and nobody is thinking

Edits never notify on Telegram, so a per-minute update costs the developer
nothing. A ring is a separate message and is never touched here.

  status-heartbeat.py                  edit every 60s until no runs remain
  status-heartbeat.py --once           one pass, then exit (testing)
  status-heartbeat.py --finalize F9    settle that run's message to "ended"
  status-heartbeat.py --selfcheck      offline checks, no network
"""
import fcntl
import json
import os
import sys
import time
import urllib.parse
import urllib.request

BASE = os.path.expanduser("~/.claude/total-build")
RUNS = os.path.join(BASE, "runs")
LOCK, LOG = (os.path.join(BASE, f) for f in ("heartbeat.lock", "heartbeat.log"))
API = "https://api.telegram.org/bot{}/{}"

INTERVAL_SECONDS = 60
# The transcript is appended to constantly while a turn runs. A turn that has
# ended leaves it untouched, so anything fresher than the last Stop is activity.
IDLE_EXIT_SECONDS = 300
# The harness can flush the closing assistant message just after the Stop hook
# writes waiting_since. Without this the run would read as working until the
# next turn. Deliberately not a staleness cutoff: a long think writes nothing to
# the transcript, and calling that "waiting" is the bug this daemon exists to fix.
STOP_GRACE_SECONDS = 3
# Only used before the first Stop of a run, when there is no boundary to compare
# a transcript write against.
FRESH_SECONDS = 90
MARK = {"completed": "✅", "in_progress": "🔄", "pending": "⏳"}


def log(msg):
    line = "{} {}\n".format(time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    try:
        with open(LOG, "a") as fh:
            fh.write(line)
    except OSError:
        pass


def creds():
    env = {}
    with open(os.path.expanduser("~/.claude/telegram.env")) as fh:
        for line in fh:
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    return env["TELEGRAM_BOT_TOKEN"], env["TELEGRAM_CHAT_ID"]


def call(token, method, **params):
    body = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(API.format(token, method), data=body)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.load(resp)


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def human(seconds):
    seconds = int(max(0, seconds))
    if seconds < 60:
        return "{}s".format(seconds)
    if seconds < 3600:
        return "{}m {:02d}s".format(seconds // 60, seconds % 60)
    return "{}h {:02d}m".format(seconds // 3600, (seconds % 3600) // 60)


def transcript_of(run):
    """The hook's path, else the session's own transcript found by id.

    The fallback matters on a run's very first turn: transcript_path only lands
    once a Stop has fired, and that is exactly the stretch worth reporting.
    """
    path = run.get("transcript_path")
    if path and os.path.exists(path):
        return path
    session = run.get("session_id")
    if not session:
        return None
    # Globbed rather than derived: the projects/ directory name is a slug of the
    # cwd, and matching on the session id needs no knowledge of that rule.
    import glob

    found = glob.glob(os.path.expanduser(
        "~/.claude/projects/*/{}.jsonl".format(session)))
    return found[0] if found else None


def last_activity(run):
    """(mtime, label) for the transcript, or (0, None) if it cannot be read."""
    transcript_path = transcript_of(run)
    if not transcript_path:
        return 0.0, None
    try:
        mtime = os.path.getmtime(transcript_path)
    except OSError:
        return 0.0, None
    return mtime, tail_label(transcript_path)


def tail_label(path):
    """Name of the most recent tool call, read from the end of the transcript.

    Best effort by design: the transcript is a live file being appended to, so a
    torn final line is normal and simply yields no label.
    """
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            fh.seek(max(0, size - 65536))
            lines = fh.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None

    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue  # torn or partial line at the tail of a live file
        content = (entry.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in reversed(content):
            if isinstance(block, dict) and block.get("type") == "tool_use":
                name = block.get("name")
                if name:
                    return str(name)
    return None


def state_of(run, now):
    """('working'|'waiting', seconds_in_that_state, last tool label)."""
    mtime, label = last_activity(run)
    waiting_since = float(run.get("waiting_since") or 0)

    if not mtime:
        return "waiting", now - waiting_since if waiting_since else 0, None

    if not waiting_since:
        # No Stop seen yet, so there is no boundary to compare against and only
        # recency can tell a live first turn from a run nobody has touched.
        # Elapsed is left at 0 on purpose: recency proves the turn is live but
        # says nothing about when it began, and "working · 6s" would be a lie.
        if now - mtime < FRESH_SECONDS:
            return "working", 0, label
        return "waiting", 0, label

    if mtime > waiting_since + STOP_GRACE_SECONDS:
        # The turn resumed after the last Stop, so the elapsed clock starts there.
        return "working", now - waiting_since, label
    return "waiting", now - waiting_since, label


def render(run, now=None, detail=False):
    """The periodic one-liner, or the whole checklist when asked directly."""
    now = time.time() if now is None else now
    status, elapsed, label = state_of(run, now)
    code = esc(str(run.get("code", "??")))

    if status == "working":
        head = "🔄 <b>[{}]</b> status: working".format(code)
        if elapsed >= 1:
            head += " · " + human(elapsed)
    else:
        head = "⏸ <b>[{}]</b> status: waiting".format(code)

    tasks = run.get("tasks") or []
    lines = []
    if detail and tasks:
        lines += ["{} {}".format(MARK.get(t.get("status"), "•"),
                                 esc(str(t.get("subject", "")))) for t in tasks]
    else:
        stage = next((t for t in tasks if t.get("status") == "in_progress"), None)
        if stage:
            lines.append("{} {}".format(MARK["in_progress"],
                                        esc(str(stage.get("subject", "")))))
    if status == "working" and label:
        lines.append("last: <code>{}</code>".format(esc(label)))
    lines.append("updated {}".format(time.strftime("%H:%M:%S", time.localtime(now))))
    return head + "\n\n" + "\n".join(lines)


def active_runs():
    runs = []
    if not os.path.isdir(RUNS):
        return runs
    for name in sorted(os.listdir(RUNS)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(RUNS, name)
        try:
            with open(path) as fh:
                runs.append((path, json.load(fh)))
        except (OSError, ValueError):
            continue  # unreadable run file, left alone rather than guessed at
    return runs


def publish(token, chat, path, run):
    text = render(run)
    if text == run.get("heartbeat_text"):
        return  # identical text is a Telegram error, and says nothing new anyway
    mid = run.get("heartbeat_message_id")

    if mid:
        try:
            call(token, "editMessageText", chat_id=chat, message_id=mid,
                 parse_mode="HTML", text=text)
            run["heartbeat_text"] = text
            save(path, run)
            return
        except Exception:
            mid = None  # deleted by the developer, so post a fresh one

    sent = call(token, "sendMessage", chat_id=chat, parse_mode="HTML", text=text,
                disable_notification="true")
    run["heartbeat_message_id"] = sent["result"]["message_id"]
    run["heartbeat_text"] = text
    save(path, run)
    try:
        sys.path.insert(0, BASE)
        from chat_tail import note
        note(run["heartbeat_message_id"])
    except Exception:
        pass


def save(path, run):
    """Merge into whatever the hook has since written, rather than overwriting it."""
    try:
        with open(path) as fh:
            current = json.load(fh)
    except (OSError, ValueError):
        current = {}
    for key in ("heartbeat_message_id", "heartbeat_text"):
        if key in run:
            current[key] = run[key]
    tmp = "{}.{}".format(path, os.getpid())
    try:
        with open(tmp, "w") as fh:
            json.dump(current, fh)
        os.replace(tmp, path)  # atomic, so the hook never reads a torn file
    except OSError:
        pass


def finalize(code):
    """Settle a run's status message before its run file is deleted.

    Without this the last edit stands forever, so a released run keeps claiming
    it is working and the one message meant to be trustworthy is the one lying.
    """
    for path, run in active_runs():
        if run.get("code") != code or not run.get("heartbeat_message_id"):
            continue
        text = "⏹ <b>[{}]</b> status: ended\n\nupdated {}".format(
            esc(str(code)), time.strftime("%H:%M:%S"))
        try:
            token, chat = creds()
            call(token, "editMessageText", chat_id=chat,
                 message_id=run["heartbeat_message_id"],
                 parse_mode="HTML", text=text)
        except Exception as exc:
            log("finalize failed for {}: {}".format(code, exc))
        return


def tick(token, chat):
    runs = active_runs()
    for path, run in runs:
        try:
            publish(token, chat, path, run)
        except Exception as exc:
            log("publish failed for {}: {}".format(run.get("code"), exc))
    return len(runs)


def loop():
    token, chat = creds()
    idle_since = None
    while True:
        count = tick(token, chat)
        if count:
            idle_since = None
        else:
            idle_since = idle_since or time.time()
            if time.time() - idle_since > IDLE_EXIT_SECONDS:
                log("no active runs, exiting")
                return
        time.sleep(INTERVAL_SECONDS)


def _selfcheck():
    now = 1_000_000.0
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        transcript = os.path.join(tmp, "s.jsonl")
        with open(transcript, "w") as fh:
            fh.write(json.dumps({"message": {"content": [
                {"type": "text", "text": "hi"},
                {"type": "tool_use", "name": "Bash"}]}}) + "\n")
            fh.write("{not json\n")  # a torn tail line must not break the read
        os.utime(transcript, (now, now))

        working = {"code": "F9", "transcript_path": transcript,
                   "waiting_since": now - 120,
                   "tasks": [{"subject": "Implement the feature",
                              "status": "in_progress"}]}
        status, elapsed, label = state_of(working, now)
        assert status == "working", status
        assert label == "Bash", label
        assert 119 < elapsed < 121, elapsed
        text = render(working, now)
        assert "status: working" in text and "2m 00s" in text, text
        assert "Implement the feature" in text and "<code>Bash</code>" in text, text

        # detail=True answers "what's the status" with every stage, not just one.
        many = dict(working, tasks=[{"subject": "a", "status": "completed"},
                                    {"subject": "b", "status": "in_progress"},
                                    {"subject": "c", "status": "pending"}])
        full = render(many, now, detail=True)
        assert "✅ a" in full and "🔄 b" in full and "⏳ c" in full, full
        assert "✅ a" not in render(many, now), "the periodic one stays short"

        # A Stop later than the last transcript write means nobody is thinking.
        waiting = dict(working, waiting_since=now + 5)
        assert state_of(waiting, now + 5)[0] == "waiting"
        assert "status: waiting" in render(waiting, now + 5)

        # No transcript at all is waiting, whatever else the run says.
        assert state_of({"code": "F9"}, now)[0] == "waiting"

        # The closing message flushed just after Stop must not read as a new turn.
        assert state_of(dict(working, waiting_since=now - 1), now)[0] == "waiting"

        # Before the first Stop, recency is the only signal there is.
        cold = {"code": "F9", "transcript_path": transcript}
        assert state_of(cold, now + 10)[0] == "working", "live first turn"
        assert state_of(cold, now + 600)[0] == "waiting", "long-cold run"
        # No turn boundary is known yet, so no duration may be claimed.
        assert render(cold, now + 10).startswith("🔄 <b>[F9]</b> status: working\n")

        # Escaping, so a label or stage carrying markup cannot break parse_mode.
        assert "&lt;b&gt;" in render({"code": "<b>", "waiting_since": now}, now)

        assert human(45) == "45s" and human(125) == "2m 05s"
        assert human(3725) == "1h 02m" and human(-3) == "0s"

        # save() must not clobber fields the hook owns.
        path = os.path.join(tmp, "run.json")
        json.dump({"code": "F9", "tasks": ["keep me"]}, open(path, "w"))
        save(path, {"heartbeat_message_id": 7, "heartbeat_text": "t"})
        after = json.load(open(path))
        assert after["tasks"] == ["keep me"] and after["heartbeat_message_id"] == 7, after
    print("status-heartbeat selfcheck ok")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
        raise SystemExit(0)

    # Deliberately outside the flock: a one-shot edit, not a second daemon.
    if "--finalize" in sys.argv:
        finalize(sys.argv[sys.argv.index("--finalize") + 1].upper())
        raise SystemExit(0)

    lock = open(LOCK, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit(0)  # another heartbeat owns the message, which is correct

    if "--once" in sys.argv:
        token, chat = creds()
        tick(token, chat)
    else:
        try:
            loop()
        except Exception as exc:
            log("heartbeat died: {}".format(exc))

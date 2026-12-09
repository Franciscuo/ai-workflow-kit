#!/usr/bin/env python3
"""Single-consumer Telegram poller that fans replies out to per-run inboxes.

Telegram's getUpdates allows exactly ONE consumer per bot token. A second
poller gets 409 and messages are silently dropped, so this holds an exclusive
flock and refuses to start twice. Orchestrators never poll; they tail their
own inbox file.

Routing, first match wins:
  1. native Telegram reply to a message we sent for a run
  2. text prefixed with the run code, e.g. "K7 approved"
  3. text prefixed with a code matching no active run: reject, route nothing
  4. exactly one active run
  5. otherwise ask which run, and route nothing

A code-only message replying to one of your own earlier messages routes that
earlier message instead. It is the fix for sending something without the code.

Usage:
  telegram-inbox.py                 poll until idle, then exit
  telegram-inbox.py --once          drain pending updates and exit (testing)
  telegram-inbox.py --idle-exit 600 seconds with no active runs before exiting
"""
import fcntl
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import chat_tail

BASE = os.path.expanduser("~/.claude/total-build")
RUNS, CODES, INBOX = (os.path.join(BASE, d) for d in ("runs", "codes", "inbox"))
LOCK, OFFSET, LOG = (os.path.join(BASE, f) for f in ("poller.lock", "offset", "poller.log"))
API = "https://api.telegram.org/bot{}/{}"
STALE_RUN_SECONDS = 24 * 60 * 60

# A leading run code, accepting any letter+digit rather than the current code
# alphabet, so a code issued under an older alphabet still reads as an address.
CODE_SHAPE = re.compile(r"^[\[#(]*([A-Za-z][2-9])[\]):,.-]*(?:\s|$)")


def log(msg):
    line = "{} {}\n".format(time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    with open(LOG, "a") as fh:
        fh.write(line)
    sys.stderr.write(line)


def creds():
    env = {}
    with open(os.path.expanduser("~/.claude/telegram.env")) as fh:
        for line in fh:
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    allowed = env.get("TELEGRAM_ALLOWED_IDS", env["TELEGRAM_CHAT_ID"])
    return (
        env["TELEGRAM_BOT_TOKEN"],
        env["TELEGRAM_CHAT_ID"],
        {a.strip() for a in allowed.split(",") if a.strip()},
    )


def call(token, method, **params):
    body = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(API.format(token, method), data=body)
    with urllib.request.urlopen(req, timeout=70) as resp:
        return json.load(resp)


def say(token, **params):
    """sendMessage, recording the id so the notify hook sees the chat moved on."""
    res = call(token, "sendMessage", **params)
    chat_tail.note((res.get("result") or {}).get("message_id"))
    return res


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def load_runs():
    """Active runs, newest first. Reaps anything stale."""
    runs = []
    now = time.time()
    for name in os.listdir(RUNS):
        if not name.endswith(".json"):
            continue
        path = os.path.join(RUNS, name)
        try:
            with open(path) as fh:
                run = json.load(fh)
            age = now - os.path.getmtime(path)
        except (OSError, ValueError):
            continue
        if age > STALE_RUN_SECONDS:
            log("reaping stale run {} ({})".format(run.get("code"), name))
            release(run.get("code"), path)
            continue
        run["_path"] = path
        run["_mtime"] = os.path.getmtime(path)
        runs.append(run)
    return sorted(runs, key=lambda r: r["_mtime"], reverse=True)


def release(code, run_path):
    for path in (os.path.join(CODES, code) if code else None, run_path):
        if path:
            try:
                os.remove(path)
            except OSError:
                pass


def strip_code(text, code):
    """Match a leading run code with optional [], # and separators."""
    head = text.lstrip().lstrip("[#(").strip()
    if not head[: len(code)].upper() == code.upper():
        return None
    rest = head[len(code):].lstrip()
    return rest.lstrip("]):,.-").lstrip()


def route(msg, runs):
    """Return (run, body, reason) or (None, None, reason)."""
    text = (msg.get("text") or "").strip()

    # An explicit code in the text, if any. Used both to route and to detect
    # disagreement with a reply-to.
    coded = None
    for run in runs:
        code = run.get("code")
        if code:
            body = strip_code(text, code)
            if body is not None:
                coded = (run, body)
                break

    reply_to = (msg.get("reply_to_message") or {}).get("message_id")
    if reply_to is not None:
        for run in runs:
            if reply_to in run.get("message_ids", []):
                if coded and coded[0]["code"] != run["code"]:
                    # Replied to one run but typed another's code. Intent is
                    # unknowable and a wrong guess ships the wrong branch.
                    return None, None, "conflict"
                return run, coded[1] if coded else text, "reply_to"

    if coded:
        return coded[0], coded[1], "code"

    # Addressed to a code that is not running: a released run, or a voice
    # transcript that misheard the letter. Falling through to solo delivers it
    # to whichever run happens to be alive, which is a silent wrong delivery.
    if runs and CODE_SHAPE.match(text):
        return None, None, "unknown_code"

    if len(runs) == 1:
        return runs[0], text, "solo"

    return None, None, "ambiguous" if runs else "no_active_runs"


# Answered by this process and never routed to the model. A model mid-turn cannot
# see a Monitor event until its current tool call returns, so a long stage is
# exactly when asking it for status is least likely to get an answer.
STATUS_QUERY = re.compile(
    r"^\s*(?:status"
    r"|what(?:'s|s|\s+is)\s+(?:the\s+|your\s+)?status"
    r"|how(?:'s|s|\s+is)\s+it\s+going"
    r"|where\s+are\s+(?:we|you)"
    r"|progress"
    r"|you\s+(?:still\s+)?(?:there|alive|working))"
    r"\s*[?.!]*\s*$",
    re.IGNORECASE,
)


def heartbeat_module():
    """The renderer lives in status-heartbeat.py, whose name is not importable."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "status_heartbeat", os.path.join(BASE, "status-heartbeat.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def answer_status(token, chat, msg, run):
    """Reply with the live status now, without waking or waiting on the model."""
    try:
        text = heartbeat_module().render(run, detail=True)
    except Exception as exc:
        log("status answer failed: {}".format(exc))
        return False
    sent = say(token, chat_id=chat, parse_mode="HTML",
               reply_to_message_id=msg["message_id"], text=text)
    log("answered status for {} from msg {}".format(
        run.get("code"), msg.get("message_id")))
    return sent is not False


def deliver(run, body, reason, msg, kind="text"):
    path = os.path.join(INBOX, "{}.jsonl".format(run["code"]))
    record = {
        "ts": int(time.time()),
        "message_id": msg.get("message_id"),
        "text": body,
        "route": reason,
        "kind": kind,
    }
    with open(path, "a") as fh:
        fh.write(json.dumps(record) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    log("routed {} msg {} -> {} via {}".format(kind, msg.get("message_id"), run["code"], reason))


def message_body(msg):
    """(text, kind). Voice notes are transcribed locally by voice.py."""
    text = (msg.get("text") or "").strip()
    if text:
        return text, "text"
    media = msg.get("voice") or msg.get("audio") or msg.get("video_note")
    if not media:
        return "", "none"
    voice_py = os.path.join(BASE, "voice.py")
    import subprocess
    import tempfile
    import time
    # Telegram's file API 502s and times out in bursts (seen 2026-08-01 20:10).
    # A dropped voice note is a silently lost message from the developer -- the
    # worst failure this poller has -- so one retry, and the child's stderr goes
    # to the log. capture_output=True means that traceback is the only evidence
    # of why it failed, and formatting the exception alone throws it away.
    for attempt in (1, 2):
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "note.ogg")
            try:
                subprocess.run([voice_py, "fetch", media["file_id"], dest],
                               check=True, capture_output=True, timeout=180)
                out = subprocess.run([voice_py, "transcribe", dest],
                                     check=True, capture_output=True, text=True,
                                     timeout=300)
                return out.stdout.strip(), "voice"
            except Exception as exc:
                err = (getattr(exc, "stderr", None) or b"")
                if isinstance(err, bytes):
                    err = err.decode("utf-8", "replace")
                log("voice transcription failed (attempt {}/2): {}{}".format(
                    attempt, exc,
                    "\n" + err.strip()[-800:] if err.strip() else ""))
        if attempt == 1:
            time.sleep(3)
    # Do not return "none": that drops the message with no trace on the phone.
    # Say so out loud so the developer knows to resend rather than assume it
    # landed. The file_id stays valid for a while, so it is recoverable by hand.
    return ("[voice note could not be transcribed -- file_id {}]"
            .format(media["file_id"]), "voice")


def handle(token, chat, allowed, msg):
    sender = str((msg.get("from") or {}).get("id", ""))
    if sender not in allowed:
        log("dropped message from unauthorized sender {}".format(sender or "?"))
        return

    body_text, kind = message_body(msg)
    if not body_text:
        if kind == "voice":
            say(token, chat_id=chat,
                reply_to_message_id=msg["message_id"],
                text="I could not hear any speech in that. Send it again or type it.")
        return
    msg = dict(msg, text=body_text)  # route on the transcript

    runs = load_runs()
    run, body, reason = route(msg, runs)

    if run is None:
        if reason == "conflict":
            say(
                token,
                chat_id=chat,
                reply_to_message_id=msg["message_id"],
                text="You replied to one run but typed another run's code. "
                "Nothing was routed. Send it again with just one of the two.",
            )
        elif reason == "unknown_code":
            listing = ", ".join(r["code"] for r in runs)
            say(
                token,
                chat_id=chat,
                parse_mode="HTML",
                reply_to_message_id=msg["message_id"],
                text="<code>{}</code> is not an active run, so nothing was routed. "
                "Active: {}. Resend with one of those, or reply to its message.".format(
                    esc(CODE_SHAPE.match(body_text).group(1).upper()), listing
                ),
            )
        elif reason == "ambiguous":
            listing = "\n".join(
                "<code>{}</code> · {}".format(r["code"], r.get("label", "run"))
                for r in runs
            )
            say(
                token,
                chat_id=chat,
                parse_mode="HTML",
                reply_to_message_id=msg["message_id"],
                text="Which run? Reply to its message, or start with the code.\n\n"
                + listing,
            )
        elif reason == "no_active_runs" and STATUS_QUERY.match(body_text):
            say(token, chat_id=chat, reply_to_message_id=msg["message_id"],
                text="status: no active runs")
        else:
            log("no active runs, ignoring msg {}".format(msg.get("message_id")))
        return

    # A message that is only a run code carries nothing to route. When it replies
    # to one of your own earlier messages, that earlier message is the content:
    # the code was forgotten the first time and is being supplied now. Telegram
    # nests the whole parent in reply_to_message, so nothing has to be cached.
    if not body.strip():
        parent = msg.get("reply_to_message") or {}
        if str((parent.get("from") or {}).get("id", "")) in allowed:
            body, kind = message_body(parent)
            reason = "self_reply"

    if not body.strip():
        say(token, chat_id=chat, reply_to_message_id=msg["message_id"],
            text="That was just the code with nothing to route. Reply to your own "
            "message with the code, or send the code and the message together.")
        return

    # Answered here rather than delivered, so it lands now instead of whenever
    # the model next reaches a decision point.
    if STATUS_QUERY.match(body) and answer_status(token, chat, msg, run):
        return

    deliver(run, body, reason, msg, kind)
    if kind == "voice":
        # Echo the transcript. A misheard "ship it" pushes the wrong branch, and
        # the sender cannot otherwise see what the model actually understood.
        say(token, chat_id=chat, parse_mode="HTML",
            reply_to_message_id=msg["message_id"],
            text="heard for <b>[{}]</b>: {}".format(run["code"], esc(body)))
    else:
        try:  # best effort ack so the sender knows it landed
            call(
                token,
                "setMessageReaction",
                chat_id=chat,
                message_id=msg["message_id"],
                reaction=json.dumps([{"type": "emoji", "emoji": "👀"}]),
            )
        except Exception:
            pass


def main():
    os.makedirs(BASE, exist_ok=True)
    for d in (RUNS, CODES, INBOX):
        os.makedirs(d, exist_ok=True)

    once = "--once" in sys.argv
    idle_exit = 600
    if "--idle-exit" in sys.argv:
        idle_exit = int(sys.argv[sys.argv.index("--idle-exit") + 1])

    lock = open(LOCK, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("another poller holds the lock, exiting")
        return 0
    lock.write(str(os.getpid()))
    lock.flush()

    token, chat, allowed = creds()
    try:
        offset = int(open(OFFSET).read().strip())
    except (OSError, ValueError):
        offset = 0

    log("poller up (pid {}, offset {}, allowed {})".format(os.getpid(), offset, sorted(allowed)))
    last_active = time.time()

    while True:
        try:
            data = call(token, "getUpdates", offset=offset, timeout=0 if once else 50)
        except urllib.error.HTTPError as exc:
            if exc.code == 409:
                log("FATAL 409 Conflict: another process is polling this bot token. "
                    "Messages would be silently dropped. Exiting instead of racing.")
                return 2
            log("HTTP {} from getUpdates, backing off".format(exc.code))
            time.sleep(5)
            continue
        except Exception as exc:
            log("getUpdates failed ({}), backing off".format(exc))
            time.sleep(5)
            continue

        for update in data.get("result", []):
            offset = update["update_id"] + 1
            msg = update.get("message") or update.get("edited_message")
            if msg:
                # Every inbound message moves the chat on, including ones this
                # poller drops, so record it before any routing decision.
                chat_tail.note(msg.get("message_id"))
                try:
                    handle(token, chat, allowed, msg)
                except Exception as exc:
                    log("handler error on update {}: {}".format(update["update_id"], exc))
        with open(OFFSET, "w") as fh:
            fh.write(str(offset))

        if load_runs():
            last_active = time.time()
        elif time.time() - last_active > idle_exit:
            log("no active runs for {}s, exiting".format(idle_exit))
            return 0

        if once:
            return 0


if __name__ == "__main__":
    sys.exit(main())

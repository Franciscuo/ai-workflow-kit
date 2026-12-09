#!/usr/bin/env python3
"""Push /total-build progress and gate prompts to Telegram.

Modes:
  progress  PostToolUse on TaskCreate|TaskUpdate. Keeps a checklist message
            edited in place (silent, no push), but only while that checklist is
            still the last message in the chat. Once anything has landed under
            it, it posts a fresh one instead: an edit above a reply rewrites
            what the developer already read and never notifies them of it.
  waiting   Stop. Sends a NEW message so the phone rings, because the turn
            ended and total-build is either at a gate or done. A ring is never
            edited afterwards; it holds the question.

State is keyed by SESSION id under ~/.claude/total-build/runs/, so two runs in
the same checkout never corrupt each other's checklist.

Registration is a one-shot handoff: Step 0 writes the run code and label into
.claude/.total-build-active, the first hook of that session consumes it into a
run file and deletes it. After that the run file is both the state and the gate,
so the hook is a silent no-op in every other session.

Never raises: a notifier must not break a turn.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

BASE = os.path.expanduser("~/.claude/total-build")
RUNS, CODES = os.path.join(BASE, "runs"), os.path.join(BASE, "codes")
API = "https://api.telegram.org/bot{}/{}"
MARK = {"completed": "✅", "in_progress": "🔄", "pending": "⏳"}

try:
    sys.path.insert(0, BASE)
    from chat_tail import is_tail, note as note_tail
except ImportError:  # notifications must survive a missing helper
    def is_tail(_):
        return False

    def note_tail(_):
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


def load_state(data):
    """Existing run file, or consume the sentinel to create one. None to skip."""
    sid = data.get("session_id")
    if not sid:
        return None, None
    os.makedirs(RUNS, exist_ok=True)
    os.makedirs(CODES, exist_ok=True)
    path = os.path.join(RUNS, "{}.json".format(sid))
    if os.path.exists(path):
        with open(path) as fh:
            return json.load(fh), path

    root = data.get("cwd") or os.getcwd()
    sentinel = os.path.join(root, ".claude", ".total-build-active")
    if not os.path.exists(sentinel):
        return None, None
    with open(sentinel) as fh:
        lines = [ln.strip() for ln in fh if ln.strip()]
    if not lines:
        return None, None
    state = {
        "code": lines[0].upper(),
        "label": lines[1] if len(lines) > 1 else "run",
        "session_id": sid,
        "cwd": root,
        "tasks": [],
        "message_ids": [],
    }
    with open(os.path.join(CODES, state["code"]), "w") as fh:
        fh.write(sid)
    os.remove(sentinel)  # one shot: never registers a second session
    return state, path


def render(state, footer=""):
    # No steps registered means no build is running, so the total-build header
    # and its empty checklist say nothing useful on a phone.
    if not state["tasks"]:
        head = "🟢 <b>New session from Claude</b> · <code>{}</code>".format(
            esc(state["code"])
        )
        lines = ["I'm here and listening."]
        return "\n\n".join(x for x in [head, "\n".join(lines), footer] if x)
    head = "<b>[{}]</b> total-build · {}".format(
        esc(state["code"]), esc(state.get("label", "run"))
    )
    lines = [
        "{} {}".format(MARK.get(t["status"], "•"), esc(t["subject"]))
        for t in state["tasks"]
    ]
    return "\n\n".join(x for x in [head, "\n".join(lines), footer] if x)


def apply_event(state, data):
    """Fold one TaskCreate/TaskUpdate into the checklist."""
    name = data.get("tool_name")
    resp = data.get("tool_response") or {}
    if name == "TaskCreate":
        task = resp.get("task") or {}
        tid = str(task.get("id", ""))
        if not tid or any(t["id"] == tid for t in state["tasks"]):
            return False
        state["tasks"].append(
            {"id": tid, "subject": task.get("subject", tid), "status": "pending"}
        )
        return True
    if name == "TaskUpdate":
        tid = str(resp.get("taskId", ""))
        change = resp.get("statusChange") or {}
        new = change.get("to")
        if not tid or not new:
            return False
        if new == "deleted":
            before = len(state["tasks"])
            state["tasks"] = [t for t in state["tasks"] if t["id"] != tid]
            return len(state["tasks"]) != before
        for t in state["tasks"]:
            if t["id"] == tid:
                if t["status"] == new:
                    return False
                t["status"] = new
                return True
    return False


def remember(state, message_id):
    """Record an outbound id so a native Telegram reply routes back here."""
    ids = state.setdefault("message_ids", [])
    if message_id not in ids:
        ids.append(message_id)
    del ids[:-40]


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "progress"
    data = json.load(sys.stdin)

    # Stop fires again after a blocking Stop hook; do not double ping.
    if mode == "waiting" and data.get("stop_hook_active"):
        return

    state, path = load_state(data)
    if state is None:
        return

    # status-heartbeat.py reads both of these; it never instruments the turn.
    transcript = data.get("transcript_path")
    if transcript:
        state["transcript_path"] = transcript
    if mode == "waiting":
        state["waiting_since"] = time.time()

    if mode == "progress" and not apply_event(state, data):
        return

    token, chat = creds()

    if mode == "waiting":
        # A turn can end for two very different reasons: a gate is open, or
        # background work is in flight and the harness will re-invoke. Claiming
        # "waiting on you" for the second is a lie that costs a real reply.
        claude_dir = os.path.join(state.get("cwd", ""), ".claude")
        busy = os.path.exists(os.path.join(claude_dir, ".total-build-busy"))
        if busy:
            footer = ("🔄 <b>Still working.</b> Nothing needed from you; "
                      "I will ping when a gate opens.")
        else:
            # "Waiting on you" without saying what for is unanswerable from a
            # phone, which is the only place this message is read.
            gate = os.path.join(claude_dir, ".total-build-gate")
            try:
                with open(gate) as fh:
                    ask = fh.read().strip()
                os.remove(gate)  # one shot: a question outlives the run that asked it
            except OSError:
                ask = ""
            footer = "⏸ <b>Waiting on you.</b>"
            if ask:
                footer += "\n\n" + esc(ask)
            footer += ("\n\nReply to this message, or start your reply with "
                       "<code>{}</code>.".format(state["code"]))
        text = render(state, footer)
        sent = call(token, "sendMessage", chat_id=chat, parse_mode="HTML", text=text)
        mid = sent["result"]["message_id"]
        # A ring carries the question, so no later checklist edit may claim it.
        # It is deliberately not stored as the status message.
        remember(state, mid)
        note_tail(mid)
    else:
        text = render(state)
        mid = state.get("status_message_id")
        # Edit only this run's own status message, and only while it is still
        # the last message in the chat.
        edited = False
        if mid and is_tail(mid):
            try:
                call(token, "editMessageText", chat_id=chat, message_id=mid,
                     parse_mode="HTML", text=text)
                edited = True
            except Exception:
                edited = False
        if not edited:
            sent = call(token, "sendMessage", chat_id=chat, parse_mode="HTML",
                        text=text, disable_notification="true")
            state["status_message_id"] = sent["result"]["message_id"]
            remember(state, state["status_message_id"])
            note_tail(state["status_message_id"])

    # The heartbeat owns these and writes them on its own schedule. Re-read them
    # here so a rewrite mid-tick cannot orphan its message and strand a second one.
    try:
        with open(path) as fh:
            fresh = json.load(fh)
        for key in ("heartbeat_message_id", "heartbeat_text"):
            if key in fresh:
                state[key] = fresh[key]
    except (OSError, ValueError):
        pass

    with open(path, "w") as fh:
        json.dump(state, fh)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass

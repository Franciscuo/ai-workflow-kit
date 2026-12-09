#!/usr/bin/env python3
"""Offline check of the notify hook's edit-vs-send decision. No network.

The bug this pins: the checklist used to edit whatever message the hook sent
last, so a Stop-hook ring (including the "New session" greeting) got rewritten
into a checklist under the developer.

  python3 test_notify.py
"""
import importlib.util
import json
import os
import sys
import tempfile

BASE = os.path.expanduser("~/.claude/total-build")
sys.path.insert(0, BASE)
import chat_tail  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "notify", os.path.expanduser("~/.claude/hooks/total-build-notify.py")
)
notify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notify)

sent = []       # every outbound call, in order
next_id = [500]


def fake_call(_token, method, **params):
    if method == "sendMessage":
        # A just-sent message is always the highest id in the chat.
        next_id[0] = max(next_id[0] + 1, chat_tail.read() + 1)
        sent.append(("send", next_id[0], params.get("text", "")))
        return {"result": {"message_id": next_id[0]}}
    if method == "editMessageText":
        sent.append(("edit", params["message_id"], params.get("text", "")))
        return {"result": {"message_id": params["message_id"]}}
    raise AssertionError("unexpected method " + method)


def fire(mode, tmp, session, **event):
    import io

    payload = dict(session_id=session, cwd=tmp, **event)
    stdin, argv = sys.stdin, sys.argv
    sys.stdin, sys.argv = io.StringIO(json.dumps(payload)), ["notify", mode]
    try:
        notify.main()
    finally:
        sys.stdin, sys.argv = stdin, argv


def state_of(session):
    with open(os.path.join(notify.RUNS, session + ".json")) as fh:
        return json.load(fh)


def main():
    notify.call = fake_call
    notify.creds = lambda: ("token", "chat")

    with tempfile.TemporaryDirectory() as tmp:
        chat_tail.PATH = os.path.join(tmp, "chat-tail")
        notify.is_tail, notify.note_tail = chat_tail.is_tail, chat_tail.note
        notify.RUNS = os.path.join(tmp, "runs")
        notify.CODES = os.path.join(tmp, "codes")
        session = "test-session"
        os.makedirs(os.path.join(tmp, ".claude"))
        with open(os.path.join(tmp, ".claude", ".total-build-active"), "w") as fh:
            fh.write("Z9\ntest\n")

        # 1. Stop hook with no tasks: the greeting. A new message, and NOT the
        #    status message, so nothing may edit it later.
        fire("waiting", tmp, session)
        greeting = sent[-1]
        assert greeting[0] == "send", sent
        assert "New session" in greeting[2]
        assert "status_message_id" not in state_of(session), "a ring is not a status message"

        # 2. First checklist event: must post a NEW message, never touch the greeting.
        fire("progress", tmp, session, tool_name="TaskCreate",
             tool_response={"task": {"id": "1", "subject": "Build"}})
        assert sent[-1][0] == "send", "the greeting must not be edited: {}".format(sent)
        checklist = sent[-1][1]
        assert state_of(session)["status_message_id"] == checklist

        # 3. Still the tail, so the next event edits in place.
        fire("progress", tmp, session, tool_name="TaskCreate",
             tool_response={"task": {"id": "2", "subject": "Review"}})
        assert sent[-1][0] == "edit" and sent[-1][1] == checklist, sent

        # 4. Something else lands in the chat. The checklist is no longer the
        #    tail, so the next event posts a fresh one instead of rewriting it.
        chat_tail.note(checklist + 7)
        fire("progress", tmp, session, tool_name="TaskUpdate",
             tool_response={"taskId": "1", "statusChange": {"to": "in_progress"}})
        assert sent[-1][0] == "send", "stale checklist must not be edited: {}".format(sent)
        moved = sent[-1][1]
        assert moved != checklist
        assert "🔄 Build" in sent[-1][2]

        # 5. The new one is the tail again.
        fire("progress", tmp, session, tool_name="TaskUpdate",
             tool_response={"taskId": "1", "statusChange": {"to": "completed"}})
        assert sent[-1] == ("edit", moved, sent[-1][2]), sent

        # 6. A ring never becomes the edit target, even mid-run.
        fire("waiting", tmp, session)
        assert sent[-1][0] == "send" and "Waiting on you" in sent[-1][2]
        assert state_of(session)["status_message_id"] == moved
        fire("progress", tmp, session, tool_name="TaskUpdate",
             tool_response={"taskId": "2", "statusChange": {"to": "completed"}})
        assert sent[-1][0] == "send", "must not edit across a ring: {}".format(sent)

    print("test_notify ok ({} calls, {} edits)".format(
        len(sent), sum(1 for s in sent if s[0] == "edit")))


if __name__ == "__main__":
    main()

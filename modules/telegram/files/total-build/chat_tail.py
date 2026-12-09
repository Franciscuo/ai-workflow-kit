#!/usr/bin/env python3
"""Highest Telegram message id anyone here knows about, kept in one file.

The notify hook keeps its checklist current by editing it in place, but that is
only correct while the checklist is still the last message in the chat. Once
anything has landed under it, an edit rewrites a message the developer has
already read and scrolled past, and Telegram does not re-notify on an edit, so
the update is never seen at all.

Nothing in the Bot API reports the last message in a chat, so every process that
puts one there records it: the notify hook, the poller (inbound messages and its
own replies), and voice.py.

Unknown means not-tail. Failing that way costs one extra message; failing the
other way silently rewrites the wrong one.

  python3 chat_tail.py --selfcheck
"""
import os

PATH = os.path.expanduser("~/.claude/total-build/chat-tail")


def read():
    try:
        with open(PATH) as fh:
            return int(fh.read().strip())
    except (OSError, ValueError):
        return 0


def note(message_id):
    """Record a message that just landed in the chat. Never raises."""
    try:
        mid = int(message_id)
    except (TypeError, ValueError):
        return
    if mid <= read():
        return
    try:
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        tmp = "{}.{}".format(PATH, os.getpid())
        with open(tmp, "w") as fh:
            fh.write(str(mid))
        os.replace(tmp, PATH)  # atomic, so a concurrent reader never tears
    except OSError:
        pass


def is_tail(message_id):
    """True only if message_id is provably the last message in the chat."""
    tail = read()
    if not tail:
        return False
    try:
        return int(message_id) == tail
    except (TypeError, ValueError):
        return False


def _selfcheck():
    global PATH
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        PATH = os.path.join(tmp, "chat-tail")
        assert read() == 0
        assert is_tail(1) is False, "nothing recorded yet, so nothing is the tail"

        note(10)
        assert read() == 10
        assert is_tail(10) is True
        assert is_tail(9) is False

        note(5)  # out of order, must not move the tail backwards
        assert read() == 10

        note(11)
        assert is_tail(10) is False, "a newer message means the old one is stale"
        assert is_tail(11) is True

        note(None), note("x"), note("")  # junk is ignored, never raises
        assert read() == 11
        assert is_tail("11") is True, "callers pass ids straight out of JSON"
    print("chat_tail selfcheck ok")


if __name__ == "__main__":
    _selfcheck()

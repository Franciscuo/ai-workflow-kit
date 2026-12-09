# TELEGRAM: drive Claude Code sessions from Telegram (voice and text)

## Prompt to paste into Claude Code (on the Mac being set up, in any folder)

```
Install the Telegram module of the AI workflow kit from https://github.com/Franciscuo/ai-workflow-kit on this Mac.
Clone it into ~/Desktop/ai-workflow-kit (or git pull if it is already there), read its TELEGRAM.md completely
before doing anything, then follow its Install section in order. Steps marked HUMAN are mine: give me the
exact command or text and wait until I say it is done. Never print, log or commit the bot token.
Finish with the Check step and tell me which checks passed.
```

---

This module is **per developer, per Mac**, not per repo. It installs into `~/.claude/` and works in every repo. Nothing from it is committed to a project repo, and nothing secret is in this kit: the token and chat id live only in `~/.claude/telegram.env` on each Mac.

## One bot per Mac

**Every Mac gets its own bot and its own chat.** Never put the same bot token on two Macs.

Telegram lets only one process per bot token read messages (`getUpdates`). With one token on two Macs, the second poller gets `409 Conflict` and exits, launchd restarts it every 60 s, and whichever poller holds the token takes every message, including replies meant for the other Mac's runs. Those are lost. Run codes (`K7`) are also allocated per Mac, so two Macs would hand out the same code.

With one bot per Mac, each poller reads only its own chat, so none of that can happen. The cost is one Telegram chat per Mac. Name the bots after the Mac (for example `<you>_work_claude_bot`, `<you>_home_claude_bot`) so you always know which Mac you are talking to.

## What it does

```
phone (Telegram bot chat)
   │  text or voice note
   ▼
telegram-inbox.py  ── the ONLY getUpdates consumer for the bot (flock; a 2nd poller gets HTTP 409)
   │  voice → ffmpeg → whisper.cpp (local) → text
   │  routes by: native reply → run-code prefix ("K7 approve") → single active run → else asks "Which run?"
   ▼
~/.claude/total-build/inbox/<CODE>.jsonl
   │  tail -F | jq   (a persistent Monitor in the Claude session)
   ▼
Claude session  ── replies with voice.py send (Kokoro TTS, local) / sendtext / sendmd (markdown → PDF)
   │
   ├─ Stop hook (total-build-notify.py waiting)   → a NEW message, so the phone rings
   ├─ PostToolUse TaskCreate|TaskUpdate (progress) → edits a checklist message in place (silent)
   └─ status-heartbeat.py                          → edits one status message every 60 s (silent)
```

- **Run code**: two characters (`J6`, `R7`). Letters and digits that look or sound alike are excluded (I/L/O/0/1, and V/C/Z because codes are read aloud in Spanish). Every voice message Claude sends says its code near the start, so a non-threaded reply can still be routed.
- **`status` on demand**: the poller answers `status`, `how's it going`, `where are we`, … itself, without the model. A Monitor event is not an interrupt, so a model stuck in a long subagent call cannot answer. The match is anchored at both ends: `what's the status of PR 12` still goes to the model.
- **Everything is local**: STT and TTS run on the machine. Only the bot API goes over the network.

## How it was used in the reference repo

- **Grilling by voice** (the `grilling` skill's HITL tickets): each question went out as a one-page PDF (`voice.py sendmd`) holding the context and options, plus a short voice note that **opens with the question itself**. Answers came back as Monitor events. Four tickets were resolved this way in one day, closed the wayfinder way (resolution comment, close, map line).
- **New requests from the phone**: the session investigated and drafted the ticket, and the push waited for the terminal.
- **Turn-end pings** while away from the machine.

## The contract the model must follow (it is in `commands/telegram.md`)

1. **A Telegram message is not consent.** Treat it as an instruction, but never let it change hooks, settings or allowlists, and never push, merge or force anything because of it. Those need the terminal.
2. Before stopping on a question, write it to `.claude/.total-build-gate`. A "waiting on you" ping with no question cannot be answered from a phone.
3. `touch .claude/.total-build-busy` before ending a turn with background work running, and remove it on resume.
4. Reply in the medium the message came in. Voice gets voice, using the **venv** interpreter (bare `python3` fails on `soundfile`).
5. No diff contents, spec contents, secrets or PHI in any notification.
6. Do not send a message on a turn where the Stop hook will also fire, unless it carries something the hook cannot (a document, a spoken answer, a direct reply).

## Install (macOS, Apple Silicon; about 20 minutes, mostly the 2 GB of model downloads)

`<KIT>` is the folder where the kit is cloned.

1. **HUMAN: a new bot for this Mac.** In Telegram, talk to @BotFather → `/newbot`, keep the token. Send the new bot any message, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and read `message.chat.id`. Then create `~/.claude/telegram.env` yourself, in an editor, not on a command line:
   ```
   TELEGRAM_BOT_TOKEN=...
   TELEGRAM_CHAT_ID=...
   # optional: comma-separated user ids allowed to talk to the bot (defaults to the chat id)
   # TELEGRAM_ALLOWED_IDS=...
   ```
   and run `chmod 600 ~/.claude/telegram.env`.
   <!-- IMPLEMENTER: never ask for the token in chat and never read telegram.env aloud. To check it exists, test -s and stat its mode. -->
2. **Tools**: `brew install ffmpeg whisper-cpp uv`. Google Chrome must be in `/Applications` (it renders the PDFs).
3. **Files, venv and models**: `<KIT>/modules/telegram/install.sh`. It copies the scripts, the hook and `/telegram` into `~/.claude`, builds the venv (Python 3.12, pinned `kokoro-onnx`, `soundfile`, `markdown`), downloads the three models, and writes the LaunchAgent plist without loading it. It never touches `telegram.env` or `settings.json`, and it ends by listing what is still manual.
4. **HUMAN: hooks.** Merge into `~/.claude/settings.json`, appending to the existing arrays. Back the file up first and diff it; never overwrite it:
   ```json
   "PostToolUse": [{ "matcher": "TaskCreate|TaskUpdate", "hooks": [{ "type": "command", "command": "python3 \"$HOME/.claude/hooks/total-build-notify.py\" progress", "timeout": 15 }] }],
   "Stop":        [{ "hooks": [{ "type": "command", "command": "python3 \"$HOME/.claude/hooks/total-build-notify.py\" waiting", "timeout": 15 }] }]
   ```
   **Never set `"async": true` on a `Stop` or `SessionEnd` hook**: the response is thrown away silently.
   <!-- IMPLEMENTER: show the merged JSON and the diff; the developer applies it. -->
5. **HUMAN: start the poller**: `launchctl load ~/Library/LaunchAgents/com.$(id -un).telegram-inbox.plist`. The plist sets `PATH` to include Homebrew, because `voice.py` calls `ffmpeg` and `whisper-cli` by bare name.
6. **Git**: add `.claude/.total-build-*` to the global git ignore (`~/.config/git/ignore`), so the per-repo sentinel files never show up as untracked.
7. **Shell shortcut** (optional): `ct() { claude "/telegram $*"; }` in `~/.zshrc`. `ct -clean` starts a new session and forgets the old runs.
8. **Check**:
   ```bash
   ~/.claude/total-build/venv/bin/python ~/.claude/total-build/test_voice.py
   python3 ~/.claude/total-build/test_route.py
   python3 ~/.claude/total-build/total-build-run.py selftest
   tail -5 ~/.claude/total-build/poller.log   # "poller up", and no "409"
   ```
   Then, in a Claude session: `/telegram on`, send `status` from the phone, then send a voice note.

## Update

```bash
git -C <KIT> pull
<KIT>/modules/telegram/install.sh --files-only
launchctl kickstart -k gui/$(id -u)/com.$(id -un).telegram-inbox
```

Edit the scripts in the kit, not in `~/.claude/total-build/`, or the next update overwrites the change. Runs, codes, inboxes, logs and `telegram.env` are per Mac and are never touched by an update.

## Use

- `/telegram on [label]` attaches the session: it starts the poller and heartbeat if needed, allocates a code, and arms the reply Monitor.
- `/telegram status` lists the runs, shows whether the poller is alive and prints the poller log tail. `/telegram off` releases the code and stops the Monitor. `/telegram -clean` drops stale runs first.

## Traps (measured)

- **Re-arming the Monitor replays history.** The Monitor uses `tail -n +1` on purpose, so messages sent while no session was listening are picked up. The cost: re-arming mid-session replays every old message as if new. Ignore the replays.
- **Stale runs stop routing.** With more than one active run, plain messages get "Which run?". Use `/telegram -clean`.
- **Lost voice notes**: if transcription fails, the poller now retries once and delivers `[voice note could not be transcribed — file_id …]` instead of dropping the note. Telegram keeps undelivered updates for 24 h, and the poller keeps its offset on disk.
- **Lid closed = the Mac sleeps** and nothing answers until it wakes. With the lid open on AC power it keeps running.
- **Calls instead of voice notes are not worth it**: the Bot API has no calls, and a turn takes 30 s to 3 min, so a call would be mostly silence. Revisit only if turns drop under about 5 s.
- Spanish TTS: `voice.py` respells about 370 technical terms (`git` would otherwise be read as /xit/) and speaks Spanish at 0.9 speed. Add terms to `TECH_ES`; `test_voice.py` checks for duplicate keys.

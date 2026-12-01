#!/usr/bin/env bash
# Stop: blocks the end of the turn until the worklog is saved, when an issue
# was created this turn or HEAD moved to a commit the user made after the last prompt.
. "$(dirname "$0")/lib.sh"
IN=$(cat)
[ "$(printf '%s' "$IN" | jq -r '.stop_hook_active // false' 2>/dev/null)" = "true" ] && exit 0

W=$(worklog_dir) || exit 0
S=$(head_file) || exit 0
R=$(here_root) || exit 0

NEED=""
[ -f "$W/.pending-save" ] && NEED=y

H=$(git -C "$R" rev-parse HEAD 2>/dev/null)
if [ -n "$H" ]; then
  P=$(cat "$S" 2>/dev/null)
  if [ -z "$P" ]; then
    mkdir -p "$W"; echo "$H" > "$S"
  elif [ "$H" != "$P" ]; then
    if head_is_new_and_mine "$(mtime "$S")"; then NEED=y; else echo "$H" > "$S"; fi
  fi
fi

[ -n "$NEED" ] || exit 0
jq -nc --arg r "A worklog save is due: an issue was created this turn and/or HEAD moved to a commit you made. Before ending the turn: save the current topic in .claude/worklog/ (dated section plus its INDEX.md line), add any durable fact to auto-memory, then run .claude/hooks/worklog-saved.sh. If the work is not worth an entry (a fixup or test commit), just run .claude/hooks/worklog-saved.sh." '{decision:"block",reason:$r}'

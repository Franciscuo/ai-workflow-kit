#!/usr/bin/env bash
# UserPromptSubmit: records HEAD for this checkout and adds a worklog reminder
# after a new own commit, or once a day while the tree is dirty and nothing was saved.
. "$(dirname "$0")/lib.sh"
cat >/dev/null

W=$(worklog_dir) || exit 0
S=$(head_file) || exit 0
R=$(here_root) || exit 0
H=$(git -C "$R" rev-parse HEAD 2>/dev/null) || exit 0
mkdir -p "$W"

P=$(cat "$S" 2>/dev/null)
SEEN=$(mtime "$S")
echo "$H" > "$S"

MSG=""
if [ -n "$P" ] && [ "$H" != "$P" ] && head_is_new_and_mine "$SEEN"; then
  MSG="HEAD moved to a commit you authored since the last prompt (another terminal, a ! command, or a past session). If it belongs to a topic worth keeping, save it: a dated section in .claude/worklog/<topic>.md plus its INDEX.md line, then run .claude/hooks/worklog-saved.sh."
fi

TODAY=$(date +%F)
if [ -z "$MSG" ] \
  && [ -n "$(git -C "$R" status --porcelain 2>/dev/null | head -1)" ] \
  && [ "$(cat "$W/.last-save" 2>/dev/null)" != "$TODAY" ] \
  && [ "$(cat "$W/.last-nudge" 2>/dev/null)" != "$TODAY" ]; then
  echo "$TODAY" > "$W/.last-nudge"
  MSG="The working tree has uncommitted changes and the worklog has not been saved today. Before this session ends, run /worklog save if the current topic holds findings or decisions worth keeping."
fi

[ -n "$MSG" ] || exit 0
jq -nc --arg m "$MSG" '{hookSpecificOutput:{hookEventName:"UserPromptSubmit",additionalContext:$m}}'

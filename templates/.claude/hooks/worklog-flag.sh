#!/usr/bin/env bash
# PostToolUse: records that an issue was created, so the Stop hook asks for a worklog save.
# Handles MCP create-issue tools and `gh issue create` run through Bash.
. "$(dirname "$0")/lib.sh"
IN=$(cat)
T=$(printf '%s' "$IN" | jq -r '.tool_name // empty' 2>/dev/null)
if [ "$T" = "Bash" ]; then
  printf '%s' "$IN" | jq -r '.tool_input.command // empty' | grep -qE '(^|[;&| ])gh +issue +create' || exit 0
fi
W=$(worklog_dir) || exit 0
mkdir -p "$W"
echo "${T:-create-issue} $(date '+%F %T')" >> "$W/.pending-save"

#!/usr/bin/env bash
# Shared helpers for the worklog hooks. Sourced, not executed.

# Absolute path of the main checkout, also when the session runs in a git worktree.
main_root() {
  local d
  d=$(git -C "${CLAUDE_PROJECT_DIR:-$PWD}" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || return 1
  dirname "$d"
}

# Top level of the checkout this session runs in (may be a worktree).
here_root() { git -C "${CLAUDE_PROJECT_DIR:-$PWD}" rev-parse --show-toplevel 2>/dev/null; }

worklog_dir() { local r; r=$(main_root) || return 1; echo "$r/.claude/worklog"; }

# File holding the last HEAD seen for this checkout, one per worktree.
head_file() {
  local w h
  w=$(worklog_dir) || return 1
  h=$(here_root) || return 1
  echo "$w/.last-head.$(basename "$h")"
}

# File modification time in epoch seconds (GNU stat first, then BSD stat).
mtime() { stat -c %Y "$1" 2>/dev/null || stat -f %m "$1" 2>/dev/null || echo 0; }

# True when HEAD is authored by the configured user and was committed after the given epoch.
head_is_new_and_mine() {
  local r a u t
  r=$(here_root) || return 1
  a=$(git -C "$r" log -1 --format=%ae 2>/dev/null)
  u=$(git -C "$r" config user.email 2>/dev/null)
  t=$(git -C "$r" log -1 --format=%ct 2>/dev/null)
  [ -n "$u" ] && [ "$a" = "$u" ] && [ "${t:-0}" -ge "${1:-0}" ]
}

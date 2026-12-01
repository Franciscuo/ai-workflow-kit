#!/usr/bin/env bash
# PostToolUse(Write|Edit|MultiEdit): formats and lints the one file just changed. Never blocks.
F=$(jq -r '.tool_input.file_path // empty')
[ -n "$F" ] && [ -f "$F" ] || exit 0
case "$F" in {{SOURCE_GLOB}}) ;; *) exit 0 ;; esac
case "$F" in {{SOURCE_EXTS}}) ;; *) exit 0 ;; esac
cd "${CLAUDE_PROJECT_DIR:-$PWD}" || exit 0
{{FORMAT_FILE_CMD}} >/dev/null 2>&1 || true
{{LINT_FILE_CMD}} >/dev/null 2>&1 || true
exit 0

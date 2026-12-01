#!/usr/bin/env bash
# Run after saving the worklog: clears the pending flag and records HEAD and today as saved.
. "$(dirname "$0")/lib.sh"
W=$(worklog_dir) || exit 1
S=$(head_file) || exit 1
R=$(here_root) || exit 1
mkdir -p "$W"
rm -f "$W/.pending-save"
git -C "$R" rev-parse HEAD > "$S" 2>/dev/null
date +%F > "$W/.last-save"
echo "worklog marked as saved"

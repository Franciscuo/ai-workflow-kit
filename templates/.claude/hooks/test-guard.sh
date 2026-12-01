#!/usr/bin/env bash
# PreToolUse(Bash): denies test commands that would run far more than one file.
# Edit RUNNER and the deny rules for this repo's test runner; delete rules that do not apply.
C=$(jq -r '.tool_input.command // empty')
[ -n "$C" ] || exit 0

RUNNER='(^|[;&| ])(npx +|pnpm +|yarn +)?(jest|vitest|nx|pytest|go +test)( |$)'
printf '%s' "$C" | grep -qE "$RUNNER" || exit 0

R=""
deny() { printf '%s' "$C" | grep -qE -- "$1" && R="$R $2"; }

# jest 30 renamed --testPathPattern to --testPathPatterns and silently ignores the old flags.
deny '--testFile|--testPathPattern( |=|$)' "jest silently ignores --testFile and --testPathPattern, so this runs every spec. Use --testPathPatterns."
deny 'nx +run-many +.*-t +test|nx +run-many +--target=test' "nx run-many runs every project's tests."
printf '%s' "$C" | grep -qE 'nx +affected' && ! printf '%s' "$C" | grep -q -- '--parallel=1' && R="$R nx affected without --parallel=1 fans out across projects."
deny '(^|[;&| ])(npx +)?(jest|vitest)( +--runInBand)? *$' "jest/vitest with no path runs the whole suite."
deny '(^|[;&| ])pytest *$' "pytest with no path runs the whole suite."
deny 'go +test +\./\.\.\.' "go test ./... runs every package."

[ -n "$R" ] || exit 0
jq -nc --arg r "BLOCKED (bounded-test guard):$R Run one file: {{TEST_ONE_FILE_CMD}} and check the output ends with '{{TEST_ONE_FILE_PROOF}}'. If it shows more, the filter did not apply. Whole-suite runs need the developer to ask for them." \
  '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'

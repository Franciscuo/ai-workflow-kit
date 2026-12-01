---
name: {{PREFIX}}-reuse
description: "Use BEFORE writing any validation, guard, auth check, pipe or middleware, error type, response wrapper, DTO decorator, query/filter parsing, date or timezone handling, storage upload/download (signed URLs), logger, or test harness in {{ORG_NAME}}, and before adding a new route or request DTO. The shared libraries already ship these; the recurring failure is building a second copy because nobody looked."
metadata:
  x-{{PREFIX}}-meta:
    last_verified_sha: "{{INSTALL_SHA}}"
    last_verified_at: "{{INSTALL_AT}}"
    watched_paths:
      - "<<FILL: quoted pathspec of each shared library's source, e.g. libs/common/src/**>>"
    human_authored_blocks: 0
    notes: "Initial version."
---

# Reuse before you build

**The rule:** if it smells cross-cutting (validation, auth, errors, query parsing, dates, storage, test setup), it probably already exists in the shared libraries. Look first. Do not write a second one.

## The 60-second check

Run these before writing the thing, not after.

```bash
<<FILL: 3-5 real commands for this repo, for example:
# what the shared library exports
cat libs/common/src/index.ts
# is there already a pipe / guard / middleware for this?
ls libs/common/src/lib/pipes/ libs/auth/src/lib/guards/
# search by intent, not filename
rg -l "<what you are about to write>" libs/ --type ts | grep -v spec
# find an existing caller and copy its shape
rg "@Param\('accountId'" apps/ --type ts | head>>
```

The last one matters most: **find an existing caller and copy its shape.** The house pattern is whatever most callers already do.

## What already exists

Verify at HEAD before quoting; this list is a starting point.

| Need | Use | Import from | Copy this caller |
| --- | --- | --- | --- |
| <<FILL: one row per shared building block: validation of ids, auth/authz decorators or middleware, role checks, error type + how to map it to an HTTP status, response/OpenAPI decorators, pagination/filter parsing, date/timezone helper, storage client and signed URLs, logger, test module factory, request context>> | | | |

## Traps the list will not save you from

<<FILL: 2-4 real traps found while researching, each with the file that proves it. For example: a global validation pipe that does not validate nested objects without an extra decorator; an error helper whose second argument is not the status code.>>

## If it does not exist yet

Put it in the shared library, not in the app, if a second caller is plausible. Export it from the barrel. Add a row to the table above in the same PR.

---
name: {{PREFIX}}-database
description: "Use BEFORE touching the {{ORG_NAME}} database: editing the schema, writing or applying a migration, adding a table or column, or reading data in a non-local environment. Covers how migrations are actually applied per environment, how to read shared environments safely, and the invariants that bite."
metadata:
  x-{{PREFIX}}-meta:
    last_verified_sha: "{{INSTALL_SHA}}"
    last_verified_at: "{{INSTALL_AT}}"
    watched_paths:
      - "<<FILL: schema and migrations paths, e.g. db/schema.prisma, db/migrations/**>>"
    human_authored_blocks: 0
    notes: "Initial version."
---

# The {{ORG_NAME}} database

<<FILL: engine, ORM or query layer, and the schema source of truth (file path).>>

## Read this first: how migrations reach each environment

<<FILL: the truth, checked in CI/CD config, not assumed. Does deploying code apply migrations? Which job does it, how is it triggered, does it need approval? If nothing applies them automatically, say so in bold and give the exact manual procedure.>>

## Local

<<FILL: start the DB, apply migrations, reset, seed. Real commands.>>

## Reading shared environments

<<FILL: the approved read-only path (replica, read-only role, data API, bastion), the exact command shape, and the rule: never write, never paste customer data ({{SENSITIVE_DATA}}) into tickets, PRs or chat.>>

## Invariants that bite

<<FILL: 3-6 real ones, each with proof. Typical candidates: entities referenced by id with no foreign key; unique or partial indexes that exist only in migration SQL and not in the schema file; JSON columns with no validation; id type and length; soft-delete columns every query must filter; timezone of timestamp columns.>>

## When you add a migration

1. <<FILL: generate command>>
2. Read the generated SQL. Check it is additive, or that destructive steps are intended and backfilled.
3. A new column that the ORM selects on every query must exist in the environment before the code that reads it is deployed. <<FILL: confirm whether this applies here.>>
4. <<FILL: how to apply it in each shared environment and who approves.>>

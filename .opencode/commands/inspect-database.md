---
description: Safely inspect YOURGUILTY database schema, migrations, connectivity and role permissions without mutations
---

Inspect the YOURGUILTY database for `$ARGUMENTS` (default: schema and migration state) using read-only methods only.

Use Alembic metadata/current/heads and the PostgreSQL Toolbox MCP (or a read-only role connection) configured with the dedicated `readonly_eval` role; never use `app` or `truth_rw` credentials for inspection, never connect to unrelated/EMR databases, and never print passwords or secret connection strings. If the Toolbox or database is unavailable, diagnose configuration/connectivity without changing data or falling back to another database.

Report: connection target (non-secret host/port/database/role), migration heads/current state if available, relevant tables/columns/schemas, confirmation that inspection is read-only, permission boundaries observed (including inability to read/mutate unauthorized schemas or tables), and any mismatch with `docs/DATA_MODEL.md` or migrations. Do not run INSERT/UPDATE/DELETE/ALTER/DROP/TRUNCATE/RESET commands.

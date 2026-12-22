# Database Migrations (Alembic)

Run all commands from `krikbuzz/backend/` with `DATABASE_URL` configured in `.env` (or exported in the shell).

## Common commands

```powershell
# Apply all migrations to the latest revision
.\.venv\Scripts\alembic.exe upgrade head

# Check current applied revision
.\.venv\Scripts\alembic.exe current

# View migration history
.\.venv\Scripts\alembic.exe history --verbose

# Generate SQL offline without connecting to a database (PostgreSQL dialect)
.\.venv\Scripts\alembic.exe upgrade head --sql
```

## Rollback commands

```powershell
# Roll back the most recent migration
.\.venv\Scripts\alembic.exe downgrade -1

# Roll back all migrations to an empty schema
.\.venv\Scripts\alembic.exe downgrade base
```

## Creating a new migration

1. Add/update models under `app/models/` and ensure they are imported in `app/models/__init__.py`.
2. Generate and review the migration:

```powershell
.\.venv\Scripts\alembic.exe revision --autogenerate -m "describe_change"
```

3. Review the generated `upgrade()` and `downgrade()` functions before applying.

## Sequence number (`balls.seq`) scope

`balls.seq` increases monotonically **per `match_id` across innings** (`UNIQUE (match_id, seq)`). This matches the match-scoped WebSocket live delivery and replay contract.

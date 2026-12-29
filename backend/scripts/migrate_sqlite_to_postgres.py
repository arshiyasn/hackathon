"""Non-destructive SQLite -> PostgreSQL migration helper for CivicFix AI.

Opens the source SQLite database strictly in read-only mode (never modifies or deletes
local files or records), copies rows in foreign-key dependency order, resets PostgreSQL
sequences, and prints only table names and row counts (never passwords/hashes/tokens/PII).

Usage (dry run first):
    python scripts/migrate_sqlite_to_postgres.py --sqlite civicfix_dev.db --dry-run

Usage (actual migration, requires DATABASE_URL pointing to PostgreSQL):
    python scripts/migrate_sqlite_to_postgres.py --sqlite civicfix_dev.db --postgres "$DATABASE_URL"
"""

import argparse
import os
import sqlite3
import sys
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import MetaData, Boolean, DateTime, JSON, create_engine, inspect, select, text

# Dependency-ordered tables (parents before children)
TABLE_ORDER = [
    "municipalities",
    "region_wards",
    "departments",
    "users",
    "admin_region_permissions",
    "categories",
    "platform_settings",
    "complaint_sequences",
    "complaints",
    "complaint_images",
    "complaint_assignments",
    "complaint_status_history",
    "ai_verifications",
    "complaint_supports",
    "complaint_escalations",
    "priority_history",
    "notifications",
    "feedback",
    "region_change_requests",
    "password_reset_tokens",
    "audit_logs",
]


def _normalize_pg_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def _coerce_value(val, col_type):
    if val is None:
        return None
    if isinstance(col_type, Boolean):
        if isinstance(val, bool):
            return val
        if isinstance(val, int):
            return bool(val)
        if isinstance(val, str):
            return val.strip().lower() in ("1", "true", "t", "yes")
    if isinstance(col_type, JSON) and isinstance(val, str):
        import json

        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return val
    if isinstance(col_type, DateTime) and isinstance(val, str):
        from datetime import datetime

        clean = val.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(clean)
            return dt.replace(tzinfo=None) if dt.tzinfo else dt
        except ValueError:
            return val
    return val


def _list_sqlite_tables(conn: sqlite3.Connection) -> set[str]:
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    return {row[0] for row in cur.fetchall()}


def _open_sqlite_readonly(path: Path) -> sqlite3.Connection:
    resolved = path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"SQLite database not found: {resolved}")
    uri = f"file:{quote(str(resolved).replace(os.sep, '/'))}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def migrate(sqlite_path: Path, postgres_url: str | None, *, dry_run: bool, skip_existing: bool) -> int:
    src = _open_sqlite_readonly(sqlite_path)
    src_tables = _list_sqlite_tables(src)

    print(f"Source SQLite (read-only): {sqlite_path.resolve()}")
    referenced_images: set[str] = set()
    for table_name in TABLE_ORDER:
        if table_name not in src_tables:
            continue
        cnt = src.execute(f'SELECT COUNT(*) FROM "{table_name}"').fetchone()[0]
        print(f"  [src] {table_name}: {cnt} row(s)")
        if table_name == "complaint_images":
            for (fname,) in src.execute('SELECT stored_filename FROM "complaint_images"'):
                if fname:
                    referenced_images.add(Path(fname).name)
        elif table_name == "complaints":
            for img_p, res_p in src.execute('SELECT image_path, resolution_image_path FROM "complaints"'):
                if img_p:
                    referenced_images.add(Path(img_p).name)
                if res_p:
                    referenced_images.add(Path(res_p).name)

    print(f"Unique image filenames referenced in DB: {len(referenced_images)}")
    if dry_run:
        print("Dry run complete — no target database changes made.")
        src.close()
        return 0

    if not postgres_url:
        print("ERROR: --postgres or DATABASE_URL is required unless --dry-run is specified.", file=sys.stderr)
        src.close()
        return 2

    pg_url = _normalize_pg_url(postgres_url.strip())
    if pg_url.lower().startswith("sqlite:"):
        print("ERROR: Target URL must be PostgreSQL, not SQLite.", file=sys.stderr)
        src.close()
        return 2

    engine = create_engine(pg_url, pool_pre_ping=True)
    meta = MetaData()
    meta.reflect(bind=engine)
    dst_insp = inspect(engine)
    dst_tables = set(dst_insp.get_table_names())

    missing_tables = [t for t in TABLE_ORDER if t in src_tables and t not in dst_tables]
    if missing_tables:
        print(
            f"ERROR: Target PostgreSQL is missing migrated tables: {missing_tables}. "
            "Run `flask --app wsgi db upgrade` first.",
            file=sys.stderr,
        )
        src.close()
        return 3

    with engine.begin() as dst_conn:
        if not skip_existing:
            non_empty = []
            for t in TABLE_ORDER:
                if t in dst_tables:
                    existing_cnt = dst_conn.execute(text(f'SELECT COUNT(*) FROM "{t}"')).scalar() or 0
                    if existing_cnt > 0:
                        non_empty.append((t, existing_cnt))
            if non_empty:
                print(
                    f"ABORTING: Target PostgreSQL already contains rows: {non_empty}. "
                    "Re-run with --skip-existing only if you intend to append missing rows safely.",
                    file=sys.stderr,
                )
                src.close()
                return 4

        print("Copying rows into PostgreSQL inside a single transaction...")
        for table_name in TABLE_ORDER:
            if table_name not in src_tables or table_name not in meta.tables:
                continue
            table = meta.tables[table_name]
            dst_cols = {c.name: c.type for c in table.columns}
            pk_cols = [c.name for c in table.primary_key.columns]

            cur = src.execute(f'SELECT * FROM "{table_name}"')
            rows = cur.fetchall()
            if not rows:
                print(f"  [dst] {table_name}: 0 rows (skipped)")
                continue

            existing_pks = set()
            if skip_existing and pk_cols:
                pk_select = select(*(table.c[col] for col in pk_cols))
                existing_pks = {tuple(r) for r in dst_conn.execute(pk_select).fetchall()}

            batch = []
            skipped = 0
            for row in rows:
                record = {}
                for key in row.keys():
                    if key in dst_cols:
                        record[key] = _coerce_value(row[key], dst_cols[key])
                if skip_existing and pk_cols:
                    pk_val = tuple(record.get(col) for col in pk_cols)
                    if pk_val in existing_pks:
                        skipped += 1
                        continue
                batch.append(record)

            if batch:
                dst_conn.execute(table.insert(), batch)
            print(f"  [dst] {table_name}: inserted {len(batch)}, skipped {skipped}")

        # Reset PostgreSQL sequences for single integer primary keys
        if engine.dialect.name == "postgresql":
            for table_name in TABLE_ORDER:
                if table_name not in meta.tables:
                    continue
                table = meta.tables[table_name]
                pk_cols = [c for c in table.primary_key.columns]
                if len(pk_cols) == 1 and str(pk_cols[0].type).upper().startswith("INT"):
                    pk_name = pk_cols[0].name
                    seq = dst_conn.execute(
                        text("SELECT pg_get_serial_sequence(:tbl, :col)"),
                        {"tbl": table_name, "col": pk_name},
                    ).scalar()
                    if seq:
                        dst_conn.execute(
                            text(
                                f"SELECT setval(:seq, COALESCE((SELECT MAX(\"{pk_name}\") FROM \"{table_name}\"), 1), "
                                f"(SELECT COUNT(*) > 0 FROM \"{table_name}\"))"
                            ),
                            {"seq": seq},
                        )

    print("Migration transaction committed successfully.")
    if referenced_images:
        print("\nImage files to upload to Render Persistent Disk (/var/data/uploads):")
        for name in sorted(referenced_images):
            print(f"  - {name}")
    src.close()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate CivicFix AI SQLite data safely into PostgreSQL.")
    parser.add_argument("--sqlite", required=True, help="Path to source SQLite DB (opened read-only).")
    parser.add_argument("--postgres", default=os.getenv("DATABASE_URL", ""), help="Target PostgreSQL URL.")
    parser.add_argument("--dry-run", action="store_true", help="Inspect row counts and image files without writing.")
    parser.add_argument("--skip-existing", action="store_true", help="Skip rows whose primary key already exists.")
    args = parser.parse_args()
    return migrate(Path(args.sqlite), args.postgres, dry_run=args.dry_run, skip_existing=args.skip_existing)


if __name__ == "__main__":
    raise SystemExit(main())

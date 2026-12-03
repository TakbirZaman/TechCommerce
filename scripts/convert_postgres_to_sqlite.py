#!/usr/bin/env python3
"""
Convert a PostgreSQL dump (techcommerce_postgres.sql) into a SQLite
database (techcommerce.db). Also supports live Postgres via DATABASE_URL.

Usage:
  python scripts/convert_postgres_to_sqlite.py                     # from techcommerce_postgres.sql -> techcommerce.db
  python scripts/convert_postgres_to_sqlite.py --from-dump path.sql --to-db out.db
  python scripts/convert_postgres_to_sqlite.py --from-live          # DATABASE_URL must point at Postgres

The dump is expected to be the output of convert_sqlite_to_postgres.py
or pg_dump (plain INSERTs). The script recreates schema via
core.database.Base.metadata (SQLite-compatible) and then bulk-inserts
rows, remapping Postgres types (TRUE/FALSE, ::json, SERIAL sequences) to
SQLite.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sqlite3
import sys
from typing import Any

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

# Ensure SQLite mode for schema creation
import os  # noqa: E402

os.environ.setdefault("DATABASE_URL", "sqlite:///./techcommerce.db")


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Postgres dump -> SQLite converter")
    p.add_argument("--from-dump", default=str(PROJECT_ROOT / "techcommerce_postgres.sql"), help="Path to postgres .sql dump")
    p.add_argument("--to-db", default=str(PROJECT_ROOT / "techcommerce.db"), help="Path to output SQLite db")
    p.add_argument("--from-live", action="store_true", help="Copy from live Postgres DATABASE_URL instead of dump")
    p.add_argument("--force", action="store_true", help="Overwrite existing SQLite file")
    return p.parse_args()


def _ensure_no_overwrite(path: pathlib.Path, force: bool) -> None:
    if path.exists() and not force:
        print(f"Refusing to overwrite existing {path} (use --force).")
        sys.exit(1)


def _recreate_sqlite_schema(to_db: pathlib.Path) -> sqlite3.Connection:
    """Create fresh SQLite file with schema from SQLAlchemy metadata."""
    if to_db.exists():
        to_db.unlink()
    # Import models so metadata is populated
    # Create a temporary engine bound to the target file so Base.metadata
    # generates SQLite DDL (AUTOINCREMENT, JSON->TEXT, etc.).
    from sqlalchemy import create_engine as _create_engine

    from core.database import Base, engine  # noqa: F401

    sqlite_url = f"sqlite:///{to_db}"
    e = _create_engine(sqlite_url, connect_args={"check_same_thread": False})
    # Import all models for side effect
    import core.models.advisor  # noqa: F401
    import core.models.catalog  # noqa: F401
    import core.models.commerce  # noqa: F401
    import core.models.comparison  # noqa: F401
    import core.models.notification  # noqa: F401
    import core.models.operations  # noqa: F401
    import core.models.pc_builder  # noqa: F401
    import core.models.rbac  # noqa: F401
    import core.models.specification  # noqa: F401
    import core.models.user  # noqa: F401

    Base.metadata.create_all(bind=e)
    e.dispose()
    con = sqlite3.connect(str(to_db))
    con.execute("PRAGMA foreign_keys=OFF")
    return con


def _parse_insert_line(line: str) -> tuple[str, list[str], list[str]] | None:
    """
    Parse `INSERT INTO <table> ("col1", "col2") VALUES ('a', 'b');`
    Returns (table, cols, raw_value_exprs) or None if not an INSERT.
    """
    line = line.strip()
    if not line.startswith("INSERT INTO"):
        return None
    # Regex: INSERT INTO <table> (<cols>) VALUES (<vals>);
    m = re.match(r"INSERT INTO\s+(\S+)\s*\((.+?)\)\s*VALUES\s*\((.*)\)\s*;\s*$", line, re.DOTALL)
    if not m:
        return None
    table, cols_raw, vals_raw = m.groups()
    # Strip quotes from table (may be quoted)
    table = table.strip('"')
    cols = [c.strip().strip('"') for c in cols_raw.split(",")]
    # Split vals on commas not inside quotes — use a simple state machine
    vals: list[str] = []
    cur = ""
    in_q = False
    esc = False
    for ch in vals_raw:
        if esc:
            cur += ch
            esc = False
            continue
        if ch == "\\":
            # Postgres escapes with doubled '' not backslash, but keep as-is
            cur += ch
            continue
        if ch == "'" and not esc:
            in_q = not in_q
            cur += ch
            continue
        if ch == "," and not in_q:
            vals.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur:
        vals.append(cur.strip())
    return table, cols, vals


def _pg_value_to_sqlite(val_expr: str) -> Any:
    """Convert a Postgres literal expression to a Python value for sqlite."""
    v = val_expr.strip()
    if v == "NULL":
        return None
    if v == "TRUE":
        return 1
    if v == "FALSE":
        return 0
    # DECODE('hex','hex')
    m = re.match(r"DECODE\('([0-9a-fA-F]+)',\s*'hex'\)", v)
    if m:
        return bytes.fromhex(m.group(1))
    # Quoted string: '...'
    if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
        inner = v[1:-1]
        # Postgres escapes '' as ''
        inner = inner.replace("''", "'")
        inner = inner.replace("\\\\", "\\")
        return inner
    # Numeric
    try:
        if "." in v or "e" in v.lower():
            return float(v)
        return int(v)
    except ValueError:
        return v


def _import_dump(dump_path: pathlib.Path, con: sqlite3.Connection) -> dict[str, int]:
    txt = dump_path.read_text(encoding="utf-8")
    # Drop comment lines and sequence resets
    lines = [ln for ln in txt.splitlines() if ln.strip() and not ln.strip().startswith("--") and "setval" not in ln.lower()]
    # Re-join to handle multi-line INSERTs if any (unlikely for this dump)
    joined = "\n".join(lines)
    # Split on `);` boundaries
    counts: dict[str, int] = {}
    cur = con.cursor()
    for raw_line in joined.splitlines():
        parsed = _parse_insert_line(raw_line)
        if not parsed:
            continue
        table, cols, vals_raw = parsed
        if table == "sqlite_sequence":
            continue
        vals = [_pg_value_to_sqlite(v) for v in vals_raw]
        placeholders = ", ".join(["?"] * len(vals))
        col_list = ", ".join(f'"{c}"' for c in cols)
        try:
            cur.execute(f'INSERT INTO "{table}" ({col_list}) VALUES ({placeholders})', vals)
            counts[table] = counts.get(table, 0) + 1
        except Exception as e:
            print(f"WARN: failed insert into {table} ({e}): {raw_line[:200]}")
    con.commit()
    # Fix sqlite_sequence
    try:
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in cur.fetchall()]
        for t in tables:
            try:
                cur.execute(f'SELECT MAX(id) FROM "{t}"')
                mx = cur.fetchone()[0]
                if mx is not None:
                    cur.execute("UPDATE sqlite_sequence SET seq=? WHERE name=?", (mx, t))
                    if cur.rowcount == 0:
                        cur.execute("INSERT INTO sqlite_sequence(name,seq) VALUES (?,?)", (t, mx))
            except Exception:
                pass
        con.commit()
    except Exception:
        pass
    return counts


def _import_live(con: sqlite3.Connection) -> dict[str, int]:
    """Copy from live Postgres DATABASE_URL via SQLAlchemy introspection."""
    db_url = os.getenv("DATABASE_URL")
    if not db_url or "postgres" not in db_url:
        print("DATABASE_URL must point at Postgres for --from-live")
        sys.exit(1)
    from sqlalchemy import MetaData, create_engine, text

    pg_engine = create_engine(db_url)
    # Reflect source
    src_meta = MetaData()
    src_meta.reflect(bind=pg_engine)
    # Target connection is already created with schema; just copy rows
    # Use SQLAlchemy to read from pg and insert into sqlite via sqlite3
    counts: dict[str, int] = {}
    cur = con.cursor()
    with pg_engine.connect() as pg_con:
        for tbl_name in src_meta.tables:
            if tbl_name == "alembic_version":
                continue
            rows = pg_con.execute(text(f'SELECT * FROM "{tbl_name}"')).fetchall()
            if not rows:
                continue
            # Get column names from first row
            result = pg_con.execute(text(f'SELECT * FROM "{tbl_name}" LIMIT 0'))
            cols = list(result.keys())
            col_list = ", ".join(f'"{c}"' for c in cols)
            placeholders = ", ".join(["?"] * len(cols))
            for row in rows:
                vals = list(row)
                # Normalize booleans -> int for sqlite
                vals = [1 if v is True else 0 if v is False else v for v in vals]
                cur.execute(f'INSERT INTO "{tbl_name}" ({col_list}) VALUES ({placeholders})', vals)
            counts[tbl_name] = len(rows)
    con.commit()
    pg_engine.dispose()
    return counts


def main() -> None:
    args = _parse_args()
    to_db = pathlib.Path(args.to_db)
    _ensure_no_overwrite(to_db, args.force) if to_db.exists() and not args.force and not args.from_live else None
    # For --from-live we always recreate; for dump we respect --force
    if to_db.exists() and args.force:
        to_db.unlink()

    print(f"Creating SQLite schema at {to_db} ...")
    con = _recreate_sqlite_schema(to_db)
    try:
        if args.from_live:
            print("Copying from live Postgres ...")
            counts = _import_live(con)
        else:
            dump_path = pathlib.Path(args.from_dump)
            if not dump_path.exists():
                print(f"Dump not found: {dump_path}")
                sys.exit(1)
            print(f"Importing dump {dump_path} ...")
            counts = _import_dump(dump_path, con)
        print("Done. Rows per table:")
        for tbl, n in sorted(counts.items()):
            print(f"  {tbl}: {n}")
        print(f"\nSQLite database ready at {to_db}")
        print("Verify with: sqlite3 techcommerce.db 'select count(*) from products;'")
    finally:
        con.close()


if __name__ == "__main__":
    main()

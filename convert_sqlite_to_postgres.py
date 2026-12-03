#!/usr/bin/env python3
"""Convert SQLite database to PostgreSQL format."""

import re
import sqlite3
from datetime import datetime


def escape_pg(value):
    """Escape value for PostgreSQL."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, bytes):
        return f"DECODE('{value.hex()}', 'hex')"
    s = str(value)
    s = s.replace("\\", "\\\\")
    s = s.replace("'", "''")
    return f"'{s}'"


def convert_schema(sqlite_schema):
    """Convert SQLite schema to PostgreSQL."""
    pg = sqlite_schema

    # Auto-increment
    pg = pg.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")

    # Boolean defaults
    pg = re.sub(r"DEFAULT\s+0(?!\d)", "DEFAULT FALSE", pg)
    pg = re.sub(r"DEFAULT\s+1(?!\d)", "DEFAULT TRUE", pg)

    # SQLite-specific SQL to remove
    pg = re.sub(r"CREATE TABLE sqlite_sequence.*?;", "", pg, flags=re.DOTALL)

    # Remove SQLite-specific pragmas
    pg = re.sub(r"PRAGMA.*?;", "", pg)

    return pg


def main():
    sqlite_path = "techcommerce.db"
    output_path = "techcommerce_postgres.sql"

    conn = sqlite3.connect(sqlite_path)
    cursor = conn.cursor()

    # Get all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cursor.fetchall() if row[0] != "sqlite_sequence"]

    # Get schema
    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' ORDER BY name")
    schemas = [row[0] for row in cursor.fetchall() if row[0] and "sqlite_sequence" not in row[0]]

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("-- PostgreSQL dump of TechCommerce SQLite database\n")
        f.write(f"-- Generated: {datetime.now().isoformat()}\n\n")

        # Write schema
        f.write("-- Schema\n\n")
        for schema in schemas:
            f.write(convert_schema(schema) + ";\n\n")

        # Write data
        f.write("-- Data\n\n")
        for table in tables:
            cursor.execute(f"SELECT * FROM [{table}]")
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()

            if not rows:
                continue

            f.write(f"-- Data for table: {table}\n")
            for row in rows:
                values = ", ".join(escape_pg(v) for v in row)
                cols = ", ".join(f'"{c}"' for c in columns)
                f.write(f"INSERT INTO {table} ({cols}) VALUES ({values});\n")
            f.write("\n")

        # Write sequences
        f.write("-- Reset sequences\n")
        for table in tables:
            cursor.execute(f"SELECT MAX(id) FROM [{table}]")
            result = cursor.fetchone()
            if result and result[0] is not None:
                f.write(f"SELECT setval('{table}_id_seq', (SELECT MAX(id) FROM {table}));\n")

    conn.close()
    print(f"PostgreSQL dump written to {output_path}")
    print(f"Tables: {len(tables)}")


if __name__ == "__main__":
    main()

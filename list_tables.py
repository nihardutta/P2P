"""
list_tables.py
==============
Connects to procurement.db and prints all tables with their record counts.

Run:
    python list_tables.py
"""

import sqlite3
import os

DB_NAME = "procurement.db"


def list_tables(db_path: str = DB_NAME) -> None:
    if not os.path.exists(db_path):
        print(f"  [ERROR]  Database '{db_path}' not found.")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """)
    tables = [row[0] for row in cursor.fetchall()]

    if not tables:
        print("  No tables found.")
        conn.close()
        return

    print(f"\n  Database : {db_path}")
    print(f"  {'Table':<35} {'Record Count':>12}")
    print(f"  {'-'*35} {'-'*12}")

    total_records = 0
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM '{table}'")
        count = cursor.fetchone()[0]
        total_records += count
        print(f"  {table:<35} {count:>12,}")

    print(f"  {'-'*35} {'-'*12}")
    print(f"  {'TOTAL':<35} {total_records:>12,}\n")

    conn.close()


if __name__ == "__main__":
    list_tables(DB_NAME)
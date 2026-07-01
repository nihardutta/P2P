"""
list_records.py
===============
Module to list all records from a given table in procurement.db.
Can print to the console in a formatted table layout, or export to a CSV file.

Usage (command line):
    python list_records.py <table_name>
    python list_records.py suppliers
    python list_records.py purchase_orders --csv            # saved one level above procurement.db
    python list_records.py rfq_lines --csv --output my_file.csv
    python list_records.py --list-tables

Usage (import):
    from list_records import list_records, export_csv

    list_records("suppliers")
    list_records("purchase_orders", max_col_width=35)

    path = export_csv("suppliers")
    path = export_csv("purchase_orders", output_path="exports/pos.csv")
"""

import csv
import os
import sqlite3
import sys
from datetime import datetime

DB_NAME = "procurement.db"
DEFAULT_MAX_COL_WIDTH = 28
MIN_COL_WIDTH = 4


# ─── Shared: fetch from DB ─────────────────────────────────────────────────────

def _fetch(table_name: str, db_path: str):
    """
    Return (columns, rows) for the given table, or (None, None) on error.
    Prints an error message and lists available tables if the table is not found.
    """
    if not os.path.exists(db_path):
        print(f"\n  [ERROR]  Database '{db_path}' not found.")
        return None, None

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    exists = cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    ).fetchone()

    if not exists:
        available = _get_table_names(cursor)
        print(f"\n  [ERROR]  Table '{table_name}' not found in '{db_path}'.")
        print(f"  Available tables: {', '.join(available) if available else 'none'}\n")
        conn.close()
        return None, None

    cursor.execute(f"SELECT * FROM '{table_name}'")
    rows = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description]
    conn.close()
    return columns, rows


# ─── Console output ────────────────────────────────────────────────────────────

def list_records(
    table_name: str,
    db_path: str = DB_NAME,
    max_col_width: int = DEFAULT_MAX_COL_WIDTH,
) -> int:
    """
    Print all records from the given table in a formatted console table.

    Parameters
    ----------
    table_name    : Name of the table to query.
    db_path       : Path to the SQLite database file.
    max_col_width : Maximum character width per column; longer values are
                    truncated with '…'. Minimum enforced: 4.

    Returns
    -------
    Number of rows printed (0 if table is empty or not found).
    """
    columns, rows = _fetch(table_name, db_path)
    if columns is None or rows is None:
        return 0

    _print_table(table_name, columns, rows, max(max_col_width, MIN_COL_WIDTH), db_path)
    return len(rows)


def _truncate(value: str, width: int) -> str:
    return value if len(value) <= width else value[: width - 1] + "..."


def _print_table(table_name, columns, rows, max_col_width, db_path):
    col_widths = []
    for i, col in enumerate(columns):
        max_val_len = max(
            (len(str(row[i])) if row[i] is not None else 4 for row in rows),
            default=len(col),
        )
        col_widths.append(min(max(len(col), max_val_len), max_col_width))

    sep    = "  " + "-+-".join("-" * w for w in col_widths)
    header = "  " + " | ".join(
        col.upper().ljust(col_widths[i]) for i, col in enumerate(columns)
    )

    print()
    print(f"  Table   : {table_name}")
    print(f"  Database: {db_path}")
    print(f"  Rows    : {len(rows)}")
    print()
    print(header)
    print(sep)

    if not rows:
        print(f"  {'(no records)'.center(len(sep) - 2)}")
    else:
        for row in rows:
            cells = [
                _truncate("" if val is None else str(val), col_widths[i]).ljust(col_widths[i])
                for i, val in enumerate(row)
            ]
            print("  " + " | ".join(cells))

    print(sep)
    print(f"  {len(rows)} record(s)\n")


# ─── CSV export ────────────────────────────────────────────────────────────────

def export_csv(
    table_name: str,
    db_path: str = DB_NAME,
    output_path: str | None = None,
) -> str | None:
    """
    Export all records from the given table to a CSV file.

    Parameters
    ----------
    table_name  : Name of the table to export.
    db_path     : Path to the SQLite database file.
    output_path : Destination CSV file path. If omitted, defaults to
                  '<table_name>_<YYYYMMDD_HHMMSS>.csv' one level above db_path.

    Returns
    -------
    Path of the CSV file written, or None if the table was not found.
    """
    columns, rows = _fetch(table_name, db_path)
    if columns is None or rows is None:
        return None

    if output_path is None:
        timestamp   = datetime.now().strftime("%Y%m%d_%H%M%S")
        db_dir      = os.path.dirname(os.path.abspath(db_path))
        parent      = os.path.dirname(db_dir)
        output_path = os.path.join(parent, f"{table_name}_{timestamp}.csv")

    # Create parent directories if needed
    parent = os.path.dirname(output_path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, quoting=csv.QUOTE_ALL)
        writer.writerow(columns)                         # header row
        for row in rows:
            writer.writerow(["" if v is None else v for v in row])

    print(f"\n  [CSV]  '{table_name}' -> {output_path}  ({len(rows)} record(s))\n")
    return output_path


# ─── Helper: table name listing ───────────────────────────────────────────────

def _get_table_names(cursor) -> list[str]:
    rows = cursor.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


def list_tables(db_path: str = DB_NAME) -> list[str]:
    """Return and print all table names in the database."""
    if not os.path.exists(db_path):
        print(f"\n  [ERROR]  Database '{db_path}' not found.")
        return []
    conn = sqlite3.connect(db_path)
    tables = _get_table_names(conn.cursor())
    conn.close()
    print(f"\n  Tables in '{db_path}':")
    for t in tables:
        print(f"    • {t}")
    print()
    return tables


# ─── CLI entry point ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    args = sys.argv[1:]

    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    if args[0] in ("-l", "--list-tables"):
        list_tables(DB_NAME)
        sys.exit(0)

    # Parse: table_name [--csv] [--output <path>]
    table      = args[0]
    to_csv     = "--csv" in args
    out_path   = None
    if "--output" in args:
        idx = args.index("--output")
        if idx + 1 < len(args):
            out_path = args[idx + 1]
        else:
            print("  [ERROR]  --output requires a file path argument.")
            sys.exit(1)

    if to_csv or out_path:
        export_csv(table, output_path=out_path)
    else:
        # Optional positional max_col_width for console mode
        width = DEFAULT_MAX_COL_WIDTH
        remaining = [a for a in args[1:] if not a.startswith("--")]
        if remaining:
            try:
                width = int(remaining[0])
            except ValueError:
                print(f"  [WARN]  Invalid max_col_width '{remaining[0]}', using default {DEFAULT_MAX_COL_WIDTH}.")
        list_records(table, max_col_width=width)
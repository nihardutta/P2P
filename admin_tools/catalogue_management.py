"""
Catalogue Management Module
Handles CIF catalogue import and searching functionality.
"""

import os
import sqlite3
from typing import List, Dict, Any, Tuple


def get_procurement_connection(procurement_db_path: str) -> sqlite3.Connection:
    """
    Create a SQLite connection for procurement data access.
    
    Args:
        procurement_db_path: Path to the procurement database
        
    Returns:
        SQLite connection with row factory
    """
    conn = sqlite3.connect(procurement_db_path)
    conn.row_factory = sqlite3.Row
    return conn


def import_cif_file(procurement_db_path: str, file_path: str) -> Tuple[bool, str]:
    """
    Parse a TAB-separated CIF file and insert records into cif_catalog_items.
    
    Args:
        procurement_db_path: Path to the procurement database
        file_path: Path to the CIF file to import
        
    Returns:
        Tuple of (success: bool, message: str)
    """
    if not os.path.exists(file_path):
        return False, f"CIF file not found: {file_path}"

    try:
        with open(file_path, "r", encoding="utf-8") as cif_file:
            raw_lines = [line.rstrip("\n\r") for line in cif_file]
    except Exception as e:
        return False, f"Failed to read CIF file: {str(e)}"

    lines = [line.strip() for line in raw_lines if line.strip()]
    if len(lines) < 5:
        return False, "Invalid CIF file: insufficient content."

    if lines[0] != "CIF_I_V3.0":
        return False, "Invalid CIF file header. Expected CIF_I_V3.0."

    if not lines[1].startswith("FIELDNAMES\t"):
        return False, "Invalid CIF file: FIELDNAMES row is missing."

    if lines[2] != "DATA":
        return False, "Invalid CIF file: DATA marker is missing."

    if lines[-1] != "ENDOFFILE":
        return False, "Invalid CIF file: ENDOFFILE marker is missing."

    headers = lines[1].split("\t")
    data_rows = lines[3:-1]
    if not data_rows:
        return False, "No catalogue items found in CIF file."

    expected_headers = [
        "FIELDNAMES",
        "SUPPLIER_ID",
        "SUPPLIER_PART_ID",
        "MANUFACTURER_PART_ID",
        "MANUFACTURER_NAME",
        "UNIT_PRICE",
        "CURRENCY",
        "UNIT_OF_MEASURE",
        "CLASSIFICATION",
        "DESCRIPTION_SHORT",
        "LEAD_TIME",
        "SUPPLIER_URL",
        "COUNTRY_OF_ORIGIN",
    ]
    if headers != expected_headers:
        return False, "Invalid CIF file columns."

    insert_query = """
    INSERT INTO cif_catalog_items (
        supplier_id,
        supplier_part_id,
        manufacturer_part_id,
        manufacturer_name,
        unit_price,
        currency,
        unit_of_measure,
        classification,
        description_short,
        lead_time_days,
        supplier_url,
        country_of_origin
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(supplier_id, supplier_part_id) DO UPDATE SET
        manufacturer_part_id = excluded.manufacturer_part_id,
        manufacturer_name = excluded.manufacturer_name,
        unit_price = excluded.unit_price,
        currency = excluded.currency,
        unit_of_measure = excluded.unit_of_measure,
        classification = excluded.classification,
        description_short = excluded.description_short,
        lead_time_days = excluded.lead_time_days,
        supplier_url = excluded.supplier_url,
        country_of_origin = excluded.country_of_origin,
        updated_at = datetime('now','utc')
    """

    inserted_count = 0
    try:
        conn = get_procurement_connection(procurement_db_path)
        cursor = conn.cursor()

        for row in data_rows:
            values = row.split("\t")
            if len(values) != len(expected_headers) - 1:
                conn.rollback()
                conn.close()
                return False, f"Invalid CIF data row: {row}"

            cursor.execute(
                insert_query,
                (
                    values[0],
                    values[1],
                    values[2],
                    values[3],
                    float(values[4]),
                    values[5],
                    values[6],
                    values[7],
                    values[8],
                    int(values[9]),
                    values[10],
                    values[11],
                ),
            )
            inserted_count += 1

        conn.commit()
        conn.close()
    except sqlite3.Error as e:
        return False, f"Failed to import CIF data: {str(e)}"
    except ValueError as e:
        return False, f"Invalid numeric value in CIF file: {str(e)}"

    return True, f"Successfully imported {inserted_count} catalogue item(s) from {os.path.basename(file_path)}."


def search_catalogue_items(procurement_db_path: str, query: str) -> List[Dict[str, Any]]:
    """
    Search catalogue items using fuzzy matching on description.
    Uses AND logic to ensure all keywords are present in the description.
    
    Args:
        procurement_db_path: Path to the procurement database
        query: Search query string
        
    Returns:
        List of matching catalogue items ordered by relevance
    """
    if not os.path.exists(procurement_db_path):
        return []

    # Split query into keywords for fuzzy matching
    keywords = query.strip().lower().split()
    if not keywords:
        return []
    
    # Build fuzzy search query - match if ALL keywords are found in description_short
    # This ensures "Cisco Switch" finds items containing both "Cisco" AND "Switch"
    where_clauses = []
    params = []
    for keyword in keywords:
        where_clauses.append("LOWER(ci.description_short) LIKE ?")
        params.append(f"%{keyword}%")
    
    # Use AND to ensure all keywords are present
    where_condition = " AND ".join(where_clauses)
    
    # Calculate relevance score based on position of first keyword
    sql_query = f"""
    SELECT
        ci.catalog_item_id,
        ci.supplier_id,
        s.supplier_name,
        ci.supplier_part_id,
        ci.manufacturer_part_id,
        ci.manufacturer_name,
        ci.unit_price,
        ci.currency,
        ci.unit_of_measure,
        ci.classification,
        ci.description_short,
        ci.lead_time_days,
        ci.supplier_url,
        ci.country_of_origin,
        INSTR(LOWER(ci.description_short), ?) as first_keyword_position
    FROM cif_catalog_items ci
    LEFT JOIN suppliers s
        ON s.supplier_id = ci.supplier_id
    WHERE ci.is_active = 1
      AND ({where_condition})
    ORDER BY first_keyword_position ASC, ci.unit_price ASC
    LIMIT 10
    """
    
    # Add first keyword for position calculation
    all_params = [keywords[0]] + params
    
    print(f"Executing fuzzy catalogue search for keywords: {keywords}")
    try:
        conn = get_procurement_connection(procurement_db_path)
        rows = conn.execute(sql_query, all_params).fetchall()
        conn.close()
    except sqlite3.Error as e:
        print(f"Error searching catalogue items: {str(e)}")
        return []

    return [
        {
            "catalog_item_id": row["catalog_item_id"],
            "supplier_id": row["supplier_id"],
            "supplier_name": row["supplier_name"] or "Unknown Supplier",
            "supplier_part_id": row["supplier_part_id"],
            "manufacturer_part_id": row["manufacturer_part_id"],
            "manufacturer_name": row["manufacturer_name"],
            "unit_price": row["unit_price"],
            "currency": row["currency"],
            "unit_of_measure": row["unit_of_measure"],
            "classification": row["classification"],
            "description_short": row["description_short"],
            "lead_time_days": row["lead_time_days"],
            "supplier_url": row["supplier_url"],
            "country_of_origin": row["country_of_origin"],
        }
        for row in rows
    ]

# Made with Bob
"""
RFQ Management Module
Handles RFQ (Request for Quotation) retrieval and data formatting.
"""

import os
import sqlite3
from datetime import datetime, date
from typing import List, Dict, Any, Optional, Tuple, Union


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


def build_rfq_header(row: sqlite3.Row) -> Dict[str, Any]:
    """
    Build an RFQ header dictionary from a query row.
    
    Args:
        row: SQLite row object containing RFQ header data
        
    Returns:
        Dictionary with RFQ header information
    """
    return {
        "rfq_id": row["rfq_id"],
        "rfq_number": row["rfq_number"],
        "rfq_type": row["rfq_type"],
        "status": row["status"],
        "title": row["title"],
        "description": row["description"],
        "category_unspsc": row["category_unspsc"],
        "business_unit": row["business_unit"],
        "issue_date": row["issue_date"],
        "submission_deadline": row["submission_deadline"],
        "award_date": row["award_date"],
        "contract_start_date": row["contract_start_date"],
        "contract_end_date": row["contract_end_date"],
        "currency": row["currency"],
        "estimated_value": row["estimated_value"],
        "awarded_value": row["awarded_value"],
        "evaluation_criteria": row["evaluation_criteria"],
        "awarded_supplier_id": row["awarded_supplier_id"],
        "awarded_supplier_name": row["awarded_supplier_name"] or "Not awarded",
        "award_justification": row["award_justification"],
        "created_by": row["created_by"],
        "approved_by": row["approved_by"],
        "approved_at": row["approved_at"],
        "notes": row["notes"],
        "lines": [],
        "quotations": [],
        "_line_ids": set(),
        "_response_ids": set(),
    }


def get_rfqs_with_quotations(procurement_db_path: str, rfq_number: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Fetch RFQ headers, or include lines and quotations for a specific RFQ number.
    
    Args:
        procurement_db_path: Path to the procurement database
        rfq_number: Optional specific RFQ number to fetch with details
        
    Returns:
        List of RFQ dictionaries
    """
    if not os.path.exists(procurement_db_path):
        return []

    header_query = """
    SELECT
        rfq.rfq_id,
        rfq.rfq_number,
        rfq.rfq_type,
        rfq.status,
        rfq.title,
        rfq.description,
        rfq.category_unspsc,
        rfq.business_unit,
        rfq.issue_date,
        rfq.submission_deadline,
        rfq.award_date,
        rfq.contract_start_date,
        rfq.contract_end_date,
        rfq.currency,
        rfq.estimated_value,
        rfq.awarded_value,
        rfq.evaluation_criteria,
        rfq.awarded_supplier_id,
        awarded_supplier.supplier_name AS awarded_supplier_name,
        rfq.award_justification,
        rfq.created_by,
        rfq.approved_by,
        rfq.approved_at,
        rfq.notes
    FROM request_for_quotation rfq
    LEFT JOIN suppliers awarded_supplier
        ON awarded_supplier.supplier_id = rfq.awarded_supplier_id
    """

    detail_query = """
    SELECT
        rfq.rfq_id,
        rfq.rfq_number,
        rfq.rfq_type,
        rfq.status,
        rfq.title,
        rfq.description,
        rfq.category_unspsc,
        rfq.business_unit,
        rfq.issue_date,
        rfq.submission_deadline,
        rfq.award_date,
        rfq.contract_start_date,
        rfq.contract_end_date,
        rfq.currency,
        rfq.estimated_value,
        rfq.awarded_value,
        rfq.evaluation_criteria,
        rfq.awarded_supplier_id,
        awarded_supplier.supplier_name AS awarded_supplier_name,
        rfq.award_justification,
        rfq.created_by,
        rfq.approved_by,
        rfq.approved_at,
        rfq.notes,
        rl.rfq_line_id,
        rl.line_number AS rfq_line_number,
        rl.description AS rfq_line_description,
        rl.category_unspsc AS rfq_line_category_unspsc,
        rl.specification,
        rl.quantity_required,
        rl.unit_of_measure AS rfq_line_unit_of_measure,
        rl.required_by_date AS rfq_line_required_by_date,
        rl.estimated_unit_price,
        rl.estimated_line_total,
        rsr.response_id,
        rsr.supplier_id AS response_supplier_id,
        response_supplier.supplier_name AS response_supplier_name,
        rsr.submitted_at,
        rsr.response_status,
        rsr.total_quoted_value,
        rsr.currency AS response_currency,
        rsr.validity_days,
        rsr.delivery_lead_days,
        rsr.payment_terms_days,
        rsr.technical_score,
        rsr.commercial_score,
        rsr.weighted_score,
        rsr.rank,
        rsr.notes AS response_notes
    FROM request_for_quotation rfq
    LEFT JOIN suppliers awarded_supplier
        ON awarded_supplier.supplier_id = rfq.awarded_supplier_id
    LEFT JOIN rfq_lines rl
        ON rl.rfq_id = rfq.rfq_id
    LEFT JOIN rfq_supplier_responses rsr
        ON rsr.rfq_id = rfq.rfq_id
    LEFT JOIN suppliers response_supplier
        ON response_supplier.supplier_id = rsr.supplier_id
    """

    try:
        conn = get_procurement_connection(procurement_db_path)
        if rfq_number:
            rows = conn.execute(
                detail_query + " WHERE rfq.rfq_number = ? ORDER BY rl.line_number, rsr.rank, rsr.response_id",
                (rfq_number,),
            ).fetchall()
        else:
            rows = conn.execute(
                header_query + " ORDER BY rfq.issue_date DESC, rfq.rfq_number"
            ).fetchall()
        conn.close()
    except sqlite3.Error as e:
        print(f"Error fetching RFQs and quotations: {str(e)}")
        return []

    rfqs: Dict[int, Dict[str, Any]] = {}
    for row in rows:
        rfq_id = row["rfq_id"]
        if rfq_id not in rfqs:
            rfqs[rfq_id] = build_rfq_header(row)

        if rfq_number and row["rfq_line_id"] is not None and row["rfq_line_id"] not in rfqs[rfq_id]["_line_ids"]:
            rfqs[rfq_id]["lines"].append(
                {
                    "rfq_line_id": row["rfq_line_id"],
                    "line_number": row["rfq_line_number"],
                    "description": row["rfq_line_description"],
                    "category_unspsc": row["rfq_line_category_unspsc"],
                    "specification": row["specification"],
                    "quantity_required": row["quantity_required"],
                    "unit_of_measure": row["rfq_line_unit_of_measure"],
                    "required_by_date": row["rfq_line_required_by_date"],
                    "estimated_unit_price": row["estimated_unit_price"],
                    "estimated_line_total": row["estimated_line_total"],
                }
            )
            rfqs[rfq_id]["_line_ids"].add(row["rfq_line_id"])

        if rfq_number and row["response_id"] is not None and row["response_id"] not in rfqs[rfq_id]["_response_ids"]:
            rfqs[rfq_id]["quotations"].append(
                {
                    "response_id": row["response_id"],
                    "supplier_id": row["response_supplier_id"],
                    "supplier_name": row["response_supplier_name"] or "Unknown Supplier",
                    "submitted_at": row["submitted_at"],
                    "response_status": row["response_status"],
                    "total_quoted_value": row["total_quoted_value"],
                    "currency": row["response_currency"],
                    "validity_days": row["validity_days"],
                    "delivery_lead_days": row["delivery_lead_days"],
                    "payment_terms_days": row["payment_terms_days"],
                    "technical_score": row["technical_score"],
                    "commercial_score": row["commercial_score"],
                    "weighted_score": row["weighted_score"],
                    "rank": row["rank"],
                    "notes": row["response_notes"],
                }
            )
            rfqs[rfq_id]["_response_ids"].add(row["response_id"])

    for rfq in rfqs.values():
        rfq.pop("_line_ids", None)
        rfq.pop("_response_ids", None)

    return list(rfqs.values())


def create_rfq_in_db(
    procurement_db_path: str,
    title: str,
    description: str,
    submission_deadline: str,
    items: List[Dict[str, Any]],
) -> Tuple[bool, str]:
    """
    Insert a new RFQ header and its line items into the procurement database.

    Args:
        procurement_db_path: Path to the procurement SQLite database
        title: RFQ title
        description: RFQ description
        submission_deadline: Deadline string in MM/DD/YYYY format
        items: List of item dicts with keys: description, quantity, estimated_unit_price,
               and optionally unit_of_measure

    Returns:
        Tuple of (success: bool, message: str) where message contains the new RFQ number
        on success or an error description on failure.
    """
    if not os.path.exists(procurement_db_path):
        return False, f"Database not found at {procurement_db_path}"

    try:
        # Convert submission deadline from MM/DD/YYYY to YYYY-MM-DD for storage
        deadline_dt = datetime.strptime(submission_deadline, "%m/%d/%Y")
        deadline_iso = deadline_dt.strftime("%Y-%m-%d")

        conn = sqlite3.connect(procurement_db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        cursor = conn.cursor()

        # Generate next RFQ number: RFQ-YYYY-NNNNNN
        year = date.today().year
        cursor.execute(
            "SELECT COUNT(*) FROM request_for_quotation WHERE rfq_number LIKE ?",
            (f"RFQ-{year}-%",),
        )
        count = cursor.fetchone()[0]
        rfq_number = f"RFQ-{year}-{count + 1:06d}"

        # Calculate total estimated value
        total_estimated = sum(
            item.get("quantity", 0) * item.get("estimated_unit_price", 0.0)
            for item in items
        )

        # Insert RFQ header
        cursor.execute(
            """
            INSERT INTO request_for_quotation
                (rfq_number, title, description, submission_deadline, estimated_value,
                 status, created_by)
            VALUES (?, ?, ?, ?, ?, 'DRAFT', 'SYSTEM')
            """,
            (rfq_number, title, description, deadline_iso, total_estimated),
        )
        rfq_id = cursor.lastrowid

        # Insert RFQ lines
        for line_number, item in enumerate(items, 1):
            qty = item.get("quantity", 0)
            unit_price = item.get("estimated_unit_price", 0.0)
            line_total = qty * unit_price
            cursor.execute(
                """
                INSERT INTO rfq_lines
                    (rfq_id, line_number, description, quantity_required,
                     unit_of_measure, estimated_unit_price, estimated_line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rfq_id,
                    line_number,
                    item.get("description", ""),
                    qty,
                    item.get("unit_of_measure", "EA"),
                    unit_price,
                    line_total,
                ),
            )

        conn.commit()
        conn.close()
        return True, rfq_number

    except sqlite3.Error as e:
        return False, f"Database error: {str(e)}"
    except Exception as e:
        return False, f"Error creating RFQ: {str(e)}"

def get_open_rfqs(procurement_db_path: str) -> List[Dict[str, Any]]:
    """
    Fetch all RFQs that are open for supplier responses (status PUBLISHED).

    Returns a list of dicts, each containing the RFQ header plus its lines.
    """
    if not os.path.exists(procurement_db_path):
        return []

    query = """
    SELECT
        rfq.rfq_id,
        rfq.rfq_number,
        rfq.title,
        rfq.description,
        rfq.status,
        rfq.submission_deadline,
        rfq.currency,
        rfq.estimated_value,
        rl.rfq_line_id,
        rl.line_number,
        rl.description AS line_description,
        rl.quantity_required,
        rl.unit_of_measure,
        rl.estimated_unit_price,
        rl.estimated_line_total
    FROM request_for_quotation rfq
    LEFT JOIN rfq_lines rl ON rl.rfq_id = rfq.rfq_id
    WHERE rfq.status IN ('PUBLISHED', 'DRAFT')
    ORDER BY rfq.submission_deadline ASC, rfq.rfq_number, rl.line_number
    """

    try:
        conn = get_procurement_connection(procurement_db_path)
        rows = conn.execute(query).fetchall()
        conn.close()
    except sqlite3.Error as e:
        print(f"Error fetching open RFQs: {str(e)}")
        return []

    rfqs: Dict[int, Dict[str, Any]] = {}
    line_ids_seen: Dict[int, set] = {}

    for row in rows:
        rfq_id = row["rfq_id"]
        if rfq_id not in rfqs:
            rfqs[rfq_id] = {
                "rfq_id": rfq_id,
                "rfq_number": row["rfq_number"],
                "title": row["title"],
                "description": row["description"] or "",
                "status": row["status"],
                "submission_deadline": row["submission_deadline"] or "N/A",
                "currency": row["currency"],
                "estimated_value": row["estimated_value"],
                "lines": [],
            }
            line_ids_seen[rfq_id] = set()

        if row["rfq_line_id"] is not None and row["rfq_line_id"] not in line_ids_seen[rfq_id]:
            rfqs[rfq_id]["lines"].append({
                "rfq_line_id": row["rfq_line_id"],
                "line_number": row["line_number"],
                "description": row["line_description"],
                "quantity_required": row["quantity_required"],
                "unit_of_measure": row["unit_of_measure"],
                "estimated_unit_price": row["estimated_unit_price"],
                "estimated_line_total": row["estimated_line_total"],
            })
            line_ids_seen[rfq_id].add(row["rfq_line_id"])

    return list(rfqs.values())


def submit_quote_to_db(
    procurement_db_path: str,
    rfq_id: int,
    supplier_id: str,
    total_quoted_value: float,
    validity_days: int,
    delivery_lead_days: int,
    payment_terms_days: int,
    notes: str = "",
) -> Tuple[bool, str]:
    """
    Insert or update a supplier quote (rfq_supplier_responses) for an RFQ.

    Uses INSERT OR REPLACE so a supplier can revise their quote.

    Returns:
        Tuple of (success: bool, message: str)
    """
    if not os.path.exists(procurement_db_path):
        return False, f"Database not found at {procurement_db_path}"

    try:
        conn = sqlite3.connect(procurement_db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        cursor = conn.cursor()

        # Check that the RFQ exists and is open for responses
        cursor.execute(
            "SELECT rfq_number, status FROM request_for_quotation WHERE rfq_id = ?",
            (rfq_id,),
        )
        rfq_row = cursor.fetchone()
        if rfq_row is None:
            conn.close()
            return False, f"RFQ with id {rfq_id} not found."
        rfq_number, rfq_status = rfq_row
        if rfq_status not in ("PUBLISHED", "DRAFT"):
            conn.close()
            return False, (
                f"RFQ {rfq_number} is not open for quotes (status: {rfq_status})."
            )

        # Check that supplier exists
        cursor.execute(
            "SELECT supplier_name FROM suppliers WHERE supplier_id = ?",
            (supplier_id,),
        )
        sup_row = cursor.fetchone()
        if sup_row is None:
            conn.close()
            return False, f"Supplier '{supplier_id}' not found in the database."
        supplier_name = sup_row[0]

        now_iso = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

        # INSERT OR REPLACE (UNIQUE on rfq_id, supplier_id)
        cursor.execute(
            """
            INSERT INTO rfq_supplier_responses
                (rfq_id, supplier_id, submitted_at, response_status,
                 total_quoted_value, currency, validity_days,
                 delivery_lead_days, payment_terms_days, notes,
                 created_at, updated_at)
            VALUES (?, ?, ?, 'SUBMITTED', ?, 'AUD', ?, ?, ?, ?, ?, ?)
            ON CONFLICT(rfq_id, supplier_id) DO UPDATE SET
                submitted_at        = excluded.submitted_at,
                response_status     = 'SUBMITTED',
                total_quoted_value  = excluded.total_quoted_value,
                validity_days       = excluded.validity_days,
                delivery_lead_days  = excluded.delivery_lead_days,
                payment_terms_days  = excluded.payment_terms_days,
                notes               = excluded.notes,
                updated_at          = excluded.updated_at
            """,
            (
                rfq_id, supplier_id, now_iso,
                total_quoted_value, validity_days, delivery_lead_days,
                payment_terms_days, notes, now_iso, now_iso,
            ),
        )

        conn.commit()
        conn.close()
        return True, (
            f"Quote submitted successfully for {rfq_number} "
            f"by {supplier_name} ({supplier_id}). "
            f"Total quoted: AUD {total_quoted_value:,.2f}."
        )

    except sqlite3.Error as e:
        return False, f"Database error: {str(e)}"
    except Exception as e:
        return False, f"Error submitting quote: {str(e)}"


def lookup_supplier_by_name(
    procurement_db_path: str,
    supplier_name: str,
) -> List[Dict[str, Any]]:
    """
    Search for suppliers whose name contains `supplier_name` (case-insensitive).

    Returns a list of dicts with keys: supplier_id, supplier_name, city, state.
    Returns an empty list when the database doesn't exist or no match is found.
    """
    if not os.path.exists(procurement_db_path):
        return []

    try:
        conn = get_procurement_connection(procurement_db_path)
        rows = conn.execute(
            """
            SELECT supplier_id, supplier_name, city, state
            FROM suppliers
            WHERE LOWER(supplier_name) LIKE LOWER(?)
            ORDER BY supplier_name
            """,
            (f"%{supplier_name.strip()}%",),
        ).fetchall()
        conn.close()
    except sqlite3.Error as e:
        print(f"Error looking up supplier: {str(e)}")
        return []

    return [
        {
            "supplier_id": row["supplier_id"],
            "supplier_name": row["supplier_name"],
            "city": row["city"] or "",
            "state": row["state"] or "",
        }
        for row in rows
    ]


def lookup_rfq_by_number(
    procurement_db_path: str,
    rfq_number: str,
) -> Optional[Dict[str, Any]]:
    """
    Look up an RFQ by its human-readable number (e.g. RFQ-2024-000001).

    Returns a dict with rfq_id, rfq_number, and status, or None if not found.
    """
    if not os.path.exists(procurement_db_path):
        return None

    try:
        conn = get_procurement_connection(procurement_db_path)
        row = conn.execute(
            "SELECT rfq_id, rfq_number, status FROM request_for_quotation WHERE UPPER(rfq_number) = UPPER(?)",
            (rfq_number.strip(),),
        ).fetchone()
        conn.close()
    except sqlite3.Error as e:
        print(f"Error looking up RFQ by number: {str(e)}")
        return None

    if row is None:
        return None
    return {"rfq_id": row["rfq_id"], "rfq_number": row["rfq_number"], "status": row["status"]}


# Made with Bob
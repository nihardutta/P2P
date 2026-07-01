"""
Purchase Order Management Module
Handles purchase order retrieval and data formatting.
"""

import os
import sqlite3
from typing import List, Dict, Any, Optional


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


def build_purchase_order_header(row: sqlite3.Row) -> Dict[str, Any]:
    """
    Build a purchase order header dictionary from a query row.
    
    Args:
        row: SQLite row object containing PO header data
        
    Returns:
        Dictionary with PO header information
    """
    return {
        "po_id": row["po_id"],
        "po_number": row["po_number"],
        "po_type": row["po_type"],
        "status": row["status"],
        "supplier_id": row["supplier_id"],
        "supplier_name": row["supplier_name"] or "Unknown Supplier",
        "contract_number": row["contract_number"],
        "rfq_id": row["rfq_id"],
        "po_date": row["po_date"],
        "required_by_date": row["required_by_date"],
        "delivery_date_actual": row["delivery_date_actual"],
        "delivery_address": ", ".join(
            [
                part for part in [
                    row["delivery_address_line1"],
                    row["delivery_address_line2"],
                    row["delivery_city"],
                    row["delivery_state"],
                    row["delivery_postcode"],
                    row["delivery_country"],
                ] if part
            ]
        ),
        "delivery_instructions": row["delivery_instructions"],
        "currency": row["currency"],
        "subtotal_excl_tax": row["subtotal_excl_tax"],
        "tax_amount": row["tax_amount"],
        "total_incl_tax": row["total_incl_tax"],
        "payment_terms_days": row["payment_terms_days"],
        "requested_by": row["requested_by"],
        "approved_by": row["approved_by"],
        "approved_at": row["approved_at"],
        "rejection_reason": row["rejection_reason"],
        "notes": row["notes"],
        "lines": [],
    }


def get_purchase_orders(procurement_db_path: str, po_number: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Fetch purchase order headers, or include line details for a specific PO number.
    
    Args:
        procurement_db_path: Path to the procurement database
        po_number: Optional specific PO number to fetch with details
        
    Returns:
        List of purchase order dictionaries
    """
    if not os.path.exists(procurement_db_path):
        return []

    header_query = """
    SELECT
        po.po_id,
        po.po_number,
        po.po_type,
        po.status,
        po.supplier_id,
        s.supplier_name,
        po.contract_number,
        po.rfq_id,
        po.po_date,
        po.required_by_date,
        po.delivery_date_actual,
        po.delivery_address_line1,
        po.delivery_address_line2,
        po.delivery_city,
        po.delivery_state,
        po.delivery_postcode,
        po.delivery_country,
        po.delivery_instructions,
        po.currency,
        po.subtotal_excl_tax,
        po.tax_amount,
        po.total_incl_tax,
        po.payment_terms_days,
        po.requested_by,
        po.approved_by,
        po.approved_at,
        po.rejection_reason,
        po.notes
    FROM purchase_orders po
    LEFT JOIN suppliers s
        ON s.supplier_id = po.supplier_id
    """

    detail_query = """
    SELECT
        po.po_id,
        po.po_number,
        po.po_type,
        po.status,
        po.supplier_id,
        s.supplier_name,
        po.contract_number,
        po.rfq_id,
        po.po_date,
        po.required_by_date,
        po.delivery_date_actual,
        po.delivery_address_line1,
        po.delivery_address_line2,
        po.delivery_city,
        po.delivery_state,
        po.delivery_postcode,
        po.delivery_country,
        po.delivery_instructions,
        po.currency,
        po.subtotal_excl_tax,
        po.tax_amount,
        po.total_incl_tax,
        po.payment_terms_days,
        po.requested_by,
        po.approved_by,
        po.approved_at,
        po.rejection_reason,
        po.notes,
        pol.po_line_id,
        pol.line_number,
        pol.catalog_item_id,
        pol.supplier_part_id AS line_supplier_part_id,
        pol.manufacturer_part_id,
        pol.description AS line_description,
        pol.category_unspsc,
        pol.quantity_ordered,
        pol.unit_of_measure,
        pol.unit_price,
        pol.discount_pct,
        pol.line_total_excl_tax,
        pol.tax_rate_pct,
        pol.line_tax_amount,
        pol.quantity_received,
        pol.quantity_invoiced,
        pol.line_status,
        pol.required_by_date AS line_required_by_date,
        pol.lead_time_days,
        pol.notes AS line_notes
    FROM purchase_orders po
    LEFT JOIN suppliers s
        ON s.supplier_id = po.supplier_id
    LEFT JOIN purchase_order_lines pol
        ON pol.po_id = po.po_id
    """

    try:
        conn = get_procurement_connection(procurement_db_path)
        if po_number:
            rows = conn.execute(
                detail_query + " WHERE po.po_number = ? ORDER BY pol.line_number",
                (po_number,),
            ).fetchall()
        else:
            rows = conn.execute(
                header_query + " ORDER BY po.po_date DESC, po.po_number"
            ).fetchall()
        conn.close()
    except sqlite3.Error as e:
        print(f"Error fetching purchase orders: {str(e)}")
        return []

    purchase_orders: Dict[int, Dict[str, Any]] = {}
    for row in rows:
        po_id = row["po_id"]
        if po_id not in purchase_orders:
            purchase_orders[po_id] = build_purchase_order_header(row)

        if po_number and row["po_line_id"] is not None:
            purchase_orders[po_id]["lines"].append(
                {
                    "po_line_id": row["po_line_id"],
                    "line_number": row["line_number"],
                    "catalog_item_id": row["catalog_item_id"],
                    "supplier_part_id": row["line_supplier_part_id"],
                    "manufacturer_part_id": row["manufacturer_part_id"],
                    "description": row["line_description"],
                    "category_unspsc": row["category_unspsc"],
                    "quantity_ordered": row["quantity_ordered"],
                    "unit_of_measure": row["unit_of_measure"],
                    "unit_price": row["unit_price"],
                    "discount_pct": row["discount_pct"],
                    "line_total_excl_tax": row["line_total_excl_tax"],
                    "tax_rate_pct": row["tax_rate_pct"],
                    "line_tax_amount": row["line_tax_amount"],
                    "quantity_received": row["quantity_received"],
                    "quantity_invoiced": row["quantity_invoiced"],
                    "line_status": row["line_status"],
                    "required_by_date": row["line_required_by_date"],
                    "lead_time_days": row["lead_time_days"],
                    "notes": row["line_notes"],
                }
            )

    return list(purchase_orders.values())

# Made with Bob
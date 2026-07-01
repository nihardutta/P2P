"""
Purchase Order Tools Module
Handles purchase order creation and management.
"""

import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from langchain_core.tools import tool
from pydantic import BaseModel, Field
from admin_agent import ContractManager


class POItem(BaseModel):
    """A single line item in a Purchase Order."""
    description: str = Field(..., description="Description of the item")
    quantity: int = Field(..., description="Quantity to order", gt=0)
    unit_price: float = Field(..., description="Unit price in AUD", ge=0)
    supplier_id: str = Field(..., description="Supplier ID for this item")


class PODeliveryAddress(BaseModel):
    """Delivery address for a Purchase Order."""
    address_line: str = Field(..., description="Street address")
    city: str = Field(..., description="City")
    state: str = Field(..., description="State or territory")
    postcode: str = Field(..., description="Postcode")


class CreatePOInput(BaseModel):
    """Input schema for creating a Purchase Order."""
    title: str = Field(..., description="Short title for the purchase order")
    requester: str = Field(..., description="Name of the person requesting the order")
    items: List[POItem] = Field(..., description="List of items to order", min_length=1)
    delivery_address: PODeliveryAddress = Field(..., description="Delivery address")


def create_purchase_order_tools(db_interactions: ContractManager, llm: Any):
    """Create purchase order related tool functions."""
    
    def _save_purchase_order_to_db(po_data: Dict) -> Tuple[bool, str]:
        """
        Save a purchase order to the database.
        
        Args:
            po_data: Dictionary containing PO details
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        conn = None
        try:
            conn = sqlite3.connect(db_interactions.procurement_db_path)
            cursor = conn.cursor()
            
            # Get supplier_id from first item
            supplier_id = po_data['items'][0].get('supplier_id')
            
            # Generate PO number
            cursor.execute("SELECT MAX(po_id) FROM purchase_orders")
            max_id = cursor.fetchone()[0]
            next_id = (max_id or 0) + 1
            po_number = f"PO-{datetime.now().year}-{next_id:06d}"
            
            # Calculate totals
            subtotal = sum(item['quantity'] * item['unit_price'] for item in po_data['items'])
            tax_amount = subtotal * 0.1  # 10% GST
            total_incl_tax = subtotal + tax_amount
            
            # Get delivery address
            addr = po_data['delivery_address']
            
            # Insert PO header
            cursor.execute("""
                INSERT INTO purchase_orders (
                    po_number, po_type, status, supplier_id,
                    po_date, delivery_address_line1, delivery_city,
                    delivery_state, delivery_postcode, delivery_country,
                    currency, subtotal_excl_tax, tax_amount, total_incl_tax,
                    payment_terms_days, requested_by, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                po_number, 'STANDARD', 'DRAFT', supplier_id,
                datetime.now().strftime('%Y-%m-%d'),
                addr.get('address_line', ''),
                addr.get('city', ''),
                addr.get('state', ''),
                addr.get('postcode', ''),
                'AU',
                'AUD', subtotal, tax_amount, total_incl_tax,
                30, po_data['requester'], po_data['title']
            ))
            
            po_id = cursor.lastrowid
            
            # Insert PO lines
            for idx, item in enumerate(po_data['items'], 1):
                line_total = item['quantity'] * item['unit_price']
                line_tax = line_total * 0.1
                
                cursor.execute("""
                    INSERT INTO purchase_order_lines (
                        po_id, line_number, description,
                        quantity_ordered, unit_of_measure, unit_price,
                        line_total_excl_tax, tax_rate_pct, line_tax_amount,
                        line_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    po_id, idx, item['description'],
                    item['quantity'], 'EA', item['unit_price'],
                    line_total, 10.0, line_tax, 'OPEN'
                ))
            
            conn.commit()
            conn.close()
            
            return True, f"Purchase order {po_number} created successfully in the database!"
            
        except Exception as e:
            if conn:
                conn.rollback()
                conn.close()
            return False, f"Error saving purchase order: {str(e)}"
    
    @tool(args_schema=CreatePOInput)
    def create_purchase_order(
        title: str,
        requester: str,
        items: List[POItem],
        delivery_address: PODeliveryAddress,
    ) -> str:
        """Create a Purchase Order and save it to the procurement database."""

        # Normalise items — may arrive as dicts or Pydantic models
        items_as_dicts = []
        for item in items:
            if isinstance(item, dict):
                items_as_dicts.append(item)
            else:
                items_as_dicts.append({
                    'description': item.description,
                    'quantity': item.quantity,
                    'unit_price': item.unit_price,
                    'supplier_id': item.supplier_id,
                })

        # Normalise delivery address
        if isinstance(delivery_address, dict):
            addr = delivery_address
        else:
            addr = {
                'address_line': delivery_address.address_line,
                'city': delivery_address.city,
                'state': delivery_address.state,
                'postcode': delivery_address.postcode,
            }

        # Check all items are from the same supplier
        suppliers = {i['supplier_id'] for i in items_as_dicts if i.get('supplier_id')}
        if len(suppliers) > 1:
            return (
                f"Error: Purchase order contains items from multiple suppliers: "
                f"{', '.join(suppliers)}. A purchase order can only contain items from a single supplier."
            )
        if len(suppliers) == 0:
            return "Error: No supplier information found in items."

        # Format output
        output = "=== PURCHASE ORDER PREVIEW ===\n\n"
        output += f"**Title:** {title}\n\n"
        output += f"**Requester:** {requester}\n\n"
        output += f"**Supplier:** {list(suppliers)[0]}\n\n"

        output += "**Delivery Address:**\n"
        output += f"  Address Line: {addr.get('address_line', 'N/A')}\n"
        output += f"  City: {addr.get('city', 'N/A')}\n"
        output += f"  State: {addr.get('state', 'N/A')}\n"
        output += f"  Post Code: {addr.get('postcode', 'N/A')}\n\n"

        output += "**Items:**\n"
        output += "| Item | Description | Quantity | Unit Price | Total |\n"
        output += "|------|-------------|----------|------------|-------|\n"

        total_amount = 0.0
        for idx, item in enumerate(items_as_dicts, 1):
            desc = item.get('description', 'N/A')
            qty = item.get('quantity', 0)
            unit_price = item.get('unit_price', 0.0)
            line_total = qty * unit_price
            total_amount += line_total
            output += f"| {idx} | {desc} | {qty} | ${unit_price:.2f} | ${line_total:.2f} |\n"

        output += f"\n**Total Amount (excl. tax):** ${total_amount:.2f}\n"
        output += f"**Tax (10% GST):** ${total_amount * 0.1:.2f}\n"
        output += f"**Total Amount (incl. tax):** ${total_amount * 1.1:.2f}\n\n"

        po_data = {
            'title': title,
            'requester': requester,
            'items': items_as_dicts,
            'delivery_address': addr,
        }
        success, message = _save_purchase_order_to_db(po_data)

        if success:
            output += f"✅ {message}\n"
        else:
            output += f"❌ {message}\n"
            output += "Note: The purchase order preview was generated but could not be saved to the database."

        return output

    @tool
    def get_purchase_orders(query: str = "") -> str:
        """Fetch purchase order headers, or detailed data for a specific PO number.

        Args:
            query: Optional query containing a PO number.
        """
        
        # Extract PO number if present
        po_number = None
        if query:
            import re
            match = re.search(r'PO-\d{4}-\d{6}', query, re.IGNORECASE)
            if match:
                po_number = match.group(0).upper()

        purchase_orders = db_interactions.get_purchase_orders(po_number=po_number)
        if not purchase_orders:
            if po_number:
                return f"No purchase order found for {po_number}."
            return "No purchase orders found in the procurement database."

        if po_number:
            output = f"Purchase order details for {po_number}:\n\n"
            for po in purchase_orders:
                # Build delivery address from components
                delivery_parts = []
                if po.get('delivery_address_line1'):
                    delivery_parts.append(po['delivery_address_line1'])
                if po.get('delivery_city'):
                    delivery_parts.append(po['delivery_city'])
                if po.get('delivery_state'):
                    delivery_parts.append(po['delivery_state'])
                if po.get('delivery_postcode'):
                    delivery_parts.append(po['delivery_postcode'])
                delivery_address = ', '.join(delivery_parts) if delivery_parts else 'Not specified'
                
                output += (
                    f"PO ID: {po['po_id']}\n\n"
                    f"PO Number: {po['po_number']}\n\n"
                    f"PO Title: {po['notes'] or 'N/A'}\n\n"
                    f"Status: {po['status']}\n\n"
                    f"Supplier: {po['supplier_id']}\n\n"
                    f"Delivery Address: {delivery_address}\n\n"
                    f"PO Total including Tax: {po['currency']} {po['total_incl_tax']}\n\n\n"
                )

                output += "Purchase Order Lines:\n"
                if po["lines"]:
                    output += "| PO ID | Line Number | Description | Quantity Ordered | Unit of Measure | Unit Price | Line Total Excl Tax | Quantity Received | Quantity Invoiced |\n"
                    output += "|-------|-------------|-------------|------------------|-----------------|------------|---------------------|-------------------|-------------------|\n"
                    for line in po["lines"]:
                        output += (
                            f"| {po['po_id']} | {line['line_number']} | {line['description']} | "
                            f"{line['quantity_ordered']} | {line['unit_of_measure']} | {line['unit_price']} | "
                            f"{line['line_total_excl_tax']} | {line['quantity_received']} | {line['quantity_invoiced']} |\n"
                        )
                else:
                    output += "  - No line items found\n"

                output += "\n"

            return output

        output = "Existing purchase order headers:\n\n"
        output += (
            "| PO Number | Status | Type | Supplier | PO Date | Required By | Total |\n"
            "| --- | --- | --- | --- | --- | --- | --- |\n"
        )
        for po in purchase_orders:
            output += (
                f"| {po['po_number']} | {po['status']} | {po['po_type']} | {po['supplier_name']} | "
                f"{po['po_date'] or 'Not specified'} | {po['required_by_date'] or 'Not specified'} | "
                f"{po['currency']} {po['total_incl_tax']} |\n"
            )

        return output
    
    return {
        'create_purchase_order': create_purchase_order,
        'get_purchase_orders': get_purchase_orders
    }

# Made with Bob

"""
Cart Tool Module
Lets the LLM agent add catalogue items to the user's shopping cart.
"""

from typing import Any, List, Dict
from langchain_core.tools import tool


def create_cart_tool(cart: List[Dict], last_catalogue_results: List[Dict]):
    """Create the add_to_cart tool.

    Args:
        cart: The shared cart list (backed by st.session_state.cart).
        last_catalogue_results: The shared last search results list
            (backed by st.session_state.last_catalogue_results).
    """

    @tool
    def add_to_cart(supplier_part_id: str, quantity: int = 1) -> str:
        """Add a catalogue item to the shopping cart by its supplier part ID.

        Use this tool when the user asks to add an item from the search results
        to their cart. The item must have appeared in the most recent catalogue
        search results.

        Args:
            supplier_part_id: The supplier part ID of the item to add (e.g. OFP-CHAIR-3302).
            quantity: How many units to add (default 1).
        """
        if not last_catalogue_results:
            return (
                "No catalogue search results are available. "
                "Please search for items first, then ask to add them to the cart."
            )

        if quantity < 1:
            return "Quantity must be at least 1."

        # Find the item — match on supplier_part_id (case-insensitive)
        matched = next(
            (i for i in last_catalogue_results
             if i["supplier_part_id"].lower() == supplier_part_id.lower()),
            None,
        )
        if matched is None:
            available = ", ".join(i["supplier_part_id"] for i in last_catalogue_results)
            return (
                f"Item with part ID '{supplier_part_id}' was not found in the last "
                f"catalogue search results. Available part IDs: {available}"
            )

        # Supplier check
        if cart:
            existing_supplier_id = cart[0]["supplier_id"]
            existing_supplier_name = cart[0]["supplier_name"]
            if matched["supplier_id"] != existing_supplier_id:
                return (
                    f"Cannot add **{matched['description_short']}** — it belongs to supplier "
                    f"**{matched['supplier_name']}**, but your cart already contains items from "
                    f"**{existing_supplier_name}**. A Purchase Order can only be raised for one "
                    f"supplier at a time. Please ask to clear the cart first, or complete your "
                    f"current order."
                )

        # Merge quantity if already in cart
        for existing in cart:
            if existing["catalog_item_id"] == matched["catalog_item_id"]:
                existing["quantity"] += quantity
                return (
                    f"Updated **{matched['description_short']}** quantity to "
                    f"{existing['quantity']} in your cart."
                )

        # Add new entry
        cart.append({
            "catalog_item_id": matched["catalog_item_id"],
            "supplier_id": matched["supplier_id"],
            "supplier_name": matched["supplier_name"],
            "supplier_part_id": matched["supplier_part_id"],
            "description_short": matched["description_short"],
            "unit_price": matched["unit_price"],
            "currency": matched["currency"],
            "unit_of_measure": matched["unit_of_measure"],
            "lead_time_days": matched["lead_time_days"],
            "quantity": quantity,
        })

        return (
            f"Added **{matched['description_short']}** "
            f"(x{quantity}) to your cart. "
            f"Price: {matched['currency']} {matched['unit_price']:.2f} / {matched['unit_of_measure']}. "
            f"Your cart now has {sum(i['quantity'] for i in cart)} item(s)."
        )

    return add_to_cart

# Made with Bob

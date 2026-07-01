"""
Supplier Tools Module
Lets the LLM agent help suppliers view open RFQs and submit quotes.
"""

from typing import Any
from langchain_core.tools import tool
from pydantic import BaseModel, Field
from admin_agent import ContractManager


class SubmitQuoteInput(BaseModel):
    """Input schema for submitting a supplier quote."""
    rfq_number: str = Field(..., description="The RFQ number to quote on (e.g. RFQ-2024-000001).")
    supplier_name: str = Field(
        ...,
        description=(
            "The supplier's company name as registered in the system "
            "(e.g. 'Instyle Office Products'). The tool will resolve this to a supplier_id."
        ),
    )
    total_quoted_value: float = Field(
        ..., description="Total quoted value in AUD (excl. tax).", ge=0
    )
    validity_days: int = Field(default=30, description="Number of days the quote is valid.", ge=1)
    delivery_lead_days: int = Field(
        default=14, description="Estimated delivery lead time in days.", ge=0
    )
    payment_terms_days: int = Field(default=30, description="Payment terms in days.", ge=0)
    notes: str = Field(default="", description="Optional notes or conditions attached to the quote.")


def create_supplier_tools(db_interactions: ContractManager):
    """Create LangChain tools for the Supplier persona.

    Args:
        db_interactions: Shared ContractManager instance.
    """

    @tool
    def view_open_rfqs(dummy: str = "") -> str:
        """List all RFQs that are currently open for supplier quotation.

        Call this tool when the supplier asks to see open or available RFQs.

        Args:
            dummy: Ignored. Pass an empty string.
        """
        rfqs = db_interactions.get_open_rfqs()
        if not rfqs:
            return (
                "There are no open RFQs at the moment. "
                "Check back later or ask the procurement team to publish RFQs."
            )

        output = f"**Open RFQs ({len(rfqs)} found):**\n\n"
        for rfq in rfqs:
            deadline = rfq["submission_deadline"]
            est = (
                f"AUD {rfq['estimated_value']:,.2f}"
                if rfq["estimated_value"] is not None
                else "N/A"
            )
            output += (
                f"---\n"
                f"**{rfq['rfq_number']}** — {rfq['title']}\n"
                f"- Status: {rfq['status']}  |  Deadline: {deadline}  |  Est. Value: {est}\n"
            )
            if rfq["description"]:
                output += f"- Description: {rfq['description']}\n"
            if rfq["lines"]:
                output += "- **Line Items:**\n"
                output += (
                    "  | Line | Description | Qty | UOM | Est. Unit Price |\n"
                    "  |------|-------------|-----|-----|----------------|\n"
                )
                for ln in rfq["lines"]:
                    est_price = (
                        f"AUD {ln['estimated_unit_price']:.2f}"
                        if ln["estimated_unit_price"] is not None
                        else "N/A"
                    )
                    output += (
                        f"  | {ln['line_number']} | {ln['description']} | "
                        f"{ln['quantity_required']} | {ln['unit_of_measure']} | {est_price} |\n"
                    )
            output += f"- **RFQ Number (for quoting):** `{rfq['rfq_number']}`\n\n"

        output += (
            "To submit a quote, tell me: the RFQ Number (e.g. RFQ-2024-000001), "
            "your company (supplier) name, total quoted value (AUD excl. tax), "
            "quote validity days, delivery lead days, and payment terms days."
        )
        return output

    @tool(args_schema=SubmitQuoteInput)
    def submit_quote(
        rfq_number: str,
        supplier_name: str,
        total_quoted_value: float,
        validity_days: int = 30,
        delivery_lead_days: int = 14,
        payment_terms_days: int = 30,
        notes: str = "",
    ) -> str:
        """Submit a price quote for an open RFQ on behalf of a named supplier.

        The tool looks up the RFQ by number and the supplier by name. If a single
        supplier match is found the quote is saved immediately. If multiple matches
        are found the user is asked to clarify. If no match is found an error is returned.

        Args:
            rfq_number: The RFQ number (e.g. RFQ-2024-000001, shown in view_open_rfqs results).
            supplier_name: The supplier's company name (partial match is fine).
            total_quoted_value: Total quoted amount in AUD (excl. tax).
            validity_days: How many days the quote remains valid (default 30).
            delivery_lead_days: Estimated delivery lead time in days (default 14).
            payment_terms_days: Requested payment terms in days (default 30).
            notes: Any additional notes or conditions.
        """
        # ── 1. Resolve RFQ number → rfq_id ────────────────────────────────────
        rfq_lookup = db_interactions.lookup_rfq_by_number(rfq_number)
        if rfq_lookup is None:
            return (
                f"❌ No RFQ found with number '{rfq_number}'. "
                "Use view_open_rfqs to see available RFQ numbers."
            )
        if rfq_lookup["status"] not in ("PUBLISHED", "DRAFT"):
            return (
                f"❌ {rfq_lookup['rfq_number']} is not open for quotes "
                f"(status: {rfq_lookup['status']})."
            )
        rfq_id = rfq_lookup["rfq_id"]

        # ── 2. Resolve supplier name → supplier_id ─────────────────────────────
        matches = db_interactions.lookup_supplier_by_name(supplier_name)

        if not matches:
            return (
                f"❌ No supplier found matching '{supplier_name}'. "
                "Please check the name and try again, or ask to see the list of registered suppliers."
            )

        if len(matches) > 1:
            names = "\n".join(
                f"  - {m['supplier_name']} (ID: {m['supplier_id']})"
                for m in matches
            )
            return (
                f"Multiple suppliers match '{supplier_name}':\n{names}\n\n"
                "Please provide a more specific supplier name so I can identify the correct one."
            )

        supplier_id = matches[0]["supplier_id"]
        resolved_name = matches[0]["supplier_name"]

        # ── 3. Submit the quote ────────────────────────────────────────────────
        success, message = db_interactions.submit_quote(
            rfq_id=rfq_id,
            supplier_id=supplier_id,
            total_quoted_value=total_quoted_value,
            validity_days=validity_days,
            delivery_lead_days=delivery_lead_days,
            payment_terms_days=payment_terms_days,
            notes=notes,
        )
        if success:
            return f"✅ {message}"
        return f"❌ Failed to submit quote for {resolved_name}: {message}"

    return {
        "view_open_rfqs": view_open_rfqs,
        "submit_quote": submit_quote,
    }

# Made with Bob

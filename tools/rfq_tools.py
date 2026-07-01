"""
RFQ (Request for Quotation) Tools Module
Handles RFQ creation and management.
"""

import re
from datetime import datetime
from typing import Any, List
from langchain_core.tools import tool
from pydantic import BaseModel, Field
from admin_agent import ContractManager


class RFQItem(BaseModel):
    """A single line item in an RFQ."""
    description: str = Field(..., description="Description of the item being requested")
    quantity: int = Field(..., description="Quantity required", gt=0)
    estimated_unit_price: float = Field(..., description="Estimated unit price in AUD", ge=0)
    unit_of_measure: str = Field(default="EA", description="Unit of measure (e.g. EA, BX)")


class CreateRFQInput(BaseModel):
    """Input schema for creating a Request for Quotation."""
    title: str = Field(..., description="Short title for the RFQ")
    description: str = Field(..., description="Detailed description of what is being sourced")
    submission_deadline: str = Field(..., description="Supplier submission deadline in MM/DD/YYYY format")
    items: List[RFQItem] = Field(..., description="List of items being requested", min_length=1)


def create_rfq_tools(db_interactions: ContractManager, llm: Any):
    """Create RFQ related tool functions."""

    @tool(args_schema=CreateRFQInput)
    def create_rfq(
        title: str,
        description: str,
        submission_deadline: str,
        items: List[RFQItem],
    ) -> str:
        """Create a Request for Quotation (RFQ) and save it to the procurement database."""

        # Validate date format
        try:
            datetime.strptime(submission_deadline, '%m/%d/%Y')
        except ValueError:
            return "Error: Invalid submission deadline format. Please use MM/DD/YYYY format."

        # Build preview table
        output = "=== REQUEST FOR QUOTATION (RFQ) ===\n\n"
        output += f"**Title:** {title}\n\n"
        output += f"**Description:** {description}\n\n"
        output += f"**Submission Deadline:** {submission_deadline}\n\n"

        output += "**Items Requested:**\n"
        output += "| Line | Description | Quantity Required | Unit of Measure | Estimated Unit Price | Estimated Total |\n"
        output += "|------|-------------|-------------------|-----------------|---------------------|----------------|\n"

        total_estimated = 0.0
        items_as_dicts = []
        for idx, item in enumerate(items, 1):
            # item may arrive as a dict (LangChain tool invocation) or as a Pydantic model
            if isinstance(item, dict):
                desc = item.get('description', 'N/A')
                qty = item.get('quantity', 0)
                uom = item.get('unit_of_measure', 'EA')
                est_price = item.get('estimated_unit_price', 0.0)
            else:
                desc = item.description
                qty = item.quantity
                uom = item.unit_of_measure
                est_price = item.estimated_unit_price

            line_total = qty * est_price
            total_estimated += line_total
            output += f"| {idx} | {desc} | {qty} | {uom} | ${est_price:.2f} | ${line_total:.2f} |\n"
            items_as_dicts.append({
                'description': desc,
                'quantity': qty,
                'unit_of_measure': uom,
                'estimated_unit_price': est_price,
            })

        output += f"\n**Total Estimated Value:** ${total_estimated:.2f}\n\n"

        # Save to database
        success, result = db_interactions.create_rfq(
            title=title,
            description=description,
            submission_deadline=submission_deadline,
            items=items_as_dicts,
        )
        if success:
            output += f"✅ RFQ saved successfully. **RFQ Number:** {result}"
        else:
            output += f"⚠️ RFQ preview created but could not be saved to the database: {result}"

        return output

    @tool
    def get_rfqs_and_quotations(query: str = "") -> str:
        """Fetch RFQ headers, or detailed data for a specific RFQ number.

        Args:
            query: Optional query containing an RFQ number.
        """
        
        # Extract RFQ number if present
        rfq_number = None
        if query:
            match = re.search(r'RFQ-\d{4}-\d{6}', query, re.IGNORECASE)
            if match:
                rfq_number = match.group(0).upper()
        
        rfqs = db_interactions.get_rfqs_with_quotations(rfq_number=rfq_number)
        if not rfqs:
            if rfq_number:
                return f"No RFQ found for {rfq_number}."
            return "No RFQs or quotations found in the procurement database."

        if rfq_number:
            output = f"RFQ and quotation details for {rfq_number}:\n\n"
            for rfq in rfqs:
                output += (
                    f"RFQ ID: {rfq['rfq_id']}\n\n"
                    f"RFQ Number: {rfq['rfq_number']}\n\n"
                    f"RFQ Title: {rfq['title']}\n\n"
                    f"Status: {rfq['status']}\n\n"
                    f"Estimated Value: {rfq['currency']} {rfq['estimated_value'] if rfq['estimated_value'] is not None else 'N/A'}\n\n"
                    f"Awarded Value: {rfq['currency']} {rfq['awarded_value'] if rfq['awarded_value'] is not None else 'N/A'}\n\n\n"
                )

                output += "RFQ Lines:\n"
                if rfq["lines"]:
                    output += "| RFQ ID | Line Number | Description | Specification | Quantity Required | Unit of Measure | Estimated Unit Price | Estimated Line Total |\n"
                    output += "|--------|-------------|-------------|---------------|-------------------|-----------------|----------------------|----------------------|\n"
                    for line in rfq["lines"]:
                        output += (
                            f"| {rfq['rfq_id']} | {line['line_number']} | {line['description']} | "
                            f"{line['specification'] or 'N/A'} | {line['quantity_required']} | {line['unit_of_measure']} | "
                            f"{line['estimated_unit_price'] if line['estimated_unit_price'] is not None else 'N/A'} | "
                            f"{line['estimated_line_total'] if line['estimated_line_total'] is not None else 'N/A'} |\n"
                        )
                    
                    # Add Quote Details section under RFQ Lines
                    output += "\n**Quote Details:**\n"
                    if rfq["quotations"]:
                        output += "| RFQ ID | Supplier ID | Total Quoted Value | Submitted At |\n"
                        output += "|--------|-------------|-------------------|-------------|\n"
                        for quotation in rfq["quotations"]:
                            output += (
                                f"| {rfq['rfq_id']} | {quotation['supplier_id']} | "
                                f"{quotation['currency']} {quotation['total_quoted_value'] if quotation['total_quoted_value'] is not None else 'N/A'} | "
                                f"{quotation['submitted_at'] or 'Not submitted'} |\n"
                            )
                    else:
                        output += "  - No quotes submitted yet\n"
                else:
                    output += "  - No RFQ lines found\n"

                output += "\nQuotations:\n"
                if rfq["quotations"]:
                    for quotation in rfq["quotations"]:
                        output += (
                            f"  - Supplier: {quotation['supplier_name']} ({quotation['supplier_id']})\n"
                            f"    Status: {quotation['response_status']} | Submitted At: {quotation['submitted_at'] or 'Not submitted'} | Rank: {quotation['rank'] if quotation['rank'] is not None else 'N/A'}\n"
                            f"    Total Quoted Value: {quotation['currency']} {quotation['total_quoted_value'] if quotation['total_quoted_value'] is not None else 'N/A'} | Validity: {quotation['validity_days'] if quotation['validity_days'] is not None else 'N/A'} days\n"
                            f"    Delivery Lead: {quotation['delivery_lead_days'] if quotation['delivery_lead_days'] is not None else 'N/A'} days | Payment Terms: {quotation['payment_terms_days'] if quotation['payment_terms_days'] is not None else 'N/A'} days\n"
                            f"    Scores - Technical: {quotation['technical_score'] if quotation['technical_score'] is not None else 'N/A'}, Commercial: {quotation['commercial_score'] if quotation['commercial_score'] is not None else 'N/A'}, Weighted: {quotation['weighted_score'] if quotation['weighted_score'] is not None else 'N/A'}\n"
                        )
                else:
                    output += "  - No quotations found\n"

                output += "\n"

            return output

        output = "Existing RFQ headers:\n\n"
        output += (
            "| RFQ Number | Status | Type | Title | Business Unit | Issue Date | Awarded Supplier |\n"
            "| --- | --- | --- | --- | --- | --- | --- |\n"
        )
        for rfq in rfqs:
            output += (
                f"| {rfq['rfq_number']} | {rfq['status']} | {rfq['rfq_type']} | {rfq['title']} | "
                f"{rfq['business_unit'] or 'Not specified'} | {rfq['issue_date'] or 'Not specified'} | "
                f"{rfq['awarded_supplier_name']} |\n"
            )

        return output
    
    return {
        'create_rfq': create_rfq,
        'get_rfqs_and_quotations': get_rfqs_and_quotations
    }

# Made with Bob

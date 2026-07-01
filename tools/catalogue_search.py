"""
Catalogue Search Tools Module
Handles searching and displaying catalogue items from the CIF database.
"""

from typing import Any
from langchain_core.tools import tool
from admin_agent import ContractManager


def create_catalogue_search_tool(db_interactions: ContractManager, llm: Any):
    """Create the catalogue search tool function."""
    
    @tool
    def search_catalogue_items(query: str) -> str:
        """Search supplier catalogue items from the CIF-backed catalogue table.

        Args:
            query: The search query - item description, supplier part number,
                   manufacturer part number, manufacturer name, or supplier name.
        """
        if not query.strip():
            return "Please provide a catalogue search term."

        # Use LLM to intelligently extract the search term from the user's prompt
        extraction_prompt = f"""Extract ONLY the actual item name, product description, part number, or search term from the following text.
Do not include any action words like "search", "find", "look for", etc.
Return ONLY the item/product name or search term itself, nothing else.

Text: {query}

Search term:"""

        try:
            response = llm.invoke(extraction_prompt)
            search_term = str(response.content).strip().strip('"').strip("'")
        except Exception as e:
            # Fallback to using the original query if LLM extraction fails
            print(f"LLM extraction failed: {str(e)}, using original query")
            search_term = query.strip()

        if not search_term:
            return "Please provide a catalogue search term."

        items = db_interactions.search_catalogue_items(search_term)
        if not items:
            # Return a special marker that signals the agent to try contract search
            return f"NO_CATALOGUE_RESULTS:{search_term}"

        output = "Catalogue search results:\n\n"
        output += (
            "| Supplier Name | Supplier ID | Supplier Part ID | Description | Unit Price | UOM | Lead Time (days) |\n"
            "| --- | --- | --- | --- | --- | --- | --- |\n"
        )
        for item in items:
            output += (
                f"| {item['supplier_name']} | {item['supplier_id']} | {item['supplier_part_id']} | "
                f"{item['description_short']} | {item['currency']} {item['unit_price']:.2f} | "
                f"{item['unit_of_measure']} | {item['lead_time_days']} |\n"
            )

        output += "\n---\n\n"
        output += "Would you like to:\n"
        output += "1. Create a Purchase Order from these items?\n"
        output += "2. Create a Request for Quotation (RFQ)?\n"
        output += "3. Continue searching?\n"

        return output
    
    return search_catalogue_items

# Made with Bob

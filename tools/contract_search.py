"""
Contract Search Tools Module
Handles searching and extracting details from contracts stored in the database.
"""

from typing import Any, List
import sqlite3
from langchain_core.documents import Document
from langchain_core.tools import tool
from admin_agent import ContractManager


def create_contract_search_tools(db_interactions: ContractManager, llm: Any):
    """Create contract search related tool functions."""
    
    @tool
    def search_contracts(query: str) -> str:
        """Search for relevant contract line items based on item description using fuzzy matching.

        Args:
            query: The search query - description of what needs to be purchased.
        """

        # Use LLM to intelligently extract the search term from the user's prompt
        extraction_prompt = f"""Extract ONLY the actual item name, product description, service description, or search term from the following text.
Do not include any action words like "search", "find", "look for", "contract for", etc.
Return ONLY the item/product/service name or search term itself, nothing else.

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
            return "Please provide a search term."

        # Search contracts_lines table with fuzzy matching
        try:
            conn = sqlite3.connect(db_interactions.procurement_db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Split search term into keywords for better fuzzy matching
            keywords = search_term.lower().split()
            
            # Build fuzzy search query - match if ALL keywords are found in item_description
            # This ensures "Cisco Switch" finds items containing both "Cisco" AND "Switch"
            where_clauses = []
            params = []
            for keyword in keywords:
                where_clauses.append("LOWER(cl.item_description) LIKE ?")
                params.append(f"%{keyword}%")
            
            # Use AND to ensure all keywords are present
            where_condition = " AND ".join(where_clauses)
            
            # Calculate relevance score based on:
            # 1. How many keywords match (already guaranteed by AND)
            # 2. Position of first keyword (earlier is better)
            # 3. Unit price (lower is better as tiebreaker)
            query_sql = f"""
            SELECT
                cl.contract_number,
                cl.item_description,
                cl.unit_price,
                cl.currency,
                cl.lead_time_days,
                ch.supplier_name,
                s.supplier_id,
                ch.validity_start_date,
                ch.validity_end_date,
                INSTR(LOWER(cl.item_description), ?) as first_keyword_position
            FROM contracts_lines cl
            JOIN contracts_header ch ON cl.contract_id = ch.contract_id
            LEFT JOIN suppliers s ON s.supplier_name = ch.supplier_name
            WHERE {where_condition}
            ORDER BY first_keyword_position ASC, cl.unit_price ASC
            LIMIT 10
            """
            
            # Add first keyword for position calculation
            all_params = [keywords[0]] + params
            
            cursor.execute(query_sql, all_params)
            results = cursor.fetchall()
            conn.close()
            
            if not results:
                return f"No contract line items found matching '{search_term}'."
            
            # Format results as table
            output = f"Found {len(results)} contract line item(s) matching '{search_term}':\n\n"
            output += "| Item Description | Unit Price | Currency | Lead Time (days) | Supplier Name | Supplier ID | Contract # |\n"
            output += "| --- | --- | --- | --- | --- | --- | --- |\n"
            
            for row in results:
                item_desc = row['item_description'][:60] + "..." if len(row['item_description']) > 60 else row['item_description']
                supplier_id = row['supplier_id'] if row['supplier_id'] else 'N/A'
                output += f"| {item_desc} | {row['unit_price']:.2f} | {row['currency']} | {row['lead_time_days'] or 'N/A'} | {row['supplier_name']} | {supplier_id} | {row['contract_number']} |\n"
            
            output += f"\n**Found {len(results)} item(s) with pricing details**\n"
            output += "\n---\n\n"
            output += "Would you like to:\n"
            output += "1. Create a Purchase Order from these items?\n"
            output += "2. Create a Request for Quotation (RFQ)?\n"
            output += "3. Continue searching?\n"
            
            return output
            
        except Exception as e:
            return f"Error searching contracts: {str(e)}"

    @tool
    def extract_contract_details(contract_text: str) -> str:
        """Extract key details from contract text using LLM.

        Args:
            contract_text: The contract text to extract details from.
        """

        if not contract_text.strip():
            return "Please provide contract text to extract details from."

        extraction_prompt = f"""Extract the following key details from this contract text:
1. Item Description
2. Price (with currency)
3. Unit of Measure
4. Lead Time

Format your response as:
- Item Description: [description]
- Price: [price with currency]
- Unit of Measure: [unit]
- Lead Time: [lead time]

Contract Text:
{contract_text}

Extracted Details:"""

        try:
            response = llm.invoke(extraction_prompt)
            return str(response.content)
        except Exception as e:
            return f"Error extracting contract details: {str(e)}"

    @tool
    def list_all_contracts(unused: str = "") -> str:
        """List all contracts currently stored in the database.

        Args:
            unused: Not used, but required for tool interface.
        """
        contracts = db_interactions.get_all_contracts()
        if not contracts:
            return "No contracts found in the database."

        output = "Contracts in database:\n\n"
        for i, contract in enumerate(contracts, 1):
            output += f"{i}. {contract}\n"
        return output
    
    return {
        'search_contracts': search_contracts,
        'extract_contract_details': extract_contract_details,
        'list_all_contracts': list_all_contracts
    }

# Made with Bob

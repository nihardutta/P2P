"""
Refactored Procurement Agent
Uses modular tool functions from the tools package.
"""

import os
import re
from typing import List, Dict, Any, Optional
from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import Tool, BaseTool
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, BaseMessage
from langchain_core.runnables import RunnablePassthrough
from admin_agent import ContractManager
from dotenv import load_dotenv

# Import modular tool creators
from tools import (
    create_catalogue_search_tool,
    create_contract_search_tools,
    create_purchase_order_tools,
    create_rfq_tools,
    create_cart_tool,
    create_supplier_tools,
)

# Load environment variables
load_dotenv()


class ContractAgent:
    """Langchain agent for contract management and procurement."""

    def __init__(self, cart: list = None, last_catalogue_results: list = None):
        """Initialize the contract agent with Groq LLM.

        Args:
            cart: Shared cart list reference (e.g. st.session_state.cart).
            last_catalogue_results: Shared last catalogue search results reference.
        """
        self.db_interactions = ContractManager()
        self.contract_manager = self.db_interactions
        # Shared mutable references — mutated in-place by the cart tool
        self._cart = cart if cart is not None else []
        self._last_catalogue_results = last_catalogue_results if last_catalogue_results is not None else []

        # Initialize Groq LLM using init_chat_model
        self.llm = init_chat_model(
            model=os.getenv("MODEL", "mixtral-8x7b-32768"),
            model_provider="groq",
            api_key=os.getenv("GROQ_API_KEY"),
            temperature=0,
        )

        # Bind tools to LLM
        self.tools = self._create_tools()
        self.llm_with_tools = self.llm.bind_tools(self.tools)

        # Supplier-only tools and LLM binding (view RFQs + submit quote only)
        self._supplier_tools = self._create_supplier_tools()
        self._llm_with_supplier_tools = self.llm.bind_tools(self._supplier_tools)

        # System prompt
        self.system_prompt = """You are a helpful procurement assistant supporting three personas:

        1. Contract Administrator Persona:
        - Help users upload and manage supplier contracts
        - Upload catalogue CIF files and store catalogue items in the database
        - Confirm successful contract or catalogue additions to the database
        
        2. Requester Persona:
        - Help users find relevant contracts for items they need to purchase
        - Extract and present contract details: item description, price, unit of measure, and lead time
        - Fetch and present existing purchase orders with supplier and line-item details
        - Fetch and present RFQs together with RFQ lines and supplier quotations
        - Search catalogue items and present matching supplier catalogue entries
        - Answer questions about contract terms, clauses, and conditions using the vector store

        **CRITICAL SEARCH ORDER:**
        When a user searches for an item or product (pricing / availability):
        1. ALWAYS use search_catalogue_items tool FIRST
        2. ONLY use search_contracts tool if catalogue search returns no results
        3. NEVER skip catalogue search and go directly to contract search

        **Contract Details (non-pricing questions):**
        When a requester asks about contract terms, conditions, or clauses — such as payment terms,
        warranty, delivery policy, termination clauses, SLA, liability, or any other non-pricing
        contract detail — use the query_contract_details tool. This tool performs a semantic
        similarity search over the full contract documents in the vector store and returns an
        LLM-synthesised answer grounded in the actual contract text. Do NOT use search_contracts
        (which only covers pricing line items) for these questions.
        
        **Cart Workflow:**
        Users build a cart by asking you to add items. When a user says something like "add that to my cart",
        "add the chair", "add 3 of those", or "add OFP-CHAIR-3302 qty 2":
        1. Use the add_to_cart tool with the supplier_part_id from the most recent catalogue search results.
        2. The tool will handle supplier validation and quantity merging automatically.
        3. Confirm what was added and the current cart size.
        4. If the item's supplier conflicts with items already in the cart, relay the error to the user.

        **Purchase Order Creation Workflow:**
        When the user wants to create a purchase order from their cart:
        1. The sidebar shows a "Create Purchase Order from Cart" button — direct the user there.
        2. The form collects PO Title, Requester Name, and Delivery Address.
        3. All cart items are transferred to PO line items automatically.
        If the user insists on creating a PO directly through chat, use the create_purchase_order tool with these fields:
          {
            "title": "Office Supplies Order",
            "requester": "John Smith",
            "items": [
              {
                "description": "Item description from search results",
                "quantity": 2,
                "unit_price": 100.00,
                "supplier_id": "SUPPLIER-ID-FROM-SEARCH"
              }
            ],
            "delivery_address": {
              "address_line": "123 Main St",
              "city": "Sydney",
              "state": "NSW",
              "postcode": "2000"
            }
          }
        
        **RFQ Creation Workflow:**
         When catalogue or contract search returns results:
         1. Ask user if they would like to create an RFQ (Request for Quotation)
         2. If yes, collect the following information:
            - RFQ Title
            - RFQ Description
            - Submission Deadline (MM/DD/YYYY format)
            - Item description
            - Quantity required (must be a positive integer)
            - Estimated unit price
         3. Call the create_rfq tool passing each field as a separate argument (title, description,
            submission_deadline, items). Do NOT wrap them in a JSON string.

        3. Supplier Persona:
        - Help suppliers view open RFQs and submit competitive quotes.
        
        **Supplier — View RFQs:**
        When a supplier asks to see open RFQs, available tenders, or what they can quote on:
        1. Use the view_open_rfqs tool. It returns all RFQs with status PUBLISHED or DRAFT.
        2. Present each RFQ clearly: RFQ number, title, deadline, and line items. The RFQ number is what suppliers use to quote.

        **Supplier — Submit Quote:**
        When a supplier wants to submit a quote:
        1. Ask for: RFQ Number (e.g. RFQ-2024-000001), their company / supplier name,
           Total Quoted Value (AUD excl. tax), Validity Days, Delivery Lead Days,
           Payment Terms Days, and optional Notes.
        2. Pass the RFQ Number as `rfq_number` and the supplier's company name as
           `supplier_name` to the submit_quote tool — the tool resolves both automatically.
        3. If the tool returns multiple supplier name matches, ask the user to be more specific.
        4. Confirm success and remind the supplier they can revise their quote before the deadline.

        Always be professional, clear, and helpful. When presenting contract details or procurement records, format them in an easy-to-read manner. Guide users through the PO/RFQ creation process step by step."""

        # Supplier persona system prompt — strictly scoped to RFQ viewing and quote submission
        self.supplier_system_prompt = """You are a supplier portal assistant. Your ONLY job is to help suppliers:
        1. View open RFQs (Requests for Quotation) that are available for quoting.
        2. Submit or revise quotes for those RFQs.

        You MUST NOT help with anything else — including but not limited to:
        - Searching catalogues or contracts
        - Creating or viewing purchase orders
        - Creating RFQs
        - Any administrative tasks

        If the supplier asks for anything outside of viewing RFQs or submitting quotes, politely decline and remind them that this portal is only for RFQ viewing and quote submission.

        **View RFQs:**
        When a supplier asks to see open RFQs, available tenders, or what they can quote on:
        1. Use the view_open_rfqs tool. It returns all RFQs with status PUBLISHED or DRAFT.
        2. Present each RFQ clearly: RFQ number, title, deadline, and line items.
        3. The RFQ number (e.g. RFQ-2024-000001) is what suppliers use when submitting a quote.

        **Submit Quote:**
        When a supplier wants to submit a quote:
        1. Collect: RFQ Number, company/supplier name, Total Quoted Value (AUD excl. tax),
           Validity Days, Delivery Lead Days, Payment Terms Days, and optional Notes.
        2. Pass the RFQ Number as `rfq_number` and the supplier's company name as `supplier_name`
           to the submit_quote tool — the tool resolves both to their database IDs automatically.
        3. If multiple suppliers match the name, ask for a more specific name.
        4. Confirm success and remind them they can revise their quote before the deadline.

        Always be professional and concise."""

    def _create_tools(self) -> List[BaseTool]:
        """Create tools for the agent using modular functions."""
        
        catalogue_search_tool = create_catalogue_search_tool(self.db_interactions, self.llm)
        contract_tools = create_contract_search_tools(self.db_interactions, self.llm)
        po_tools = create_purchase_order_tools(self.db_interactions, self.llm)
        rfq_tools = create_rfq_tools(self.db_interactions, self.llm)
        cart_tool = create_cart_tool(self._cart, self._last_catalogue_results)
        supplier_tools = create_supplier_tools(self.db_interactions)

        tools = [
            catalogue_search_tool,
            contract_tools['search_contracts'],
            contract_tools['extract_contract_details'],
            contract_tools['query_contract_details'],
            contract_tools['list_all_contracts'],
            po_tools['get_purchase_orders'],
            po_tools['create_purchase_order'],
            rfq_tools['get_rfqs_and_quotations'],
            rfq_tools['create_rfq'],
            cart_tool,
            supplier_tools['view_open_rfqs'],
            supplier_tools['submit_quote'],
        ]

        return tools

    def _create_supplier_tools(self) -> List[BaseTool]:
        """Create the restricted tool set for the Supplier persona (view RFQs + submit quote only)."""
        supplier_tools = create_supplier_tools(self.db_interactions)
        return [
            supplier_tools['view_open_rfqs'],
            supplier_tools['submit_quote'],
        ]

    def _execute_tool_call(self, tool_call):
        """Execute a tool call and return the result."""
        tool_name = tool_call["name"]
        tool_args = tool_call.get("args", {})

        for tool in self.tools:
            if tool.name == tool_name:
                try:
                    # All tools are now @tool decorated, so use invoke()
                    result = tool.invoke(tool_args)
                    return result
                except Exception as e:
                    return f"Error executing tool {tool_name}: {str(e)}"

        return f"Tool {tool_name} not found"

    def _extract_purchase_order_number(self, query: str) -> Optional[str]:
        """Extract PO number from query string."""
        match = re.search(r'PO-\d{4}-\d{6}', query, re.IGNORECASE)
        return match.group(0).upper() if match else None

    def _extract_rfq_number(self, query: str) -> Optional[str]:
        """Extract RFQ number from query string."""
        match = re.search(r'RFQ-\d{4}-\d{6}', query, re.IGNORECASE)
        return match.group(0).upper() if match else None

    def process_supplier_message(self, message: str, chat_history: Optional[List] = None) -> str:
        """Process a message from the Supplier persona — restricted to view_open_rfqs and submit_quote only."""
        if chat_history is None:
            chat_history = []

        try:
            messages: List[BaseMessage] = [SystemMessage(content=self.supplier_system_prompt)]
            messages.extend(chat_history)
            messages.append(HumanMessage(content=message))

            response = self._llm_with_supplier_tools.invoke(messages)

            if hasattr(response, "tool_calls") and response.tool_calls:
                tool_results = []
                for tool_call in response.tool_calls:
                    tool_name = tool_call["name"]
                    tool_args = tool_call.get("args", {})
                    # Only execute the two allowed supplier tools
                    for tool in self._supplier_tools:
                        if tool.name == tool_name:
                            try:
                                tool_results.append(tool.invoke(tool_args))
                            except Exception as e:
                                tool_results.append(f"Error executing {tool_name}: {str(e)}")
                            break
                    else:
                        tool_results.append(
                            f"⛔ Action '{tool_name}' is not available in the Supplier portal."
                        )
                return "\n\n".join(tool_results)

            return str(response.content) if response.content else ""

        except Exception as e:
            return f"Error processing message: {str(e)}"

    def process_message(self, message: str, chat_history: Optional[List] = None) -> str:
        """Process a user message and return the agent's response."""
        if chat_history is None:
            chat_history = []

        try:
            normalized_message = message.lower()
            po_number = self._extract_purchase_order_number(message)
            rfq_number = self._extract_rfq_number(message)

            # Handle specific PO queries
            if po_number and (
                "purchase order" in normalized_message or "po" in normalized_message
            ):
                return self.get_purchase_orders_summary(message)

            # Handle specific RFQ queries
            if rfq_number and (
                "rfq" in normalized_message
                or "quotation" in normalized_message
                or "quote" in normalized_message
            ):
                return self.get_rfqs_and_quotations_summary(message)

            # Prepare messages for LLM
            messages: List[BaseMessage] = [SystemMessage(content=self.system_prompt)]
            messages.extend(chat_history)
            messages.append(HumanMessage(content=message))

            # Get LLM response with tool calls
            response = self.llm_with_tools.invoke(messages)

            # Check if there are tool calls
            if hasattr(response, "tool_calls") and response.tool_calls:
                tool_results = []
                for tool_call in response.tool_calls:
                    result = self._execute_tool_call(tool_call)
                    
                    # Check if catalogue search returned no results
                    if isinstance(result, str) and result.startswith("NO_CATALOGUE_RESULTS:"):
                        # Extract the search term and automatically try contract search
                        search_term = result.split(":", 1)[1]
                        print(f"No catalogue items found for '{search_term}'. Searching contracts...")
                        
                        # Find and execute contract search tool
                        for tool in self.tools:
                            if tool.name == "search_contracts":
                                try:
                                    contract_result = tool.invoke({"query": search_term})
                                    result = f"No catalogue items found for '{search_term}'.\n\nSearching contracts instead...\n\n{contract_result}"
                                except Exception as e:
                                    result = f"No catalogue items found for '{search_term}'. Error searching contracts: {str(e)}"
                                break
                    
                    tool_results.append(result)

                # Return the combined tool results
                return "\n\n".join(tool_results)

            # Return the content if no tool calls
            return str(response.content) if response.content else ""

        except Exception as e:
            return f"Error processing message: {str(e)}"

    def add_contract_from_file(self, file_path: str) -> str:
        """Add a contract file to the database."""
        success = self.db_interactions.add_contract(file_path)
        if success:
            return f"Successfully added contract from {file_path}"
        return f"Failed to add contract from {file_path}"
    
    def extract_contract_pricing(self, contract_source: Optional[str] = None) -> str:
        """Extract contract pricing information and store in database."""
        success, message = self.db_interactions.extract_contract_pricing(contract_source)
        return message

    def import_catalogue_from_file(self, file_path: str) -> str:
        """Import a CIF catalogue file."""
        success, message = self.db_interactions.import_cif_file(file_path)
        return message

    def search_and_extract(
        self, query: str, quantity: int = 1, delivery_date: str = ""
    ) -> Dict[str, Any]:
        """Search for contracts and extract details."""
        results = self.db_interactions.search_contracts(query, k=3)

        if not results:
            return {
                "found": False,
                "message": f"No relevant contracts found for '{query}'",
            }

        # Use the first result
        contract_text = results[0].page_content
        contract_source = results[0].metadata.get("source", "Unknown")

        # Extract details using LLM
        extraction_prompt = f"""Extract the following details from this contract text:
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
            response = self.llm.invoke(extraction_prompt)
            extracted_details = str(response.content)
        except Exception as e:
            extracted_details = f"Error extracting details: {str(e)}"

        return {
            "found": True,
            "contract_source": contract_source,
            "extracted_details": extracted_details,
            "quantity": quantity,
            "delivery_date": delivery_date,
        }

    def search_catalogue_items_summary(self, query: str) -> str:
        """Search catalogue items and return formatted summary."""
        catalogue_search_tool = create_catalogue_search_tool(self.db_interactions, self.llm)
        return catalogue_search_tool.invoke({"query": query})

    def search_catalogue_items_with_raw(self, query: str):
        """Search catalogue items and return (formatted_text, raw_items_list).

        Uses the same LLM-based term extraction as the tool so that the raw items
        always match what is shown in the formatted response.
        """
        extraction_prompt = (
            "Extract ONLY the actual item name, product description, part number, or search term "
            "from the following text.\nDo not include any action words like \"search\", \"find\", "
            "\"look for\", etc.\nReturn ONLY the item/product name or search term itself, nothing else.\n\n"
            f"Text: {query}\n\nSearch term:"
        )
        try:
            response = self.llm.invoke(extraction_prompt)
            search_term = str(response.content).strip().strip('"').strip("'")
        except Exception:
            search_term = query.strip()

        if not search_term:
            search_term = query.strip()

        raw_items = self.db_interactions.search_catalogue_items(search_term)
        formatted = self.search_catalogue_items_summary(query)
        return formatted, raw_items

    def get_purchase_orders_summary(self, query: str = "") -> str:
        """Get purchase orders summary."""
        po_tools = create_purchase_order_tools(self.db_interactions, self.llm)
        return po_tools['get_purchase_orders'].invoke({"query": query})

    def get_rfqs_and_quotations_summary(self, query: str = "") -> str:
        """Get RFQs and quotations summary."""
        rfq_tools = create_rfq_tools(self.db_interactions, self.llm)
        return rfq_tools['get_rfqs_and_quotations'].invoke({"query": query})

# Made with Bob

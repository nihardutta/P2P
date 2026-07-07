"""
Admin Agent - Refactored Version
Manages contract storage, catalogue management, and data retrieval using modular components.

This is the refactored version of db_interactions.py with functionality split into separate modules:
- admin_tools/contract_management.py: Contract vector store operations
- admin_tools/catalogue_management.py: CIF catalogue import and search
- admin_tools/purchase_order_management.py: Purchase order retrieval
- admin_tools/rfq_management.py: RFQ retrieval with quotations
"""

from typing import List, Dict, Optional, Any, Tuple
from langchain_core.documents import Document

# Import modular functions from admin_tools
from admin_tools import (
    # Contract management
    initialize_contract_vectorstore,
    add_contract as add_contract_func,
    search_contracts as search_contracts_func,
    search_contracts_full as search_contracts_full_func,
    get_all_contracts as get_all_contracts_func,
    clear_database as clear_database_func,
    extract_contract_pricing as extract_contract_pricing_func,
    
    # Catalogue management
    import_cif_file as import_cif_file_func,
    search_catalogue_items as search_catalogue_items_func,
    
    # Purchase order management
    get_purchase_orders as get_purchase_orders_func,
    
    # RFQ management
    get_rfqs_with_quotations as get_rfqs_with_quotations_func,
    create_rfq_in_db as create_rfq_in_db_func,
    get_open_rfqs as get_open_rfqs_func,
    submit_quote_to_db as submit_quote_to_db_func,
    lookup_supplier_by_name as lookup_supplier_by_name_func,
    lookup_rfq_by_number as lookup_rfq_by_number_func,
)


class ContractManager:
    """
    Manages contract storage and retrieval using Chroma vector store.
    This refactored version delegates functionality to modular components.
    """
    
    def __init__(self, persist_directory: str = "./chroma_db", procurement_db_path: str = "./procurement.db"):
        """
        Initialize the contract manager with Chroma vector store.
        
        Args:
            persist_directory: Directory to persist the vector store
            procurement_db_path: Path to the procurement SQLite database
        """
        self.persist_directory = persist_directory
        self.procurement_db_path = procurement_db_path
        
        # Initialize contract vectorstore components
        self.vectorstore, self.client, self.embeddings, self.text_splitter = \
            initialize_contract_vectorstore(persist_directory)
    
    def add_contract(self, file_path: str, metadata: Optional[Dict] = None) -> bool:
        """
        Add a contract document to the vector store.
        
        Args:
            file_path: Path to the contract file (PDF or TXT)
            metadata: Optional metadata to attach to the document
            
        Returns:
            bool: True if successful, False otherwise
        """
        return add_contract_func(self.vectorstore, self.text_splitter, file_path, metadata)
    
    def search_contracts(self, query: str, k: int = 3) -> List[Document]:
        """
        Search for relevant contracts based on query.
        Only returns chunks classified as 'line_item' or 'commercial' or any product or services that has pricing on it.
        
        Args:
            query: Search query describing the item/service needed
            k: Number of results to return
            
        Returns:
            List of relevant document chunks filtered to line items or commercial sections or product or services with pricing on it
        """
        return search_contracts_func(self.vectorstore, query, k)

    def search_contracts_full(self, query: str, k: int = 5) -> List[Document]:
        """
        Unfiltered similarity search over ALL contract chunks (including 'other' types).

        Used for non-pricing clause queries (warranty, shelf life, termination, etc.)
        where the relevant chunk may not be classified as line_item or commercial.

        Args:
            query: The question or clause topic to search for
            k: Number of chunks to return

        Returns:
            List of the k most semantically similar chunks regardless of chunk_type
        """
        return search_contracts_full_func(self.vectorstore, query, k)
    
    def get_all_contracts(self) -> List[str]:
        """
        Get list of all contract sources in the database.
        
        Returns:
            List of contract source file paths
        """
        return get_all_contracts_func(self.client)
    
    def clear_database(self) -> bool:
        """
        Clear all contracts from the database.
        
        Returns:
            bool: True if successful, False otherwise
        """
        result = clear_database_func(self.client, self.embeddings, self.persist_directory)
        if result and len(result) == 2:
            success, new_vectorstore = result
            if success and new_vectorstore:
                self.vectorstore = new_vectorstore
            return success
        return False
    
    def import_cif_file(self, file_path: str) -> Tuple[bool, str]:
        """
        Parse a TAB-separated CIF file and insert records into cif_catalog_items.
        
        Args:
            file_path: Path to the CIF file to import
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        return import_cif_file_func(self.procurement_db_path, file_path)
    
    def search_catalogue_items(self, query: str) -> List[Dict[str, Any]]:
        """
        Search catalogue items by description, supplier part, manufacturer part, or supplier name.
        
        Args:
            query: Search query string
            
        Returns:
            List of matching catalogue items
        """
        return search_catalogue_items_func(self.procurement_db_path, query)
    
    def get_purchase_orders(self, po_number: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Fetch purchase order headers, or include line details for a specific PO number.
        
        Args:
            po_number: Optional specific PO number to fetch with details
            
        Returns:
            List of purchase order dictionaries
        """
        return get_purchase_orders_func(self.procurement_db_path, po_number)
    
    def get_rfqs_with_quotations(self, rfq_number: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Fetch RFQ headers, or include lines and quotations for a specific RFQ number.
        
        Args:
            rfq_number: Optional specific RFQ number to fetch with details
            
        Returns:
            List of RFQ dictionaries
        """
        return get_rfqs_with_quotations_func(self.procurement_db_path, rfq_number)

    def create_rfq(
        self,
        title: str,
        description: str,
        submission_deadline: str,
        items: List[Dict],
    ) -> Tuple[bool, str]:
        """
        Create a new RFQ header and lines in the procurement database.

        Args:
            title: RFQ title
            description: RFQ description
            submission_deadline: Deadline in MM/DD/YYYY format
            items: List of item dicts (description, quantity, estimated_unit_price,
                   optionally unit_of_measure)

        Returns:
            Tuple of (success: bool, rfq_number_or_error: str)
        """
        return create_rfq_in_db_func(
            self.procurement_db_path, title, description, submission_deadline, items
        )

    def extract_contract_pricing(self, contract_source: Optional[str] = None) -> Tuple[bool, str]:
        """
        Extract contract pricing information from ChromaDB and insert into database tables.
        
        This function:
        1. Retrieves contract content from ChromaDB
        2. Uses LLM to extract header details (contract number, supplier name, dates, total value)
        3. Finds supplier_id from supplier name
        4. Inserts header into contracts_header table
        5. Extracts line item details (item description, unit price, currency, lead time)
        6. Inserts lines into contracts_lines table
        
        Args:
            contract_source: Optional specific contract source file to extract from
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        return extract_contract_pricing_func(self.client, self.procurement_db_path, contract_source)

    def get_open_rfqs(self) -> List[Dict[str, Any]]:
        """
        Fetch all RFQs that are open for supplier responses (PUBLISHED or DRAFT status).

        Returns:
            List of RFQ dicts, each with header fields and a 'lines' list.
        """
        return get_open_rfqs_func(self.procurement_db_path)

    def submit_quote(
        self,
        rfq_id: int,
        supplier_id: str,
        total_quoted_value: float,
        validity_days: int,
        delivery_lead_days: int,
        payment_terms_days: int,
        notes: str = "",
    ) -> Tuple[bool, str]:
        """
        Submit (or update) a supplier quote for an open RFQ.

        Returns:
            Tuple of (success: bool, message: str)
        """
        return submit_quote_to_db_func(
            self.procurement_db_path,
            rfq_id,
            supplier_id,
            total_quoted_value,
            validity_days,
            delivery_lead_days,
            payment_terms_days,
            notes,
        )

    def lookup_supplier_by_name(self, supplier_name: str) -> List[Dict[str, Any]]:
        """
        Search for suppliers by name (partial, case-insensitive).

        Returns:
            List of dicts with supplier_id, supplier_name, city, state.
        """
        return lookup_supplier_by_name_func(self.procurement_db_path, supplier_name)

    def lookup_rfq_by_number(self, rfq_number: str) -> Optional[Dict[str, Any]]:
        """
        Look up an RFQ by its human-readable number (e.g. RFQ-2024-000001).

        Returns:
            Dict with rfq_id, rfq_number, and status, or None if not found.
        """
        return lookup_rfq_by_number_func(self.procurement_db_path, rfq_number)

# Made with Bob
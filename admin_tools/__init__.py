"""
Admin Tools Package
Contains modular functions for database administration and management.
"""

from .contract_management import (
    initialize_contract_vectorstore,
    classify_chunk,
    add_contract,
    search_contracts,
    search_contracts_full,
    get_all_contracts,
    clear_database,
    extract_contract_pricing
)

from .catalogue_management import (
    import_cif_file,
    search_catalogue_items
)

from .purchase_order_management import (
    get_purchase_orders,
    build_purchase_order_header
)

from .rfq_management import (
    get_rfqs_with_quotations,
    build_rfq_header,
    create_rfq_in_db,
    get_open_rfqs,
    submit_quote_to_db,
    lookup_supplier_by_name,
    lookup_rfq_by_number,
)

__all__ = [
    # Contract management
    'initialize_contract_vectorstore',
    'classify_chunk',
    'add_contract',
    'search_contracts',
    'search_contracts_full',
    'get_all_contracts',
    'clear_database',
    'extract_contract_pricing',
    
    # Catalogue management
    'import_cif_file',
    'search_catalogue_items',
    
    # Purchase order management
    'get_purchase_orders',
    'build_purchase_order_header',
    
    # RFQ management
    'get_rfqs_with_quotations',
    'build_rfq_header',
    'create_rfq_in_db',
    'get_open_rfqs',
    'submit_quote_to_db',
    'lookup_supplier_by_name',
    'lookup_rfq_by_number',
]

# Made with Bob
# P2P Procurement System — Documentation Index

This directory contains all documentation for the P2P (Procure-to-Pay) procurement system.

---

## Documentation Files

### Setup & Usage
| File | Description |
|---|---|
| [README.md](README.md) | Main project documentation — features, installation, usage, architecture, database schema, and troubleshooting |

---

## Project Overview

The P2P system is an AI-assisted procurement platform with three personas:

| Persona | Primary role |
|---|---|
| **Contract Administrator** | Upload contracts and CIF catalogues; extract pricing into the relational database |
| **Requester** | Search catalogue / contracts, manage a cart, create Purchase Orders and RFQs |
| **Supplier** | Browse open RFQs and submit quotes — via the sidebar form or conversationally in chat |

---

## Source Code Map

### Application entry point
| File | Purpose |
|---|---|
| [`app.py`](../app.py) | Streamlit UI — persona selector, sidebar panels, chat loop, conversational quote state machine |
| [`procurement_agent_refactored.py`](../procurement_agent_refactored.py) | `ContractAgent` — LangChain tool-calling agent, system prompt, message processing |
| [`admin_agent.py`](../admin_agent.py) | `ContractManager` façade — delegates all DB/vector-store operations to `admin_tools/` |
| [`procurement_db.py`](../procurement_db.py) | SQLite schema DDL (tables, indexes, views) and database builder script |

### `tools/` — LangChain `@tool` definitions

| Module | Tools exposed |
|---|---|
| [`catalogue_search.py`](../tools/catalogue_search.py) | `search_catalogue_items` |
| [`contract_search.py`](../tools/contract_search.py) | `search_contracts`, `extract_contract_details`, `list_all_contracts` |
| [`purchase_order_tools.py`](../tools/purchase_order_tools.py) | `create_purchase_order`, `get_purchase_orders` |
| [`rfq_tools.py`](../tools/rfq_tools.py) | `create_rfq`, `get_rfqs_and_quotations` |
| [`cart_tool.py`](../tools/cart_tool.py) | `add_to_cart` |
| [`supplier_tools.py`](../tools/supplier_tools.py) | `view_open_rfqs`, `submit_quote` |

### `admin_tools/` — Pure database / vector-store functions

| Module | Responsibilities |
|---|---|
| [`contract_management.py`](../admin_tools/contract_management.py) | ChromaDB init, add/search/clear contracts, pricing extraction via LLM |
| [`catalogue_management.py`](../admin_tools/catalogue_management.py) | CIF file parsing, `cif_catalog_items` insert, catalogue keyword search |
| [`purchase_order_management.py`](../admin_tools/purchase_order_management.py) | PO header retrieval, line item building, SQLite queries |
| [`rfq_management.py`](../admin_tools/rfq_management.py) | RFQ CRUD, `get_open_rfqs`, `submit_quote_to_db`, `lookup_supplier_by_name` |

---

## Database Schema Summary

All tables reside in `procurement.db` (SQLite, WAL mode, foreign keys ON).

```
procurement.db
│
├── suppliers                    — Supplier master (ID, name, ABN, address, payment terms)
├── cif_catalog_items            — CIF 3.0 SKUs (part IDs, price, UoM, lead time)
│
├── purchase_orders              — PO headers (status, supplier, dates, financials)
├── purchase_order_lines         — PO line items (qty, unit price, tax, fulfilment)
│
├── request_for_quotation        — RFQ headers (title, deadline, estimated value, award)
├── rfq_lines                    — RFQ line items (description, qty, est. price)
├── rfq_supplier_responses       — Supplier quote responses (value, validity, scores, rank)
│
├── contracts_header             — Extracted contract headers (number, supplier, dates, value)
└── contracts_lines              — Extracted contract line items (description, unit price)

Views
├── v_active_catalog             — Active catalogue items with supplier name
├── v_po_summary                 — PO headers with supplier name and line count
└── v_rfq_summary                — RFQ headers with response count and awarded supplier
```

---

## Test Suite

All tests are in [`../tests/`](../tests/).

| File | Covers |
|---|---|
| `test_catalogue_tool.py` | Catalogue search tool functionality |
| `test_angle_grinder.py` | Catalogue search with a specific item query |
| `test_po_creation.py` | PO creation with correct field structures |
| `test_full_po_flow.py` | End-to-end PO creation workflow |
| `test_new_flow.py` | Updated procurement flow |
| `test_final_flow.py` | Final integrated flow |
| `test_contract_format.py` | Contract document format handling |
| `test_extract_pricing.py` | Pricing extraction from contracts |
| `test_nvidia_embeddings.py` | NVIDIA AI Endpoints embeddings integration |
| `test_both_formats.py` | Dual-format (PDF + TXT) contract handling |
| `test_all_tools.py` | All LangChain tools smoke test |
| `verify_implementation.py` | Implementation verification checks |

Run any test from the project root:

```bash
python tests/test_catalogue_tool.py
python tests/test_po_creation.py
```

---

## Key Workflows

### Supplier Quote via Chat
When a supplier types any of the following in the chat area, a step-by-step guided flow begins:
- *"Submit a quote"* / *"Submit quote"*
- *"I want to quote"* / *"Quote for RFQ"*
- *"Place a quote"* / *"Send a quote"*

The system collects: **RFQ ID → company name → total quoted value → validity days → delivery lead days → payment terms → notes**, then submits directly via `ContractManager.submit_quote()`. Type `cancel` to abort.

### Catalogue-First Search Order
When the Requester searches for any item:
1. `search_catalogue_items` is always called first.
2. Only if zero catalogue results are returned does the agent fall back to `search_contracts`.

### CIF Catalogue Import
The Contract Administrator uploads a TAB-separated CIF 3.0 file. The system parses each line into `cif_catalog_items`, enforcing `UNIQUE(supplier_id, supplier_part_id)`.

### Contract Pricing Extraction
After uploading a contract (PDF/TXT) to ChromaDB, the administrator triggers LLM-based extraction which:
1. Reads the contract chunks from ChromaDB.
2. Prompts the LLM to extract contract number, supplier, dates, total value, and individual line items.
3. Resolves the supplier name to a `supplier_id`.
4. Inserts the results into `contracts_header` and `contracts_lines`.

---

## Contributing

1. Place new Markdown documentation in the `docs/` directory.
2. Update this `INDEX.md` with a link and one-line description.
3. Keep source code map and schema summary in sync with actual code.
4. Follow the existing style: tables over bullet lists for reference material.

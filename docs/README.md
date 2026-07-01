# P2P Procurement System

An AI-powered Procure-to-Pay (P2P) system with three personas — **Contract Administrator**, **Requester**, and **Supplier** — built on LangChain, Groq LLM, ChromaDB, SQLite, and Streamlit.

---

## Features

### Contract Administrator Persona
- Upload supplier contracts (PDF or TXT) into the ChromaDB vector store
- Upload TAB-separated CIF 3.0 catalogue files to populate `cif_catalog_items`
- Extract pricing from uploaded contracts into the relational `contracts_header` / `contracts_lines` tables via LLM
- View all contracts stored in the vector store
- Clear the vector store database

### Requester Persona
- **Catalogue search** — search supplier catalogue items by description, part number, manufacturer, or supplier name
- **Contract search** — semantic fallback search when no catalogue items match
- **Shopping cart** — add catalogue items to a cart and manage quantities; cart enforces single-supplier per order
- **Purchase Order (PO) creation** — create POs from the cart via the sidebar form, or through chat
- **RFQ creation** — raise Requests for Quotation against catalogue or contract results
- **View POs** — browse existing purchase orders with line-item details
- **View RFQs & quotations** — browse RFQs with lines and supplier quote responses

### Supplier Persona
- Browse all open RFQs (status `PUBLISHED` or `DRAFT`) via the sidebar panel
- **Submit quotes via chat** — conversational step-by-step quote collection in the chat area:
  - The agent asks for each required field one at a time (RFQ ID, company name, total value, validity, lead time, payment terms, notes)
  - Supplier name is resolved automatically to a `supplier_id`
  - Ambiguous names prompt the supplier to clarify
  - Defaults provided for optional fields (validity 30 days, lead time 14 days, payment terms 30 days)
  - Type `cancel` at any step to abort the flow
- **Submit quotes via sidebar form** — full inline quote form inside each RFQ expander

---

## Architecture

| Layer | Technology |
|---|---|
| Frontend | Streamlit (`app.py`) |
| Agent framework | LangChain (tool-calling agent) |
| LLM | Groq API — configurable model via `MODEL` env var |
| Contract vector store | ChromaDB with NVIDIA AI Endpoints embeddings |
| Relational database | SQLite (`procurement.db`) |
| Embeddings | `langchain-nvidia-ai-endpoints` |

---

## Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd P2P
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

Requires **Python 3.10+** (uses the `X | Y` union type syntax).

### 3. Configure environment variables

Copy `.env.example` to `.env` and fill in your API keys:

```bash
cp .env.example .env
```

```env
GROQ_API_KEY=your_groq_api_key_here
NVIDIA_API_KEY=your_nvidia_api_key_here
MODEL=openai/gpt-oss-120b
MODEL_PROVIDER=groq
```

### 4. Initialise the database

```bash
python procurement_db.py
```

This creates `procurement.db` with all tables, indexes, and views.

### 5. (Optional) Load sample data

```bash
python insert_suppliers.py
python insert_dummy_data.py
```

---

## Running the Application

```bash
streamlit run app.py
```

Opens at `http://localhost:8501`.

---

## Usage

### Contract Administrator Workflow

1. Select **Contract Administrator** from the sidebar persona selector.
2. Upload a PDF or TXT contract file and click **Add Contract to Database**.
3. Select the uploaded contract from the dropdown and click **Extract Pricing from Selected Contract** to parse contract lines into the relational database.
4. Upload a TAB-separated CIF catalogue file and click **Import Catalogue CIF**.
5. Use **View All Contracts** to confirm stored contracts, or **Clear All Contracts** to reset the vector store.

### Requester Workflow

1. Select **Requester** from the sidebar.
2. Use the **Catalogue Search** bar to find supplier items — results are shown in chat.
3. Ask the agent in chat to add items to your cart (e.g. *"Add 2 of the Aeron chair"*).
4. Review and adjust quantities in the **Cart** sidebar panel.
5. Click **Create Purchase Order from Cart** and fill in the PO details form.
6. Use **Purchase Order Number** search or **RFQ Number** search to look up existing records.
7. Use **Contract Item Search** to search across contract documents.
8. To create an RFQ: after a catalogue or contract search, tell the agent *"Create an RFQ"* and follow the guided flow.

### Supplier Workflow

1. Select **Supplier** from the sidebar.
2. The sidebar **Open RFQs** panel auto-loads all published RFQs. Click **Refresh Open RFQs** to update.
3. Expand any RFQ to read its line items and fill in the inline **Submit a Quote** form.
4. Alternatively, type in chat: *"I want to submit a quote"* — the agent will ask for each field:
   - RFQ ID (numeric)
   - Your company name
   - Total quoted value (AUD excl. tax)
   - Quote validity days (default: 30)
   - Delivery lead time days (default: 14)
   - Payment terms days (default: 30)
   - Notes (optional)
5. Type `cancel` at any point to abort the quote submission.

---

## Project Structure

```
P2P/
├── app.py                          # Streamlit application + conversational quote flow
├── procurement_agent_refactored.py # LangChain ContractAgent (LLM + tool binding)
├── admin_agent.py                  # ContractManager façade (delegates to admin_tools/)
├── procurement_db.py               # SQLite schema DDL and database builder
├── db_interactions.py              # Legacy database interaction helpers
│
├── tools/                          # LangChain @tool definitions (one module per domain)
│   ├── __init__.py
│   ├── catalogue_search.py         # search_catalogue_items tool
│   ├── contract_search.py          # search_contracts, extract_contract_details tools
│   ├── purchase_order_tools.py     # create_purchase_order, get_purchase_orders tools
│   ├── rfq_tools.py                # create_rfq, get_rfqs_and_quotations tools
│   ├── cart_tool.py                # add_to_cart tool
│   └── supplier_tools.py           # view_open_rfqs, submit_quote tools
│
├── admin_tools/                    # Pure-function database operations (no LangChain)
│   ├── __init__.py
│   ├── contract_management.py      # ChromaDB vector store operations
│   ├── catalogue_management.py     # CIF import and catalogue search
│   ├── purchase_order_management.py# PO retrieval and building
│   └── rfq_management.py           # RFQ CRUD, quote submission, supplier lookup
│
├── tests/                          # Test suite
├── docs/                           # Documentation (this folder)
├── chroma_db/                      # ChromaDB persistence directory (runtime)
├── procurement.db                  # SQLite database (runtime)
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## Database Schema

All tables live in `procurement.db` (SQLite with WAL mode and foreign key enforcement).

| Table | Purpose |
|---|---|
| `suppliers` | Supplier master data (ID, name, ABN, contact, address, payment terms) |
| `cif_catalog_items` | CIF 3.0 catalogue line items — SKUs, pricing, UoM, lead time |
| `purchase_orders` | PO headers (status, supplier, dates, delivery address, financials) |
| `purchase_order_lines` | PO line items with quantity, unit price, tax, fulfilment tracking |
| `request_for_quotation` | RFQ headers (title, deadline, estimated value, award outcome) |
| `rfq_lines` | Individual items within an RFQ |
| `rfq_supplier_responses` | Supplier quote responses (value, validity, lead time, scores, rank) |
| `contracts_header` | Extracted contract headers (contract number, supplier, dates, total value) |
| `contracts_lines` | Extracted contract line items (description, unit price, lead time) |

### Key database views

| View | Purpose |
|---|---|
| `v_active_catalog` | Active catalogue items joined with supplier name |
| `v_po_summary` | PO headers with supplier name and line count |
| `v_rfq_summary` | RFQ headers with response count and awarded supplier |

---

## Components

### `ContractManager` (`admin_agent.py`)
Façade class that wires the Streamlit app and LangChain tools to the underlying `admin_tools` functions. Key methods:

| Method | Description |
|---|---|
| `add_contract(file_path)` | Adds a PDF/TXT contract to the ChromaDB vector store |
| `search_contracts(query, k)` | Semantic search over contracts, filtered to pricing chunks |
| `get_all_contracts()` | Lists all contract sources in the vector store |
| `clear_database()` | Wipes and reinitialises the ChromaDB collection |
| `extract_contract_pricing(contract_source)` | LLM-extracts header + line items into relational tables |
| `import_cif_file(file_path)` | Parses a TAB-separated CIF file into `cif_catalog_items` |
| `search_catalogue_items(query)` | Keyword search across descriptions and part numbers |
| `get_purchase_orders(po_number)` | Fetches PO headers (or full detail for a specific PO) |
| `get_rfqs_with_quotations(rfq_number)` | Fetches RFQ headers with lines and quote responses |
| `create_rfq(title, description, deadline, items)` | Creates a new RFQ header + lines |
| `get_open_rfqs()` | Returns all RFQs with status PUBLISHED or DRAFT |
| `submit_quote(rfq_id, supplier_id, ...)` | Creates or updates a supplier quote response |
| `lookup_supplier_by_name(name)` | Partial, case-insensitive supplier name search |

### `ContractAgent` (`procurement_agent_refactored.py`)
LangChain agent that binds all tools to the Groq LLM and handles `process_message()`. All three personas share one agent instance; routing is governed by the system prompt and, for the Supplier persona, by the conversational quote state machine in `app.py`.

### Streamlit App (`app.py`)
- Persona selector (sidebar radio)
- Per-persona sidebar panels (file upload / cart / RFQ list)
- Shared chat history (`st.session_state.chat_history`)
- Supplier conversational quote state machine (`supplier_quote_draft` session state)

---

## Requirements

- Python 3.10+
- Groq API key
- NVIDIA API key (for ChromaDB embeddings)
- Internet connection for LLM API calls

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `ImportError` on startup | Run `pip install -r requirements.txt` |
| `GROQ_API_KEY` error | Check `.env` contains a valid key |
| `NVIDIA_API_KEY` error | Check `.env` contains a valid NVIDIA key |
| Vector store / embedding errors | Delete `chroma_db/` and restart |
| `procurement.db` schema errors | Re-run `python procurement_db.py` |
| Supplier not found when quoting | Check the exact company name via the sidebar Open RFQs panel |

---

## License

MIT License

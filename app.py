import streamlit as st
import os
from procurement_agent_refactored import ContractAgent
from langchain_core.messages import HumanMessage, AIMessage

# Page configuration
st.set_page_config(
    page_title="Procurement System",
    page_icon="🛒",
    layout="wide"
)

# ─── Sidebar width override (25% sidebar / 75% main) ──────────────────────────
st.markdown(
    """
    <style>
        [data-testid="stSidebar"] {
            min-width: 25vw !important;
            max-width: 25vw !important;
            width: 25vw !important;
        }
        [data-testid="stSidebar"] > div:first-child {
            width: 25vw !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# ─── Session State Initialisation ─────────────────────────────────────────────

# Initialise cart and last_catalogue_results BEFORE the agent so we can pass refs in
if 'cart' not in st.session_state:
    st.session_state.cart = []

if 'last_catalogue_results' not in st.session_state:
    st.session_state.last_catalogue_results = []

if 'agent' not in st.session_state:
    st.session_state.agent = ContractAgent(
        cart=st.session_state.cart,
        last_catalogue_results=st.session_state.last_catalogue_results,
    )

if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

if 'persona' not in st.session_state:
    st.session_state.persona = "Requester"

# Track previous persona so we can detect switches and clear chat
if 'prev_persona' not in st.session_state:
    st.session_state.prev_persona = st.session_state.persona

# Supplier session state
if 'supplier_name_input' not in st.session_state:
    st.session_state.supplier_name_input = ""

# Conversational quote collection: None when idle, dict when collecting fields
if 'supplier_quote_draft' not in st.session_state:
    st.session_state.supplier_quote_draft = None

# PO creation state: tracks whether the user is mid-way through PO creation from cart
if 'cart_po_step' not in st.session_state:
    st.session_state.cart_po_step = None  # None | 'collecting_details' | 'done'

# ─── Cart Helpers ──────────────────────────────────────────────────────────────

def cart_remove(catalog_item_id: int) -> None:
    st.session_state.cart = [
        i for i in st.session_state.cart if i['catalog_item_id'] != catalog_item_id
    ]


def cart_total() -> float:
    return sum(i['unit_price'] * i['quantity'] for i in st.session_state.cart)


def cart_supplier_ids() -> set:
    return {i['supplier_id'] for i in st.session_state.cart}


# ─── Title ─────────────────────────────────────────────────────────────────────

st.title("🛒 Procurement System")
st.markdown("---")

# ─── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("Settings")

    # Persona selection
    persona_options = ["Contract Administrator", "Requester", "Supplier"]
    persona_index = (
        persona_options.index(st.session_state.persona)
        if st.session_state.persona in persona_options
        else 1
    )
    persona = st.radio("Select Persona:", persona_options, index=persona_index)

    # Clear chat history and any in-progress quote flow whenever the persona changes
    if persona != st.session_state.prev_persona:
        st.session_state.chat_history = []
        st.session_state.prev_persona = persona
        st.session_state.supplier_quote_draft = None

    st.session_state.persona = persona

    st.markdown("---")

    # ── Contract Administrator panel ──────────────────────────────────────────
    if persona == "Contract Administrator":
        st.subheader("📁 Upload Contracts")
        st.write("Upload supplier contracts and catalogue CIF files to the database")

        uploaded_file = st.file_uploader(
            "Choose a contract file",
            type=['pdf', 'txt'],
            help="Upload PDF or TXT contract files",
            key="contract_uploader"
        )

        if uploaded_file is not None:
            temp_path = f"./temp_{uploaded_file.name}"
            with open(temp_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            if st.button("Add Contract to Database"):
                with st.spinner("Adding contract..."):
                    result = st.session_state.agent.add_contract_from_file(temp_path)
                    st.success(result)
                    st.session_state.chat_history.append(HumanMessage(content=f"Added contract: {uploaded_file.name}"))
                    st.session_state.chat_history.append(AIMessage(content=result))

                if os.path.exists(temp_path):
                    os.remove(temp_path)

        st.markdown("---")

        st.subheader("💰 Extract Contract Pricing")
        st.write("Extract pricing information from uploaded contracts and store in database")

        try:
            all_contracts = st.session_state.agent.db_interactions.get_all_contracts()
            if all_contracts:
                selected_contract = st.selectbox(
                    "Select a contract to extract pricing from:",
                    options=all_contracts,
                    format_func=lambda x: os.path.basename(x)
                )
                if st.button("Extract Pricing from Selected Contract"):
                    with st.spinner(f"Extracting pricing from {os.path.basename(selected_contract)}..."):
                        result = st.session_state.agent.extract_contract_pricing(selected_contract)
                        if result.startswith("Successfully"):
                            st.success(result)
                        else:
                            st.error(result)
                        st.session_state.chat_history.append(HumanMessage(content=f"Extracted pricing from contract: {os.path.basename(selected_contract)}"))
                        st.session_state.chat_history.append(AIMessage(content=result))
            else:
                st.info("No contracts found in database. Please upload contracts first.")
        except Exception as e:
            st.error(f"Error loading contracts: {str(e)}")

        st.markdown("---")

        st.subheader("📦 Upload Catalogue CIF")
        cif_file = st.file_uploader(
            "Choose a CIF file",
            type=['cif', 'txt'],
            help="Upload TAB-separated CIF catalogue files",
            key="cif_uploader"
        )

        if cif_file is not None:
            cif_temp_path = f"./temp_{cif_file.name}"
            with open(cif_temp_path, "wb") as f:
                f.write(cif_file.getbuffer())

            if st.button("Import Catalogue CIF"):
                with st.spinner("Importing catalogue..."):
                    result = st.session_state.agent.import_catalogue_from_file(cif_temp_path)
                    if result.startswith("Successfully"):
                        st.success(result)
                    else:
                        st.error(result)
                    st.session_state.chat_history.append(HumanMessage(content=f"Imported catalogue CIF: {cif_file.name}"))
                    st.session_state.chat_history.append(AIMessage(content=result))

                if os.path.exists(cif_temp_path):
                    os.remove(cif_temp_path)

        st.markdown("---")

        if st.button("View All Contracts"):
            contracts = st.session_state.agent.db_interactions.get_all_contracts()
            if contracts:
                st.write("**Contracts in Database:**")
                for i, contract in enumerate(contracts, 1):
                    st.write(f"{i}. {contract}")
            else:
                st.info("No contracts in database")

        if st.button("Clear All Contracts", type="secondary"):
            if st.session_state.agent.db_interactions.clear_database():
                st.success("Database cleared successfully")
                st.session_state.chat_history = []
            else:
                st.error("Failed to clear database")

    # ── Supplier — Open RFQs panel ───────────────────────────────────────────
    elif persona == "Supplier":
        st.subheader("🏢 Supplier Portal")

        # Supplier name input (persisted across reruns)
        supplier_name_input = st.text_input(
            "Your Company Name",
            value=st.session_state.supplier_name_input,
            placeholder="e.g. Instyle Office Products",
            key="sidebar_supplier_name",
        )
        st.session_state.supplier_name_input = supplier_name_input

        st.markdown("---")
        st.subheader("📋 Open RFQs")

        if st.button("🔄 Refresh Open RFQs", use_container_width=True):
            with st.spinner("Loading open RFQs..."):
                open_rfqs = st.session_state.agent.db_interactions.get_open_rfqs()
                st.session_state["open_rfqs_cache"] = open_rfqs

        open_rfqs = st.session_state.get("open_rfqs_cache", None)
        if open_rfqs is None:
            # Auto-load on first visit
            open_rfqs = st.session_state.agent.db_interactions.get_open_rfqs()
            st.session_state["open_rfqs_cache"] = open_rfqs

        if not open_rfqs:
            st.info("No open RFQs at the moment.")
        else:
            for rfq in open_rfqs:
                deadline = rfq["submission_deadline"]
                est = (
                    f"AUD {rfq['estimated_value']:,.2f}"
                    if rfq["estimated_value"] is not None
                    else "N/A"
                )
                with st.expander(f"**{rfq['rfq_number']}** — {rfq['title']}"):
                    st.markdown(
                        f"**Status:** {rfq['status']}  \n"
                        f"**Deadline:** {deadline}  \n"
                        f"**Est. Value:** {est}"
                    )
                    if rfq["description"]:
                        st.markdown(f"**Description:** {rfq['description']}")

                    if rfq["lines"]:
                        st.markdown("**Line Items:**")
                        for ln in rfq["lines"]:
                            ep = (
                                f"AUD {ln['estimated_unit_price']:.2f}"
                                if ln["estimated_unit_price"] is not None
                                else "N/A"
                            )
                            st.markdown(
                                f"- Line {ln['line_number']}: {ln['description']} "
                                f"— {ln['quantity_required']} {ln['unit_of_measure']} @ {ep}"
                            )

                    st.markdown("---")
                    st.markdown("**Submit a Quote for this RFQ**")
                    with st.form(f"quote_form_{rfq['rfq_id']}"):
                        q_supplier_name = st.text_input(
                            "Your Company Name",
                            value=st.session_state.supplier_name_input,
                            placeholder="e.g. Instyle Office Products",
                            key=f"q_sname_{rfq['rfq_id']}",
                        )
                        q_total = st.number_input(
                            "Total Quoted Value (AUD excl. tax)",
                            min_value=0.0,
                            value=0.0,
                            step=100.0,
                            format="%.2f",
                            key=f"q_total_{rfq['rfq_id']}",
                        )
                        q_validity = st.number_input(
                            "Quote Validity (days)",
                            min_value=1,
                            value=30,
                            key=f"q_validity_{rfq['rfq_id']}",
                        )
                        q_lead = st.number_input(
                            "Delivery Lead Time (days)",
                            min_value=0,
                            value=14,
                            key=f"q_lead_{rfq['rfq_id']}",
                        )
                        q_payment = st.number_input(
                            "Payment Terms (days)",
                            min_value=0,
                            value=30,
                            key=f"q_payment_{rfq['rfq_id']}",
                        )
                        q_notes = st.text_area(
                            "Notes (optional)",
                            key=f"q_notes_{rfq['rfq_id']}",
                        )
                        quote_submitted = st.form_submit_button(
                            "✅ Submit Quote", use_container_width=True
                        )

                    if quote_submitted:
                        if not q_supplier_name.strip():
                            st.error("Please enter your company name.")
                        elif q_total <= 0:
                            st.error("Total Quoted Value must be greater than 0.")
                        else:
                            # Resolve supplier name → ID
                            matches = st.session_state.agent.db_interactions.lookup_supplier_by_name(
                                q_supplier_name.strip()
                            )
                            if not matches:
                                st.error(
                                    f"No supplier found matching '{q_supplier_name}'. "
                                    "Check the name and try again."
                                )
                            elif len(matches) > 1:
                                name_list = ", ".join(m["supplier_name"] for m in matches)
                                st.error(
                                    f"Multiple suppliers match that name: {name_list}. "
                                    "Please be more specific."
                                )
                            else:
                                resolved_id = matches[0]["supplier_id"]
                                resolved_name = matches[0]["supplier_name"]
                                success, msg = st.session_state.agent.db_interactions.submit_quote(
                                    rfq_id=rfq["rfq_id"],
                                    supplier_id=resolved_id,
                                    total_quoted_value=q_total,
                                    validity_days=int(q_validity),
                                    delivery_lead_days=int(q_lead),
                                    payment_terms_days=int(q_payment),
                                    notes=q_notes.strip(),
                                )
                                if success:
                                    st.success(msg)
                                    st.session_state.supplier_name_input = q_supplier_name.strip()
                                    # Refresh the cache
                                    st.session_state["open_rfqs_cache"] = (
                                        st.session_state.agent.db_interactions.get_open_rfqs()
                                    )
                                    st.session_state.chat_history.append(
                                        HumanMessage(
                                            content=f"Submit quote for {rfq['rfq_number']} as {resolved_name}"
                                        )
                                    )
                                    st.session_state.chat_history.append(
                                        AIMessage(content=f"✅ {msg}")
                                    )
                                else:
                                    st.error(msg)

    # ── Requester — Cart panel ────────────────────────────────────────────────
    else:
        cart = st.session_state.cart
        item_count = sum(i['quantity'] for i in cart)
        st.subheader(f"🛒 Cart ({item_count} item{'s' if item_count != 1 else ''})")

        if not cart:
            st.info("Your cart is empty. Search for catalogue items and ask me to add them — e.g. *'add the Aeron chair to my cart'*.")
        else:
            # Warn if multiple suppliers
            supplier_ids = cart_supplier_ids()
            if len(supplier_ids) > 1:
                st.warning(
                    "⚠️ Items from multiple suppliers are in your cart. "
                    "A Purchase Order can only be for one supplier. "
                    "Please remove items until all items share one supplier."
                )

            for item in cart:
                with st.container():
                    col_info, col_qty, col_remove = st.columns([5, 2, 1])
                    with col_info:
                        st.markdown(
                            f"**{item['description_short']}**  \n"
                            f"<small>{item['supplier_name']} · {item['supplier_part_id']} · "
                            f"{item['currency']} {item['unit_price']:.2f} / {item['unit_of_measure']}</small>",
                            unsafe_allow_html=True,
                        )
                    with col_qty:
                        new_qty = st.number_input(
                            "Qty",
                            min_value=1,
                            value=item['quantity'],
                            key=f"cart_qty_{item['catalog_item_id']}",
                            label_visibility="collapsed",
                        )
                        item['quantity'] = new_qty
                    with col_remove:
                        if st.button("✕", key=f"cart_remove_{item['catalog_item_id']}", help="Remove from cart"):
                            cart_remove(item['catalog_item_id'])
                            st.rerun()

            subtotal = cart_total()
            st.markdown(
                f"**Subtotal (excl. tax):** {cart[0]['currency']} {subtotal:.2f}  \n"
                f"**GST (10%):** {cart[0]['currency']} {subtotal * 0.1:.2f}  \n"
                f"**Total (incl. tax):** {cart[0]['currency']} {subtotal * 1.1:.2f}"
            )

            st.markdown("---")

            if st.button("🗑️ Clear Cart", type="secondary", use_container_width=True):
                st.session_state.cart = []
                st.session_state.cart_po_step = None
                st.rerun()

            # Only allow PO creation when single supplier
            if len(supplier_ids) == 1:
                if st.button("📋 Create Purchase Order from Cart", type="primary", use_container_width=True):
                    st.session_state.cart_po_step = 'collecting_details'
                    st.rerun()

            # ── PO details form ───────────────────────────────────────────────
            if st.session_state.cart_po_step == 'collecting_details':
                st.markdown("#### Purchase Order Details")
                with st.form("cart_po_form"):
                    po_title = st.text_input("PO Title *", placeholder="e.g. Office Supplies Q3")
                    requester_name = st.text_input("Requester Name *", placeholder="e.g. Jane Smith")
                    address_line = st.text_input("Address Line *", placeholder="e.g. 123 George St")
                    city = st.text_input("City *", placeholder="e.g. Sydney")
                    state = st.text_input("State *", placeholder="e.g. NSW")
                    postcode = st.text_input("Post Code *", placeholder="e.g. 2000")
                    submitted = st.form_submit_button("✅ Confirm & Create PO")

                if submitted:
                    missing = [
                        f for f, v in [
                            ("PO Title", po_title),
                            ("Requester Name", requester_name),
                            ("Address Line", address_line),
                            ("City", city),
                            ("State", state),
                            ("Post Code", postcode),
                        ] if not v.strip()
                    ]
                    if missing:
                        st.error(f"Please fill in: {', '.join(missing)}")
                    else:
                        # Build PO data and call create_purchase_order tool
                        from tools.purchase_order_tools import create_purchase_order_tools
                        po_tools = create_purchase_order_tools(
                            st.session_state.agent.db_interactions,
                            st.session_state.agent.llm,
                        )

                        items_payload = [
                            {
                                'description': i['description_short'],
                                'quantity': i['quantity'],
                                'unit_price': i['unit_price'],
                                'supplier_id': i['supplier_id'],
                            }
                            for i in st.session_state.cart
                        ]

                        result = po_tools['create_purchase_order'].invoke({
                            'title': po_title.strip(),
                            'requester': requester_name.strip(),
                            'items': items_payload,
                            'delivery_address': {
                                'address_line': address_line.strip(),
                                'city': city.strip(),
                                'state': state.strip(),
                                'postcode': postcode.strip(),
                            },
                        })

                        st.session_state.chat_history.append(
                            HumanMessage(content=f"Create Purchase Order from cart: {po_title}")
                        )
                        st.session_state.chat_history.append(AIMessage(content=result))

                        # Clear cart and reset step
                        st.session_state.cart = []
                        st.session_state.cart_po_step = None
                        st.success("Purchase Order created! See chat for details.")
                        st.rerun()


# ─── Main Area ─────────────────────────────────────────────────────────────────

st.header(f"💬 Chat - {st.session_state.persona} Persona")

# ── Supplier quick-action banner ───────────────────────────────────────────────
if st.session_state.persona == "Supplier":
    supplier_display = st.session_state.supplier_name_input or "your company"
    st.info(
        f"👋 **Supplier Portal** ({supplier_display}) — You can **view open RFQs** and **submit quotes** here. "
        "Use the sidebar to browse RFQs and fill in the quote form, or chat below — "
        "e.g. *'Show me open RFQs'* or *'I want to submit a quote'*."
    )

# ── Requester search controls ──────────────────────────────────────────────────
if st.session_state.persona == "Requester":
    st.markdown("### 🔍 Search Options")

    # ── Catalogue Search ───────────────────────────────────────────────────────
    col1, col2 = st.columns([4, 1])
    with col1:
        catalogue_query = st.text_input(
            "Catalogue Search",
            placeholder="e.g., desk, OFP-DESK-7215, Instyle Office",
            key="main_catalogue_query",
        )
    with col2:
        st.write("")
        st.write("")
        do_cat_search = st.button("Search", key="catalogue_search_btn", use_container_width=True)

    if do_cat_search and catalogue_query.strip():
        with st.spinner("Searching catalogue..."):
            result_text, raw_items = st.session_state.agent.search_catalogue_items_with_raw(catalogue_query)
            # Mutate in-place so the agent's shared reference stays in sync
            st.session_state.last_catalogue_results.clear()
            st.session_state.last_catalogue_results.extend(raw_items)
            st.session_state.chat_history.append(HumanMessage(content=f"Search catalogue for {catalogue_query}"))
            st.session_state.chat_history.append(AIMessage(content=result_text))
            st.rerun()

    # ── Purchase Order Search ──────────────────────────────────────────────────
    col1, col2 = st.columns([4, 1])
    with col1:
        po_query = st.text_input(
            "Purchase Order Number (optional)",
            placeholder="e.g., PO-2024-000001",
            key="main_po_query",
        )
    with col2:
        st.write("")
        st.write("")
        if st.button("Search", key="po_search_btn", use_container_width=True):
            with st.spinner("Fetching purchase orders..."):
                result = st.session_state.agent.get_purchase_orders_summary(po_query)
                request_text = (
                    f"Show purchase order details for {po_query}"
                    if po_query.strip()
                    else "Show existing purchase orders"
                )
                st.session_state.chat_history.append(HumanMessage(content=request_text))
                st.session_state.chat_history.append(AIMessage(content=result))
                st.rerun()

    # ── RFQ Search ─────────────────────────────────────────────────────────────
    col1, col2 = st.columns([4, 1])
    with col1:
        rfq_query = st.text_input(
            "RFQ Number (optional)",
            placeholder="e.g., RFQ-2024-000001",
            key="main_rfq_query",
        )
    with col2:
        st.write("")
        st.write("")
        if st.button("Search", key="rfq_search_btn", use_container_width=True):
            with st.spinner("Fetching RFQs and quotations..."):
                result = st.session_state.agent.get_rfqs_and_quotations_summary(rfq_query)
                request_text = (
                    f"Show RFQ and quotation details for {rfq_query}"
                    if rfq_query.strip()
                    else "Show existing RFQs and quotations"
                )
                st.session_state.chat_history.append(HumanMessage(content=request_text))
                st.session_state.chat_history.append(AIMessage(content=result))
                st.rerun()

    # ── Contract Item Search ───────────────────────────────────────────────────
    col1, col2 = st.columns([4, 1])
    with col1:
        contract_item_query = st.text_input(
            "Contract Item Search",
            placeholder="e.g., Office chairs, Laptops, etc.",
            key="main_contract_item_query",
        )
    with col2:
        st.write("")
        st.write("")
        if st.button("Search", key="contract_search_btn", use_container_width=True):
            if contract_item_query.strip():
                with st.spinner("Searching contracts..."):
                    result = st.session_state.agent.search_and_extract(
                        contract_item_query, 1, ""
                    )
                    request_text = f"Search contracts for: {contract_item_query}"
                    st.session_state.chat_history.append(HumanMessage(content=request_text))

                    if result["found"]:
                        response_text = (
                            f"✅ Contract Found!\n\n"
                            f"**Contract Source:** {result['contract_source']}\n\n"
                            f"**Extracted Details:**\n{result['extracted_details']}"
                        )
                    else:
                        response_text = f"❌ No relevant contracts found\n\n{result['message']}"

                    st.session_state.chat_history.append(AIMessage(content=response_text))
                    st.rerun()

    st.markdown("---")

# ─── Chat history ───────────────────────────────────────────────────────────────

chat_container = st.container()
with chat_container:
    for message in st.session_state.chat_history:
        if isinstance(message, HumanMessage):
            with st.chat_message("user"):
                st.write(message.content)
        elif isinstance(message, AIMessage):
            with st.chat_message("assistant"):
                st.write(message.content)

# ─── Supplier quote helper ──────────────────────────────────────────────────────

_QUOTE_FIELDS = [
    ("rfq_number",          "What is the **RFQ Number** you want to quote on? (e.g. RFQ-2024-000001, shown in the Open RFQs list)"),
    ("supplier_name",       "What is your **company name** as registered in the system?"),
    ("total_quoted_value",  "What is the **total quoted value** in AUD (excl. tax)?"),
    ("validity_days",       "How many days is the quote **valid** for? (press Enter to accept default: 30)"),
    ("delivery_lead_days",  "What is the estimated **delivery lead time** in days? (default: 14)"),
    ("payment_terms_days",  "What are the **payment terms** in days? (default: 30)"),
    ("notes",               "Any additional **notes or conditions**? (press Enter to skip)"),
]

_QUOTE_DEFAULTS = {
    "validity_days": "30",
    "delivery_lead_days": "14",
    "payment_terms_days": "30",
    "notes": "",
}

_QUOTE_INTENT_KEYWORDS = [
    "submit a quote", "submit quote", "place a quote", "place quote",
    "send a quote", "send quote", "i want to quote", "i'd like to quote",
    "quote for rfq", "quote on rfq", "submit my quote", "raise a quote",
]


def _is_quote_intent(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in _QUOTE_INTENT_KEYWORDS)


def _next_missing_field(draft: dict):
    """Return (field_name, question) for the first field not yet in draft, or None if complete."""
    for field, question in _QUOTE_FIELDS:
        if field not in draft:
            return field, question
    return None


def _handle_supplier_quote_chat(user_input: str) -> str | None:
    """
    Manage conversational quote collection for the Supplier persona.
    Returns an assistant reply string when the flow handles the message,
    or None to let the normal agent handle it.
    """
    draft = st.session_state.supplier_quote_draft

    # ── Start new collection if user signals intent ──────────────────────────
    if draft is None:
        if _is_quote_intent(user_input):
            st.session_state.supplier_quote_draft = {}
            _, question = _QUOTE_FIELDS[0]
            return (
                "Sure! Let me collect the details for your quote.\n\n"
                f"{question}"
            )
        return None  # not a quote flow, let agent handle normally

    # ── User wants to cancel ─────────────────────────────────────────────────
    if user_input.strip().lower() in ("cancel", "abort", "stop", "quit", "exit"):
        st.session_state.supplier_quote_draft = None
        return "Quote submission cancelled. Let me know if you need anything else."

    # ── Store the answer for the current pending field ────────────────────────
    pending = _next_missing_field(draft)
    if pending is None:
        # Shouldn't happen — means all fields are already filled; submit
        pass
    else:
        field, _ = pending
        value = user_input.strip()
        if not value and field in _QUOTE_DEFAULTS:
            value = _QUOTE_DEFAULTS[field]
        draft[field] = value

    # ── Check if all fields are now collected ────────────────────────────────
    next_pending = _next_missing_field(draft)
    if next_pending is not None:
        _, question = next_pending
        return question

    # ── All fields collected — validate and submit ───────────────────────────
    # Resolve RFQ number → rfq_id
    rfq_lookup = st.session_state.agent.db_interactions.lookup_rfq_by_number(draft["rfq_number"])
    if rfq_lookup is None:
        st.session_state.supplier_quote_draft = None
        return (
            f"❌ No RFQ found with number **{draft['rfq_number']}**. "
            "Please check the RFQ number (e.g. RFQ-2024-000001) and try again."
        )
    if rfq_lookup["status"] not in ("PUBLISHED", "DRAFT"):
        st.session_state.supplier_quote_draft = None
        return (
            f"❌ **{rfq_lookup['rfq_number']}** is not open for quotes "
            f"(status: {rfq_lookup['status']})."
        )
    rfq_id = rfq_lookup["rfq_id"]

    try:
        total_quoted_value = float(draft["total_quoted_value"])
    except ValueError:
        st.session_state.supplier_quote_draft = None
        return f"❌ '{draft['total_quoted_value']}' is not a valid amount. Please start over."

    validity_days = int(draft.get("validity_days") or 30)
    delivery_lead_days = int(draft.get("delivery_lead_days") or 14)
    payment_terms_days = int(draft.get("payment_terms_days") or 30)
    notes = draft.get("notes", "")
    supplier_name = draft["supplier_name"]

    # Resolve supplier name
    matches = st.session_state.agent.db_interactions.lookup_supplier_by_name(supplier_name)
    if not matches:
        st.session_state.supplier_quote_draft = None
        return (
            f"❌ No supplier found matching '{supplier_name}'. "
            "Please check the name and try again."
        )
    if len(matches) > 1:
        name_list = "\n".join(f"  - {m['supplier_name']}" for m in matches)
        # Remove supplier_name so user is re-asked
        del draft["supplier_name"]
        return (
            f"Multiple suppliers match '{supplier_name}':\n{name_list}\n\n"
            "Please provide a more specific company name:"
        )

    resolved_id = matches[0]["supplier_id"]
    resolved_name = matches[0]["supplier_name"]

    success, msg = st.session_state.agent.db_interactions.submit_quote(
        rfq_id=rfq_id,
        supplier_id=resolved_id,
        total_quoted_value=total_quoted_value,
        validity_days=validity_days,
        delivery_lead_days=delivery_lead_days,
        payment_terms_days=payment_terms_days,
        notes=notes,
    )

    st.session_state.supplier_quote_draft = None  # reset flow

    if success:
        st.session_state.supplier_name_input = supplier_name
        return (
            f"✅ {msg}\n\n"
            "Your quote has been submitted. You can revise it before the deadline "
            "by submitting another quote for the same RFQ."
        )
    return f"❌ Failed to submit quote for {resolved_name}: {msg}"


# ─── Chat input ─────────────────────────────────────────────────────────────────

user_input = st.chat_input("Type your message here...")

if user_input:
    st.session_state.chat_history.append(HumanMessage(content=user_input))

    with st.chat_message("user"):
        st.write(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            # ── Supplier conversational quote flow ───────────────────────────
            if st.session_state.persona == "Supplier":
                response = _handle_supplier_quote_chat(user_input)
                if response is None:
                    # Not a quote flow — use the supplier-scoped agent (view RFQs + submit quote only)
                    response = st.session_state.agent.process_supplier_message(
                        user_input,
                        st.session_state.chat_history[:-1]
                    )
            else:
                response = st.session_state.agent.process_message(
                    user_input,
                    st.session_state.chat_history[:-1]
                )
            st.write(response)

    st.session_state.chat_history.append(AIMessage(content=response))

    # If the LLM ran a catalogue search through chat, populate last_catalogue_results
    # in-place so the agent's shared reference stays in sync.
    if "Catalogue search results:" in response and st.session_state.persona == "Requester":
        _, raw_items = st.session_state.agent.search_catalogue_items_with_raw(user_input)
        st.session_state.last_catalogue_results.clear()
        st.session_state.last_catalogue_results.extend(raw_items)

    st.rerun()

# ─── Clear chat ─────────────────────────────────────────────────────────────────

if st.button("Clear Chat History"):
    st.session_state.chat_history = []
    st.rerun()

# ─── Footer ─────────────────────────────────────────────────────────────────────

st.markdown("---")
st.markdown(
    """
    <div style='text-align: center'>
        <p>Procurement System V1.0 | Powered by Langchain & OpenAI GPT-OSS | Developed by <i>Nihar Dutta</i> | Assisted by <i>IBM BOB</i></p>
    </div>
    """,
    unsafe_allow_html=True
)

# Made with Bob

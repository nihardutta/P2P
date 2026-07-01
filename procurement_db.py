"""
procurement_db.py
=================
Creates a new SQLite database (procurement.db) with four tables:
  1. suppliers           – Supplier master data
  2. cif_catalog_items   – CIF 3.0 catalog line items
  3. purchase_orders     – Purchase order headers + lines
  4. request_for_quotation – RFQ headers + lines

Run:
    python procurement_db.py

The database file 'procurement.db' is created in the same directory.
"""

import sqlite3
import os
from datetime import datetime

DB_NAME = "procurement.db"


# ─── DDL Statements ────────────────────────────────────────────────────────────

DDL_SUPPLIERS = """
CREATE TABLE IF NOT EXISTS suppliers (
    -- Primary key
    supplier_id         TEXT        NOT NULL PRIMARY KEY,   -- Internal supplier ID (e.g. ISPL-SUP-OF-001)

    -- Organisation details
    supplier_name       TEXT        NOT NULL,               -- Legal entity name
    abn                 TEXT        UNIQUE,                 -- Australian Business Number

    -- Contact details
    primary_contact_name    TEXT,
    primary_contact_email   TEXT,
    primary_contact_phone   TEXT,
    website                 TEXT,

    -- Address
    address_line1       TEXT,
    city                TEXT,
    state               TEXT,
    postcode            TEXT,
    country             TEXT        NOT NULL DEFAULT 'AU',  -- ISO 3166-1 alpha-2

    -- Commercial terms
    payment_terms_days  INTEGER     DEFAULT 30,             -- Net payment days
    currency            TEXT        NOT NULL DEFAULT 'AUD', -- ISO 4217

    -- Audit columns
    created_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    updated_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    created_by          TEXT        NOT NULL DEFAULT 'SYSTEM',
    notes               TEXT
);
"""

DDL_CIF_CATALOG_ITEMS = """
CREATE TABLE IF NOT EXISTS cif_catalog_items (
    -- Primary key
    catalog_item_id         INTEGER     PRIMARY KEY AUTOINCREMENT,

    -- CIF 3.0 mandatory fields
    supplier_id             TEXT        NOT NULL
                                REFERENCES suppliers(supplier_id)
                                ON UPDATE CASCADE ON DELETE RESTRICT,
    supplier_part_id        TEXT        NOT NULL,           -- Vendor's part/SKU number
    manufacturer_part_id    TEXT        NOT NULL,           -- Manufacturer part number
    manufacturer_name       TEXT        NOT NULL,
    unit_price              REAL        NOT NULL CHECK (unit_price >= 0),
    currency                TEXT        NOT NULL DEFAULT 'AUD',
    unit_of_measure         TEXT        NOT NULL,           -- UN UoM code: EA, BX, CT, RL, ST, etc.
    classification          TEXT        NOT NULL,           -- UNSPSC code (8-digit)
    description_short       TEXT        NOT NULL CHECK (length(description_short) <= 80),
    lead_time_days          INTEGER     NOT NULL CHECK (lead_time_days >= 0),
    supplier_url            TEXT        NOT NULL,
    country_of_origin       TEXT        NOT NULL,           -- ISO 3166-1 alpha-2

    -- Extended / optional fields
    description_long        TEXT,
    category_name           TEXT,                           -- Human-readable category label
    brand                   TEXT,
    model_number            TEXT,
    weight_kg               REAL,
    is_hazardous            INTEGER     NOT NULL DEFAULT 0
                                CHECK (is_hazardous IN (0,1)),
    is_active               INTEGER     NOT NULL DEFAULT 1
                                CHECK (is_active IN (0,1)),
    catalog_version         TEXT        NOT NULL DEFAULT '1.0',
    effective_date          TEXT,                           -- YYYY-MM-DD
    expiry_date             TEXT,                           -- YYYY-MM-DD

    -- Audit columns
    created_at              TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    updated_at              TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    created_by              TEXT        NOT NULL DEFAULT 'SYSTEM',

    -- Enforce uniqueness of supplier + part number combination
    UNIQUE (supplier_id, supplier_part_id)
);
"""

DDL_PURCHASE_ORDERS = """
CREATE TABLE IF NOT EXISTS purchase_orders (
    -- ── PO Header ──────────────────────────────────────────────────────────
    po_id               INTEGER     PRIMARY KEY AUTOINCREMENT,
    po_number           TEXT        NOT NULL UNIQUE,        -- e.g. PO-2024-000123
    po_type             TEXT        NOT NULL DEFAULT 'STANDARD'
                            CHECK (po_type IN ('STANDARD','BLANKET','CONTRACT','EMERGENCY')),
    status              TEXT        NOT NULL DEFAULT 'DRAFT'
                            CHECK (status IN ('DRAFT','SUBMITTED','APPROVED','SENT',
                                              'ACKNOWLEDGED','PARTIALLY_RECEIVED',
                                              'FULLY_RECEIVED','INVOICED','CLOSED','CANCELLED')),

    -- Supplier reference
    supplier_id         TEXT        NOT NULL
                            REFERENCES suppliers(supplier_id)
                            ON UPDATE CASCADE ON DELETE RESTRICT,

    -- Contract / RFQ linkage (optional)
    contract_number     TEXT,                               -- Links to a master contract
    rfq_id              INTEGER     REFERENCES request_for_quotation(rfq_id),

    -- Dates
    po_date             TEXT        NOT NULL DEFAULT (date('now','utc')),  -- YYYY-MM-DD
    required_by_date    TEXT,
    delivery_date_actual TEXT,

    -- Delivery
    delivery_address_line1  TEXT,
    delivery_address_line2  TEXT,
    delivery_city           TEXT,
    delivery_state          TEXT,
    delivery_postcode       TEXT,
    delivery_country        TEXT    DEFAULT 'AU',
    delivery_instructions   TEXT,

    -- Financial
    currency            TEXT        NOT NULL DEFAULT 'AUD',
    subtotal_excl_tax   REAL        NOT NULL DEFAULT 0.00 CHECK (subtotal_excl_tax >= 0),
    tax_amount          REAL        NOT NULL DEFAULT 0.00  CHECK (tax_amount >= 0),
    total_incl_tax      REAL        NOT NULL DEFAULT 0.00  CHECK (total_incl_tax >= 0),
    payment_terms_days  INTEGER     DEFAULT 30,

    -- Approval workflow
    requested_by        TEXT        NOT NULL,
    approved_by         TEXT,
    approved_at         TEXT,                               -- ISO 8601 datetime
    rejection_reason    TEXT,

    -- Audit columns
    created_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    updated_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    created_by          TEXT        NOT NULL DEFAULT 'SYSTEM',
    notes               TEXT
);

CREATE TABLE IF NOT EXISTS purchase_order_lines (
    -- ── PO Line ────────────────────────────────────────────────────────────
    po_line_id          INTEGER     PRIMARY KEY AUTOINCREMENT,
    po_id               INTEGER     NOT NULL
                            REFERENCES purchase_orders(po_id)
                            ON UPDATE CASCADE ON DELETE CASCADE,
    line_number         INTEGER     NOT NULL,               -- Sequential line within PO

    -- Item reference (can be catalog or free-text)
    catalog_item_id     INTEGER     REFERENCES cif_catalog_items(catalog_item_id),
    supplier_part_id    TEXT,
    manufacturer_part_id TEXT,
    description         TEXT        NOT NULL,
    category_unspsc     TEXT,                               -- UNSPSC code

    -- Quantity & pricing
    quantity_ordered    REAL        NOT NULL CHECK (quantity_ordered > 0),
    unit_of_measure     TEXT        NOT NULL DEFAULT 'EA',
    unit_price          REAL        NOT NULL CHECK (unit_price >= 0),
    discount_pct        REAL        NOT NULL DEFAULT 0.00
                            CHECK (discount_pct >= 0 AND discount_pct <= 100),
    line_total_excl_tax REAL        NOT NULL DEFAULT 0.00,  -- qty * unit_price * (1 - discount/100)
    tax_rate_pct        REAL        NOT NULL DEFAULT 10.00, -- GST 10% default
    line_tax_amount     REAL        NOT NULL DEFAULT 0.00,

    -- Fulfilment tracking
    quantity_received   REAL        NOT NULL DEFAULT 0.00,
    quantity_invoiced   REAL        NOT NULL DEFAULT 0.00,
    line_status         TEXT        NOT NULL DEFAULT 'OPEN'
                            CHECK (line_status IN ('OPEN','PARTIALLY_RECEIVED',
                                                   'FULLY_RECEIVED','CANCELLED')),
    required_by_date    TEXT,
    lead_time_days      INTEGER,

    -- Audit
    created_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    updated_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    notes               TEXT,

    UNIQUE (po_id, line_number)
);
"""

DDL_RFQ = """
CREATE TABLE IF NOT EXISTS request_for_quotation (
    -- ── RFQ Header ─────────────────────────────────────────────────────────
    rfq_id              INTEGER     PRIMARY KEY AUTOINCREMENT,
    rfq_number          TEXT        NOT NULL UNIQUE,        -- e.g. RFQ-2024-000045
    rfq_type            TEXT        NOT NULL DEFAULT 'OPEN'
                            CHECK (rfq_type IN ('OPEN','CLOSED','SOLE_SOURCE','PANEL')),
    status              TEXT        NOT NULL DEFAULT 'DRAFT'
                            CHECK (status IN ('DRAFT','PUBLISHED','CLOSED','AWARDED',
                                              'CANCELLED','NO_AWARD')),

    -- Sourcing event details
    title               TEXT        NOT NULL,
    description         TEXT,
    category_unspsc     TEXT,                               -- Primary UNSPSC for the event
    business_unit       TEXT,

    -- Dates
    issue_date          TEXT,                               -- YYYY-MM-DD: when sent to suppliers
    submission_deadline TEXT,                               -- YYYY-MM-DD HH:MM (UTC)
    award_date          TEXT,                               -- YYYY-MM-DD: when PO/contract awarded
    contract_start_date TEXT,
    contract_end_date   TEXT,

    -- Estimated / awarded value
    currency            TEXT        NOT NULL DEFAULT 'AUD',
    estimated_value     REAL,                               -- Buyer's internal estimate (excl. tax)
    awarded_value       REAL,                               -- Final awarded amount (excl. tax)

    -- Evaluation criteria (stored as JSON text for flexibility)
    -- e.g. '[{"criterion":"Price","weight":40},{"criterion":"Quality","weight":30}]'
    evaluation_criteria TEXT,

    -- Award outcome
    awarded_supplier_id TEXT        REFERENCES suppliers(supplier_id),
    award_justification TEXT,

    -- Workflow
    created_by          TEXT        NOT NULL DEFAULT 'SYSTEM',
    approved_by         TEXT,
    approved_at         TEXT,

    -- Audit
    created_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    updated_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    notes               TEXT
);

CREATE TABLE IF NOT EXISTS rfq_lines (
    -- ── RFQ Line ───────────────────────────────────────────────────────────
    rfq_line_id         INTEGER     PRIMARY KEY AUTOINCREMENT,
    rfq_id              INTEGER     NOT NULL
                            REFERENCES request_for_quotation(rfq_id)
                            ON UPDATE CASCADE ON DELETE CASCADE,
    line_number         INTEGER     NOT NULL,

    -- Item details
    description         TEXT        NOT NULL,
    category_unspsc     TEXT,
    specification       TEXT,                               -- Technical spec / scope of supply

    -- Quantity requirements
    quantity_required   REAL        NOT NULL CHECK (quantity_required > 0),
    unit_of_measure     TEXT        NOT NULL DEFAULT 'EA',
    required_by_date    TEXT,                               -- YYYY-MM-DD

    -- Estimated budget for line (optional)
    estimated_unit_price REAL,
    estimated_line_total REAL,

    UNIQUE (rfq_id, line_number)
);

CREATE TABLE IF NOT EXISTS rfq_supplier_responses (
    -- ── Supplier Quote Response ────────────────────────────────────────────
    response_id         INTEGER     PRIMARY KEY AUTOINCREMENT,
    rfq_id              INTEGER     NOT NULL
                            REFERENCES request_for_quotation(rfq_id)
                            ON UPDATE CASCADE ON DELETE CASCADE,
    supplier_id         TEXT        NOT NULL
                            REFERENCES suppliers(supplier_id),

    -- Response metadata
    submitted_at        TEXT,                               -- ISO 8601 datetime
    response_status     TEXT        NOT NULL DEFAULT 'INVITED'
                            CHECK (response_status IN ('INVITED','ACKNOWLEDGED',
                                                       'SUBMITTED','WITHDRAWN',
                                                       'DISQUALIFIED')),
    total_quoted_value  REAL,                               -- Total excl. tax
    currency            TEXT        NOT NULL DEFAULT 'AUD',
    validity_days       INTEGER,                            -- Quote validity period
    delivery_lead_days  INTEGER,
    payment_terms_days  INTEGER,

    -- Evaluation scoring
    technical_score     REAL,                               -- 0–100
    commercial_score    REAL,                               -- 0–100
    weighted_score      REAL,                               -- Composite evaluation score
    rank                INTEGER,                            -- 1 = best

    -- Audit
    created_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    updated_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    notes               TEXT,

    UNIQUE (rfq_id, supplier_id)
);
"""
DDL_CONTRACTS = """
CREATE TABLE IF NOT EXISTS contracts_header (
    -- ── Contract Header ────────────────────────────────────────────────────
    contract_id         INTEGER     PRIMARY KEY AUTOINCREMENT,
    contract_number     TEXT        NOT NULL UNIQUE,        -- e.g. SC-2024-001
    supplier_id         TEXT        NOT NULL
                            REFERENCES suppliers(supplier_id)
                            ON UPDATE CASCADE ON DELETE RESTRICT,
    supplier_name       TEXT        NOT NULL,               -- Denormalized for quick access
    validity_start_date TEXT        NOT NULL,               -- YYYY-MM-DD
    validity_end_date   TEXT        NOT NULL,               -- YYYY-MM-DD
    total_contract_value REAL       NOT NULL DEFAULT 0.00 CHECK (total_contract_value >= 0),
    currency            TEXT        NOT NULL DEFAULT 'AUD',
    
    -- Audit columns
    created_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    updated_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    created_by          TEXT        NOT NULL DEFAULT 'SYSTEM',
    notes               TEXT
);

CREATE TABLE IF NOT EXISTS contracts_lines (
    -- ── Contract Line Items ────────────────────────────────────────────────
    contract_line_id    INTEGER     PRIMARY KEY AUTOINCREMENT,
    contract_id         INTEGER     NOT NULL
                            REFERENCES contracts_header(contract_id)
                            ON UPDATE CASCADE ON DELETE CASCADE,
    contract_number     TEXT        NOT NULL,               -- Denormalized for quick access
    line_number         INTEGER     NOT NULL,               -- Sequential line within contract
    
    -- Item details
    item_description    TEXT        NOT NULL,
    unit_price          REAL        NOT NULL CHECK (unit_price >= 0),
    currency            TEXT        NOT NULL DEFAULT 'AUD',
    lead_time_days      INTEGER,
    
    -- Audit
    created_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    updated_at          TEXT        NOT NULL DEFAULT (datetime('now','utc')),
    
    UNIQUE (contract_id, line_number)
);
"""


DDL_INDEXES = """
-- Suppliers


CREATE INDEX IF NOT EXISTS idx_suppliers_country     ON suppliers(country);

-- CIF catalog
CREATE INDEX IF NOT EXISTS idx_catalog_supplier      ON cif_catalog_items(supplier_id);
CREATE INDEX IF NOT EXISTS idx_catalog_unspsc        ON cif_catalog_items(classification);
CREATE INDEX IF NOT EXISTS idx_catalog_active        ON cif_catalog_items(is_active);
CREATE INDEX IF NOT EXISTS idx_catalog_part          ON cif_catalog_items(supplier_part_id);

-- Purchase orders
CREATE INDEX IF NOT EXISTS idx_po_supplier           ON purchase_orders(supplier_id);
CREATE INDEX IF NOT EXISTS idx_po_status             ON purchase_orders(status);
CREATE INDEX IF NOT EXISTS idx_po_date               ON purchase_orders(po_date);
CREATE INDEX IF NOT EXISTS idx_po_contract           ON purchase_orders(contract_number);
CREATE INDEX IF NOT EXISTS idx_po_lines_po           ON purchase_order_lines(po_id);
CREATE INDEX IF NOT EXISTS idx_po_lines_catalog      ON purchase_order_lines(catalog_item_id);

-- RFQ
CREATE INDEX IF NOT EXISTS idx_rfq_status            ON request_for_quotation(status);
CREATE INDEX IF NOT EXISTS idx_rfq_deadline          ON request_for_quotation(submission_deadline);
CREATE INDEX IF NOT EXISTS idx_rfq_awarded_supplier  ON request_for_quotation(awarded_supplier_id);
CREATE INDEX IF NOT EXISTS idx_rfq_lines_rfq         ON rfq_lines(rfq_id);
CREATE INDEX IF NOT EXISTS idx_rfq_responses_rfq     ON rfq_supplier_responses(rfq_id);
CREATE INDEX IF NOT EXISTS idx_rfq_responses_supp    ON rfq_supplier_responses(supplier_id);

-- Contracts
CREATE INDEX IF NOT EXISTS idx_contracts_supplier    ON contracts_header(supplier_id);
CREATE INDEX IF NOT EXISTS idx_contracts_dates       ON contracts_header(validity_start_date, validity_end_date);
CREATE INDEX IF NOT EXISTS idx_contracts_lines_contract ON contracts_lines(contract_id);
CREATE INDEX IF NOT EXISTS idx_contracts_lines_number ON contracts_lines(contract_number);
"""

DDL_VIEWS = """
-- ── View: Active catalog items with supplier name ──────────────────────────
CREATE VIEW IF NOT EXISTS v_active_catalog AS
SELECT
    ci.catalog_item_id,
    ci.supplier_id,
    s.supplier_name,
    ci.supplier_part_id,
    ci.manufacturer_part_id,
    ci.manufacturer_name,
    ci.description_short,
    ci.category_name,
    ci.classification         AS unspsc_code,
    ci.unit_price,
    ci.currency,
    ci.unit_of_measure,
    ci.lead_time_days,
    ci.country_of_origin,
    ci.effective_date,
    ci.expiry_date
FROM cif_catalog_items ci
JOIN suppliers s ON s.supplier_id = ci.supplier_id
WHERE ci.is_active = 1
  AND s.status = 'ACTIVE';

-- ── View: PO summary with supplier name and line count ────────────────────
CREATE VIEW IF NOT EXISTS v_po_summary AS
SELECT
    po.po_id,
    po.po_number,
    po.po_type,
    po.status,
    po.supplier_id,
    s.supplier_name,
    po.po_date,
    po.required_by_date,
    po.currency,
    po.subtotal_excl_tax,
    po.tax_amount,
    po.total_incl_tax,
    po.requested_by,
    po.approved_by,
    COUNT(pol.po_line_id)     AS line_count
FROM purchase_orders po
JOIN suppliers s ON s.supplier_id = po.supplier_id
LEFT JOIN purchase_order_lines pol ON pol.po_id = po.po_id
GROUP BY po.po_id;

-- ── View: RFQ summary with response count ────────────────────────────────
CREATE VIEW IF NOT EXISTS v_rfq_summary AS
SELECT
    r.rfq_id,
    r.rfq_number,
    r.rfq_type,
    r.status,
    r.title,
    r.issue_date,
    r.submission_deadline,
    r.currency,
    r.estimated_value,
    r.awarded_value,
    r.awarded_supplier_id,
    s.supplier_name           AS awarded_supplier_name,
    COUNT(DISTINCT rsr.supplier_id) AS responses_received,
    COUNT(DISTINCT rl.rfq_line_id)  AS line_count
FROM request_for_quotation r
LEFT JOIN suppliers s ON s.supplier_id = r.awarded_supplier_id
LEFT JOIN rfq_supplier_responses rsr ON rsr.rfq_id = r.rfq_id
    AND rsr.response_status = 'SUBMITTED'
LEFT JOIN rfq_lines rl ON rl.rfq_id = r.rfq_id
GROUP BY r.rfq_id;
"""


# ─── Database Builder ─────────────────────────────────────────────────────────

def create_database(db_path: str = DB_NAME) -> None:
    """Create the procurement SQLite database and all schema objects."""

    if os.path.exists(db_path):
        print(f"  [INFO]  Existing database found at '{db_path}' — it will be overwritten.")
        os.remove(db_path)

    print(f"\n  Creating database: {db_path}")
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode = WAL;")   # Write-Ahead Logging for concurrency
    conn.execute("PRAGMA foreign_keys = ON;")    # Enforce referential integrity
    conn.execute("PRAGMA encoding = 'UTF-8';")

    try:
        cursor = conn.cursor()

        steps = [
            ("suppliers table",                   DDL_SUPPLIERS),
            ("cif_catalog_items table",           DDL_CIF_CATALOG_ITEMS),
            ("purchase_orders + lines tables",    DDL_PURCHASE_ORDERS),
            ("request_for_quotation + sub-tables",DDL_RFQ),
            ("contracts_header + lines tables",   DDL_CONTRACTS),
            ("indexes",                            DDL_INDEXES),
            ("views",                              DDL_VIEWS),
        ]

        for label, ddl in steps:
            print(f"  Creating {label}...", end="")
            for statement in ddl.strip().split(";"):
                stmt = statement.strip()
                if stmt:
                    cursor.execute(stmt)
            conn.commit()
            print(" OK")

    except sqlite3.Error as exc:
        conn.rollback()
        conn.close()
        raise RuntimeError(f"Database creation failed: {exc}") from exc

    conn.close()


# ─── Schema Inspector ─────────────────────────────────────────────────────────

def inspect_schema(db_path: str = DB_NAME) -> None:
    """Print a concise summary of every table and its columns."""

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Tables
    cursor.execute("""
        SELECT name, type FROM sqlite_master
        WHERE type IN ('table','view')
        ORDER BY type DESC, name
    """)
    objects = cursor.fetchall()

    print("\n" + "=" * 68)
    print(f"  DATABASE SCHEMA SUMMARY  —  {db_path}")
    print("=" * 68)

    for obj_name, obj_type in objects:
        if obj_name.startswith("sqlite_"):
            continue

        label = "TABLE" if obj_type == "table" else "VIEW "
        print(f"\n  [{label}]  {obj_name}")

        if obj_type == "table":
            cursor.execute(f"PRAGMA table_info('{obj_name}')")
            cols = cursor.fetchall()
            print(f"  {'#':<4} {'Column':<30} {'Type':<16} {'NotNull':<9} {'Default'}")
            print(f"  {'-'*4} {'-'*30} {'-'*16} {'-'*9} {'-'*20}")
            for col in cols:
                cid, name, ctype, notnull, dflt, pk = col
                pk_tag = " PK" if pk else ""
                print(f"  {cid:<4} {name + pk_tag:<30} {ctype:<16} {'YES' if notnull else 'no':<9} {dflt or ''}")

        # Index count for tables
        if obj_type == "table":
            cursor.execute(f"""
                SELECT COUNT(*) FROM sqlite_master
                WHERE type='index' AND tbl_name='{obj_name}'
                  AND name NOT LIKE 'sqlite_%'
            """)
            idx_count = cursor.fetchone()[0]
            print(f"  -> {idx_count} index(es)")

    # Database file size
    size_kb = os.path.getsize(db_path) / 1024
    print(f"\n{'='*68}")
    print(f"  Objects created : {len(objects)}")
    print(f"  Database size   : {size_kb:.1f} KB")
    print(f"  Created at      : {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print("=" * 68 + "\n")

    conn.close()


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    create_database(DB_NAME)
    inspect_schema(DB_NAME)
    print("  Done. Database is ready to use.\n")
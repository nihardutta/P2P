"""
insert_suppliers.py
===================
Inserts supplier records into the suppliers table in procurement.db.

Sources:
  Contracts  (5 vendors):
    ISPL-SUP-CT-001  TechPro Solutions Pty Ltd          (Contract 1 - IT Hardware & Networking)
    ISPL-SUP-CT-002  SafeGuard Supply Co. Pty Ltd        (Contract 2 - Safety & PPE)
    ISPL-SUP-CT-003  AllFleet Automotive Services Pty Ltd(Contract 3 - Fleet Maintenance)
    ISPL-SUP-CT-004  Apex Structural Engineers Pty Ltd   (Contract 4 - Engineering Consultancy)
    ISPL-SUP-CT-005  CoreSystems Integration Pty Ltd     (Contract 5 - ERP Implementation)

  CIF Catalogs  (5 vendors):
    ISPL-SUP-OF-001  Office Furn Pro Pty Ltd             (Catalog 1 - Office Furniture)
    ISPL-SUP-CL-002  Clean Facility Supplies Pty Ltd     (Catalog 2 - Cleaning & Facility)
    ISPL-SUP-TL-003  Industrial Tool Supply Pty Ltd      (Catalog 3 - Power & Hand Tools)
    ISPL-SUP-ST-004  OfficeWorx Supplies Pty Ltd         (Catalog 4 - Stationery)
    ISPL-SUP-EL-005  AES Electrical Pty Ltd              (Catalog 5 - Electrical Components)

Run:
    python insert_suppliers.py
"""

import sqlite3
import os

DB_NAME = "procurement.db"

# ─── Supplier Data ─────────────────────────────────────────────────────────────
# Columns: supplier_id, supplier_name, abn, primary_contact_name,
#          primary_contact_email, primary_contact_phone, website,
#          address_line1, city, state, postcode, country,
#          payment_terms_days, currency, created_by, notes

# SUPPLIERS = [

#     # ── Contract Suppliers ────────────────────────────────────────────────────

#     (
#         "ISPL-SUP-CT-001",
#         "TechPro Solutions Pty Ltd",
#         "61 234 567 890",
#         "James Hartley",
#         "j.hartley@techprosolutions.com.au",
#         "+61 3 9500 1100",
#         "https://www.techprosolutions.com.au",
#         "Level 4, 120 Spencer Street",
#         "Melbourne",
#         "VIC",
#         "3000",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "Contract ISPL-IT-2024-001 — IT Hardware & Networking Equipment Supply",
#     ),
#     (
#         "ISPL-SUP-CT-002",
#         "SafeGuard Supply Co. Pty Ltd",
#         "72 345 678 901",
#         "Priya Nair",
#         "p.nair@safeguardsupply.com.au",
#         "+61 3 8800 2200",
#         "https://www.safeguardsupply.com.au",
#         "Unit 8, 45 Dynon Road",
#         "West Melbourne",
#         "VIC",
#         "3003",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "Contract ISPL-PPE-2024-002 — Industrial Safety Equipment & PPE Supply",
#     ),
#     (
#         "ISPL-SUP-CT-003",
#         "AllFleet Automotive Services Pty Ltd",
#         "83 456 789 012",
#         "Derek Malone",
#         "d.malone@allfleetauto.com.au",
#         "+61 3 9300 3300",
#         "https://www.allfleetauto.com.au",
#         "22 Boundary Road",
#         "Laverton North",
#         "VIC",
#         "3026",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "Contract ISPL-FLT-2024-003 — Fleet Maintenance & Vehicle Parts Supply",
#     ),
#     (
#         "ISPL-SUP-CT-004",
#         "Apex Structural Engineers Pty Ltd",
#         "94 567 890 123",
#         "Sandra Okafor",
#         "s.okafor@apexstructural.com.au",
#         "+61 3 9600 4400",
#         "https://www.apexstructural.com.au",
#         "Suite 12, 350 Collins Street",
#         "Melbourne",
#         "VIC",
#         "3000",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "Contract ISPL-ENG-2024-004 — Civil & Structural Engineering Consultancy Services",
#     ),
#     (
#         "ISPL-SUP-CT-005",
#         "CoreSystems Integration Pty Ltd",
#         "25 678 901 234",
#         "Liam Thornton",
#         "l.thornton@coresystems.com.au",
#         "+61 2 8200 5500",
#         "https://www.coresystems.com.au",
#         "Level 10, 201 Elizabeth Street",
#         "Sydney",
#         "NSW",
#         "2000",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "Contract ISPL-ICT-2024-005 — ERP System Implementation & Integration Services",
#     ),

#     # ── CIF Catalog Suppliers ─────────────────────────────────────────────────

#     (
#         "ISPL-SUP-OF-001",
#         "Office Furn Pro Pty Ltd",
#         "36 789 012 345",
#         "Michelle Tran",
#         "m.tran@officefurnpro.com.au",
#         "+61 3 9700 6600",
#         "https://www.officefurnpro.com.au",
#         "55 Rajah Street",
#         "Port Melbourne",
#         "VIC",
#         "3207",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "CIF Catalog 01 — Office Furniture & Ergonomic Equipment. Supplier ID: ISPL-SUP-OF-001",
#     ),
#     (
#         "ISPL-SUP-CL-002",
#         "Clean Facility Supplies Pty Ltd",
#         "47 890 123 456",
#         "Aaron Walsh",
#         "a.walsh@cleanfacilitysupplies.com.au",
#         "+61 3 9400 7700",
#         "https://www.cleanfacilitysupplies.com.au",
#         "12 Industrial Drive",
#         "Dandenong South",
#         "VIC",
#         "3175",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "CIF Catalog 02 — Cleaning & Facility Consumables. Supplier ID: ISPL-SUP-CL-002",
#     ),
#     (
#         "ISPL-SUP-TL-003",
#         "Industrial Tool Supply Pty Ltd",
#         "58 901 234 567",
#         "Gary Brennan",
#         "g.brennan@industrialtoolsupply.com.au",
#         "+61 3 9200 8800",
#         "https://www.industrialtoolsupply.com.au",
#         "78 Freight Road",
#         "Tullamarine",
#         "VIC",
#         "3043",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "CIF Catalog 03 — Power Tools & Hand Tools. Supplier ID: ISPL-SUP-TL-003",
#     ),
#     (
#         "ISPL-SUP-ST-004",
#         "OfficeWorx Supplies Pty Ltd",
#         "69 012 345 678",
#         "Natalie Kovacs",
#         "n.kovacs@officeworxsupplies.com.au",
#         "+61 3 9800 9900",
#         "https://www.officeworxsupplies.com.au",
#         "3 Commerce Court",
#         "Notting Hill",
#         "VIC",
#         "3168",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "CIF Catalog 04 — Stationery & Office Consumables. Supplier ID: ISPL-SUP-ST-004",
#     ),
#     (
#         "ISPL-SUP-EL-005",
#         "AES Electrical Pty Ltd",
#         "70 123 456 789",
#         "Ben Castillo",
#         "b.castillo@aeselectrical.com.au",
#         "+61 3 9100 1010",
#         "https://www.aeselectrical.com.au",
#         "90 Northgate Drive",
#         "Thomastown",
#         "VIC",
#         "3074",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "CIF Catalog 05 — Electrical Components & Supplies. Supplier ID: ISPL-SUP-EL-005",
#     ),
#     (
#         "ISPL-SUP-OS-006",
#         "ABC Office Supplies Pty Ltd",
#         "81 234 567 891",
#         "Karen Nguyen",
#         "k.nguyen@abcofficesupplies.com.au",
#         "+61 3 9500 1200",
#         "https://www.abcofficesupplies.com.au",
#         "14 Corporate Avenue",
#         "Rowville",
#         "VIC",
#         "3178",
#         "AU",
#         30,
#         "AUD",
#         "SYSTEM",
#         "General office supplies vendor",
#     ),
# ]

SUPPLIERS = [

    # ── Contract Suppliers ────────────────────────────────────────────────────

    (
        "ISPL-SUP-CT-009",
        "ServerTech Dynamics Pty Ltd",
        "61 234 567 899",
        "James Bond",
        "j.bond@servertech.com.au",
        "+61 3 9500 1101",
        "https://www.servertech.com.au",
        "Level 4, 129 Spencer Street",
        "Melbourne",
        "VIC",
        "3000",
        "AU",
        30,
        "AUD",
        "SYSTEM",
        "Contract ISPL-SRV-2025-004 — Server Hardware Supply & Lifecycle Support",
    )
]

INSERT_SQL = """
    INSERT INTO suppliers (
        supplier_id, supplier_name, abn,
        primary_contact_name, primary_contact_email, primary_contact_phone,
        website, address_line1, city, state, postcode, country,
        payment_terms_days, currency, created_by, notes
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

# ─── Insert Logic ──────────────────────────────────────────────────────────────

def insert_suppliers(db_path: str = DB_NAME) -> None:
    if not os.path.exists(db_path):
        print(f"\n  [ERROR]  Database '{db_path}' not found. Run procurement_db.py first.")
        return

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()

    inserted = 0
    skipped  = 0
    errors   = 0

    print(f"\n  Inserting suppliers into '{db_path}'...")
    print(f"  {'Supplier ID':<22} {'Supplier Name':<42} {'Result'}")
    print(f"  {'-'*22} {'-'*42} {'-'*12}")

    for record in SUPPLIERS:
        supplier_id   = record[0]
        supplier_name = record[1]
        try:
            cursor.execute(INSERT_SQL, record)
            inserted += 1
            print(f"  {supplier_id:<22} {supplier_name:<42} inserted")
        except sqlite3.IntegrityError:
            skipped += 1
            print(f"  {supplier_id:<22} {supplier_name:<42} skipped (already exists)")
        except sqlite3.Error as exc:
            errors += 1
            print(f"  {supplier_id:<22} {supplier_name:<42} ERROR: {exc}")

    conn.commit()
    conn.close()

    print(f"\n  {'─'*78}")
    print(f"  Total suppliers processed : {len(SUPPLIERS)}")
    print(f"  Inserted                  : {inserted}")
    print(f"  Skipped (duplicates)      : {skipped}")
    print(f"  Errors                    : {errors}")
    print()


if __name__ == "__main__":
    insert_suppliers(DB_NAME)
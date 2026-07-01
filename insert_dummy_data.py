"""
insert_dummy_data.py
====================
Inserts dummy records into:
  - purchase_orders        (10 records with lines)
  - purchase_order_lines   (2-3 lines per PO)
  - request_for_quotation  (10 records with lines)
  - rfq_lines              (2-3 lines per RFQ)
  - rfq_supplier_responses (10 records, one per RFQ)

All supplier_id values reference existing records in the suppliers table.

Run:
    python insert_dummy_data.py
"""

import sqlite3
import os

DB_NAME = "procurement.db"

# ─── Purchase Order Headers ────────────────────────────────────────────────────
# Columns: po_number, po_type, status, supplier_id, contract_number,
#          po_date, required_by_date, delivery_address_line1, delivery_city,
#          delivery_state, delivery_postcode, delivery_country,
#          currency, subtotal_excl_tax, tax_amount, total_incl_tax,
#          payment_terms_days, requested_by, approved_by, approved_at, notes

PURCHASE_ORDERS = [
    (
        "PO-2024-000001", "STANDARD", "APPROVED",
        "ISPL-SUP-CT-001", "ISPL-IT-2024-001",
        "2024-07-15", "2024-07-30",
        "10 Innovation Drive", "Altona North", "VIC", "3025", "AU",
        "AUD", 23450.00, 2345.00, 25795.00,
        30, "Emily Chen", "Marcus Webb", "2024-07-16 09:30:00",
        "Q1 network refresh — switches and routers for Altona North site",
    ),
    (
        "PO-2024-000002", "STANDARD", "FULLY_RECEIVED",
        "ISPL-SUP-CT-002", "ISPL-PPE-2024-002",
        "2024-07-22", "2024-07-29",
        "10 Innovation Drive", "Altona North", "VIC", "3025", "AU",
        "AUD", 4860.00, 486.00, 5346.00,
        30, "Daniel Park", "Marcus Webb", "2024-07-23 11:00:00",
        "PPE replenishment for Q3 site induction cohort",
    ),
    (
        "PO-2024-000003", "STANDARD", "SENT",
        "ISPL-SUP-CT-003", "ISPL-FLT-2024-003",
        "2024-08-05", "2024-08-12",
        "22 Boundary Road", "Laverton North", "VIC", "3026", "AU",
        "AUD", 7820.00, 782.00, 8602.00,
        30, "Sophie Lam", "Marcus Webb", "2024-08-06 08:45:00",
        "Scheduled service run — 14 light vehicles plus 4 tyre replacements",
    ),
    (
        "PO-2024-000004", "CONTRACT", "PARTIALLY_RECEIVED",
        "ISPL-SUP-CT-004", "ISPL-ENG-2024-004",
        "2024-09-02", "2024-11-15",
        "10 Innovation Drive", "Altona North", "VIC", "3025", "AU",
        "AUD", 45000.00, 4500.00, 49500.00,
        30, "Emily Chen", "Sarah Obi", "2024-09-03 14:00:00",
        "Milestone 1 payment — Project Initiation & Site Investigation",
    ),
    (
        "PO-2024-000005", "CONTRACT", "APPROVED",
        "ISPL-SUP-CT-005", "ISPL-ICT-2024-005",
        "2024-10-07", "2024-11-01",
        "Level 2, 88 Corporate Blvd", "Bayswater", "VIC", "3153", "AU",
        "AUD", 60000.00, 6000.00, 66000.00,
        30, "Daniel Park", "Sarah Obi", "2024-10-08 10:15:00",
        "Milestone 1 payment — ERP Project Kick-Off & Discovery",
    ),
    (
        "PO-2024-000006", "STANDARD", "INVOICED",
        "ISPL-SUP-OF-001", None,
        "2024-08-19", "2024-08-30",
        "Level 2, 88 Corporate Blvd", "Bayswater", "VIC", "3153", "AU",
        "AUD", 6730.00, 673.00, 7403.00,
        30, "Sophie Lam", "Marcus Webb", "2024-08-20 09:00:00",
        "New workstations for Bayswater office expansion — 5 desks and chairs",
    ),
    (
        "PO-2024-000007", "STANDARD", "CLOSED",
        "ISPL-SUP-CL-002", None,
        "2024-09-10", "2024-09-17",
        "10 Innovation Drive", "Altona North", "VIC", "3025", "AU",
        "AUD", 1240.00, 124.00, 1364.00,
        30, "Emily Chen", "Marcus Webb", "2024-09-11 08:30:00",
        "Monthly cleaning consumables replenishment — site stores",
    ),
    (
        "PO-2024-000008", "EMERGENCY", "FULLY_RECEIVED",
        "ISPL-SUP-TL-003", None,
        "2024-09-25", "2024-09-26",
        "10 Innovation Drive", "Altona North", "VIC", "3025", "AU",
        "AUD", 2890.00, 289.00, 3179.00,
        30, "Daniel Park", "Marcus Webb", "2024-09-25 13:00:00",
        "Emergency tool replacement after site theft — urgent site requirement",
    ),
    (
        "PO-2024-000009", "STANDARD", "DRAFT",
        "ISPL-SUP-ST-004", None,
        "2024-10-14", "2024-10-21",
        "Level 2, 88 Corporate Blvd", "Bayswater", "VIC", "3153", "AU",
        "AUD", 890.00, 89.00, 979.00,
        30, "Sophie Lam", None, None,
        "Quarterly stationery order — Bayswater and Altona North offices",
    ),
    (
        "PO-2024-000010", "STANDARD", "APPROVED",
        "ISPL-SUP-OS-006", None,
        "2024-10-28", "2024-11-04",
        "Level 2, 88 Corporate Blvd", "Bayswater", "VIC", "3153", "AU",
        "AUD", 1540.00, 154.00, 1694.00,
        30, "Emily Chen", "Marcus Webb", "2024-10-29 10:45:00",
        "Office supplies restock — printer paper, toner cartridges and accessories",
    ),
]

# ─── Purchase Order Lines ──────────────────────────────────────────────────────
# Columns: po_number (used to resolve po_id), line_number, supplier_part_id,
#          manufacturer_part_id, description, category_unspsc,
#          quantity_ordered, unit_of_measure, unit_price, discount_pct,
#          line_total_excl_tax, tax_rate_pct, line_tax_amount,
#          quantity_received, quantity_invoiced, line_status, lead_time_days

PO_LINES = [
    # PO-2024-000001 — IT Hardware
    ("PO-2024-000001", 1, "ITS-SW-C9300-48P", "C9300-48P-A",  "Cisco Catalyst 9300 48-Port PoE+ Switch",        "43222501", 2,  "EA",  8450.00, 0.0, 16900.00, 10.0, 1690.00, 2, 0, "FULLY_RECEIVED", 10),
    ("PO-2024-000001", 2, "ITS-RT-ISR4331",   "ISR4331/K9",   "Cisco ISR 4331 Integrated Services Router",      "43222501", 1,  "EA",  6200.00, 0.0,  6200.00, 10.0,  620.00, 1, 0, "FULLY_RECEIVED", 10),
    ("PO-2024-000001", 3, "ITS-RACK-42U",     "AR3157",       "APC NetShelter SX 42U Rack Cabinet 600x1070mm",  "39121404", 1,  "EA",  1950.00, 5.0,  1852.50, 10.0,  185.25, 0, 0, "OPEN",            7),

    # PO-2024-000002 — PPE
    ("PO-2024-000002", 1, "CFS-BOOT-2001",    "HW-CB-SZ10",  "Steel Cap Safety Boot Size 10 AS/NZS 2210.3",    "46181501", 20, "PR",   145.00, 0.0,  2900.00, 10.0,  290.00, 20, 20, "FULLY_RECEIVED",  5),
    ("PO-2024-000002", 2, "CFS-VEST-2002",    "HV-D-N-XL",   "Hi-Vis Safety Vest Day/Night XL",                "46181609", 50, "EA",    18.00, 0.0,   900.00, 10.0,   90.00, 50, 50, "FULLY_RECEIVED",  3),
    ("PO-2024-000002", 3, "CFS-HHAT-2003",    "HC-C1-WHT",   "Hard Hat Class 1 White with Chin Strap",         "46181502", 30, "EA",    28.50, 5.0,   812.25, 10.0,   81.23, 30, 30, "FULLY_RECEIVED",  3),

    # PO-2024-000003 — Fleet
    ("PO-2024-000003", 1, "FLT-SVC-LC",       "SVC-OIL-LC",  "Engine Oil Change Service — Light Commercial",    "25101507", 14, "EA",   185.00, 0.0,  2590.00, 10.0,  259.00,  0, 0, "OPEN",            1),
    ("PO-2024-000003", 2, "FLT-TYR-AT16",     "TYR-245-70R16","Tyre Supply & Fit 245/70R16 All Terrain",        "25172801",  8, "EA",   265.00, 0.0,  2120.00, 10.0,  212.00,  0, 0, "OPEN",            2),
    ("PO-2024-000003", 3, "FLT-BRK-LC",       "BRK-PAD-LC",  "Brake Pad Replacement Axle Set — Light Vehicle", "25163200",  6, "EA",   320.00, 5.0,  1824.00, 10.0,  182.40,  0, 0, "OPEN",            1),

    # PO-2024-000004 — Engineering (milestone)
    ("PO-2024-000004", 1, "ENG-MS-001",        "MS-001-INIT", "Milestone 1 — Project Initiation & Site Investigation", "81101504", 1, "EA", 45000.00, 0.0, 45000.00, 10.0, 4500.00, 1, 0, "FULLY_RECEIVED", 0),

    # PO-2024-000005 — ERP (milestone)
    ("PO-2024-000005", 1, "ERP-MS-001",        "MS-KO-001",   "Milestone 1 — Project Kick-Off & Discovery",     "81111506", 1, "EA", 60000.00, 0.0, 60000.00, 10.0, 6000.00, 0, 0, "OPEN", 0),

    # PO-2024-000006 — Office Furniture
    ("PO-2024-000006", 1, "OFP-DESK-7215",    "IST-7215-WHT","Height Adjustable Sit-Stand Desk 1800mm White",   "56101504",  3, "EA",  1349.00, 5.0,  3844.65, 10.0,  384.47,  3, 0, "FULLY_RECEIVED",  7),
    ("PO-2024-000006", 2, "OFP-CHAIR-3302",   "HM-AERON-C",  "Herman Miller Aeron Ergonomic Chair Size C",      "56101504",  2, "EA",  1995.00, 0.0,  3990.00, 10.0,  399.00,  2, 0, "FULLY_RECEIVED", 10),

    # PO-2024-000007 — Cleaning
    ("PO-2024-000007", 1, "CFS-BAGS-4001",    "GW-BIN-240",  "Bin Liner Heavy Duty 240L Black Ctn 100",         "47121701",  2, "CT",    55.00, 0.0,   110.00, 10.0,   11.00,  2, 2, "FULLY_RECEIVED",  2),
    ("PO-2024-000007", 2, "CFS-PAPER-2001",   "KCC-KC-T-36", "Kleenex Toilet Tissue 2-Ply 400Sh Roll Ctn 36",   "14111702",  4, "CT",    68.00, 0.0,   272.00, 10.0,   27.20,  4, 4, "FULLY_RECEIVED",  2),
    ("PO-2024-000007", 3, "CFS-CLEAN-3001",   "JD-CTI-5L",   "Diversey Crew Toilet Bowl Cleaner 5L Conc.",      "47131804",  8, "EA",    38.00, 5.0,   289.20, 10.0,   28.92,  8, 8, "FULLY_RECEIVED",  3),

    # PO-2024-000008 — Tools (emergency)
    ("PO-2024-000008", 1, "ITS-DRILL-1001",   "MKT-DHP486Z", "Makita 18V LXT Brushless Hammer Driver Drill",    "27111704",  3, "EA",   289.00, 0.0,   867.00, 10.0,   86.70,  3, 3, "FULLY_RECEIVED",  3),
    ("PO-2024-000008", 2, "ITS-BAT-4001",     "MKT-BL1860B", "Makita 18V 6.0Ah LXT Li-Ion Battery",             "26111711",  6, "EA",   125.00, 0.0,   750.00, 10.0,   75.00,  6, 6, "FULLY_RECEIVED",  3),
    ("PO-2024-000008", 3, "ITS-SOCKET-6001",  "STA-1-94-010","Stanley 94-Piece Socket Set Metric/Imperial",      "27111902",  2, "ST",   185.00, 5.0,   351.50, 10.0,   35.15,  2, 2, "FULLY_RECEIVED",  3),

    # PO-2024-000009 — Stationery
    ("PO-2024-000009", 1, "OWS-PAPER-1001",   "REX-A4-80-5", "Reflex A4 80gsm Copy Paper White Ctn 5 Reams",    "14111507",  5, "CT",    52.50, 0.0,   262.50, 10.0,   26.25,  0, 0, "OPEN",            2),
    ("PO-2024-000009", 2, "OWS-PEN-2001",     "BIC-CLIC-BU", "BIC Clic Stic Ballpoint Pen Blue Box 50",         "44121703", 10, "BX",     8.50, 0.0,    85.00, 10.0,    8.50,  0, 0, "OPEN",            2),
    ("PO-2024-000009", 3, "OWS-FILE-3001",    "LVR-A4-BLU",  "Lever Arch File A4 70mm Blue Pack 10",            "44122105",  6, "PK",    32.00, 5.0,   182.40, 10.0,   18.24,  0, 0, "OPEN",            2),

    # PO-2024-000010 — ABC Office Supplies
    ("PO-2024-000010", 1, "AOS-PPR-A4",       "ABCOS-A4-80", "A4 Copy Paper 80gsm White 5-Ream Carton",         "14111507",  8, "CT",    50.00, 0.0,   400.00, 10.0,   40.00,  0, 0, "OPEN",            3),
    ("PO-2024-000010", 2, "AOS-TNR-HP05A",    "CE505A",      "HP 05A Black Toner Cartridge CE505A",             "44103105",  5, "EA",   148.00, 5.0,   703.00, 10.0,   70.30,  0, 0, "OPEN",            5),
    ("PO-2024-000010", 3, "AOS-KBDMSE-WL",    "LOGMK295",    "Logitech MK295 Wireless Keyboard & Mouse Combo",  "43211706",  3, "EA",   119.00, 0.0,   357.00, 10.0,   35.70,  0, 0, "OPEN",            5),
]

# ─── RFQ Headers ───────────────────────────────────────────────────────────────
# Columns: rfq_number, rfq_type, status, title, description, category_unspsc,
#          business_unit, issue_date, submission_deadline, award_date,
#          contract_start_date, contract_end_date, currency,
#          estimated_value, awarded_value, evaluation_criteria,
#          awarded_supplier_id, award_justification, created_by, notes

RFQS = [
    (
        "RFQ-2024-000001", "CLOSED", "AWARDED",
        "Supply of IT Hardware & Networking Equipment — 2-Year Panel",
        "Supply of managed switches, routers, servers, UPS and accessories for all sites",
        "43222501", "ICT & Digital",
        "2024-05-01", "2024-05-31 17:00", "2024-06-20",
        "2024-07-01", "2026-06-30",
        "AUD", 320000.00, 310000.00,
        '[{"criterion":"Price","weight":40},{"criterion":"Technical Compliance","weight":35},{"criterion":"Lead Time","weight":15},{"criterion":"Support Terms","weight":10}]',
        "ISPL-SUP-CT-001", "Best overall score — competitive pricing and strongest technical compliance",
        "SYSTEM", "Panel contract for IT hardware refresh program",
    ),
    (
        "RFQ-2024-000002", "CLOSED", "AWARDED",
        "Supply of Industrial Safety Equipment & PPE — Annual Contract",
        "Supply of PPE, safety footwear, hi-vis, respiratory protection and signage",
        "46181501", "Health, Safety & Environment",
        "2024-05-10", "2024-06-07 17:00", "2024-06-25",
        "2024-07-01", "2025-06-30",
        "AUD", 90000.00, 85000.00,
        '[{"criterion":"Price","weight":45},{"criterion":"Standards Compliance","weight":35},{"criterion":"Delivery","weight":20}]',
        "ISPL-SUP-CT-002", "Lowest compliant price with full AS/NZS certification across all items",
        "SYSTEM", "Annual PPE supply contract",
    ),
    (
        "RFQ-2024-000003", "CLOSED", "AWARDED",
        "Fleet Maintenance & Tyre Services — 2-Year Contract",
        "Comprehensive fleet maintenance including scheduled services, tyres, brakes and roadworthy",
        "25101507", "Fleet & Logistics",
        "2024-06-01", "2024-06-28 17:00", "2024-07-15",
        "2024-08-01", "2026-07-31",
        "AUD", 500000.00, 480000.00,
        '[{"criterion":"Price","weight":40},{"criterion":"Response Time","weight":30},{"criterion":"Workshop Coverage","weight":20},{"criterion":"Reporting","weight":10}]',
        "ISPL-SUP-CT-003", "Best price-to-coverage ratio; mobile service units across all project sites",
        "SYSTEM", "Full-fleet maintenance services contract",
    ),
    (
        "RFQ-2024-000004", "CLOSED", "AWARDED",
        "Civil & Structural Engineering Consultancy — Altona North Expansion",
        "Concept through IFC design and construction phase support for industrial facility expansion",
        "81101504", "Capital Projects",
        "2024-06-15", "2024-07-12 17:00", "2024-08-10",
        "2024-09-01", "2026-02-28",
        "AUD", 550000.00, 500000.00,
        '[{"criterion":"Technical Capability","weight":40},{"criterion":"Price","weight":30},{"criterion":"Key Personnel","weight":20},{"criterion":"Programme","weight":10}]',
        "ISPL-SUP-CT-004", "Highest technical score; experienced team with directly relevant industrial projects",
        "SYSTEM", "Structural engineering for Altona North expansion project",
    ),
    (
        "RFQ-2024-000005", "CLOSED", "AWARDED",
        "ERP System Implementation & Integration Services",
        "Full ERP implementation including finance, procurement, operations and analytics modules",
        "81111506", "ICT & Digital",
        "2024-07-01", "2024-08-02 17:00", "2024-09-05",
        "2024-10-01", "2026-02-28",
        "AUD", 650000.00, 600000.00,
        '[{"criterion":"Technical Solution","weight":35},{"criterion":"Price","weight":30},{"criterion":"Implementation Methodology","weight":20},{"criterion":"References","weight":15}]',
        "ISPL-SUP-CT-005", "Most comprehensive solution with proven implementation methodology and local references",
        "SYSTEM", "Enterprise ERP replacement program",
    ),
    (
        "RFQ-2024-000006", "CLOSED", "AWARDED",
        "Office Furniture & Ergonomic Equipment — Bayswater Office Fit-Out",
        "Supply of height-adjustable desks, ergonomic chairs, storage and meeting room furniture",
        "56101504", "Facilities Management",
        "2024-06-01", "2024-06-21 17:00", "2024-07-05",
        "2024-07-15", "2026-07-14",
        "AUD", 75000.00, 68000.00,
        '[{"criterion":"Price","weight":50},{"criterion":"Product Quality","weight":30},{"criterion":"Lead Time","weight":20}]',
        "ISPL-SUP-OF-001", "Competitive pricing on full furniture range with short lead times",
        "SYSTEM", "Bayswater office fit-out furniture panel",
    ),
    (
        "RFQ-2024-000007", "OPEN", "PUBLISHED",
        "Cleaning & Facility Consumables — Annual Standing Offer",
        "Supply of cleaning chemicals, paper products, bin liners, dispensers and janitorial equipment",
        "47131804", "Facilities Management",
        "2024-10-01", "2024-10-25 17:00", None,
        "2024-11-15", "2025-11-14",
        "AUD", 95000.00, None,
        '[{"criterion":"Price","weight":50},{"criterion":"Product Range","weight":25},{"criterion":"Sustainability","weight":15},{"criterion":"Delivery","weight":10}]',
        None, None,
        "SYSTEM", "Annual standing offer for cleaning consumables across all sites",
    ),
    (
        "RFQ-2024-000008", "OPEN", "PUBLISHED",
        "Power Tools & Hand Tools — Trade Store Replenishment",
        "Supply of power tools, hand tools, batteries and accessories for site trade stores",
        "27111704", "Operations & Maintenance",
        "2024-10-07", "2024-11-01 17:00", None,
        "2024-11-15", "2025-11-14",
        "AUD", 120000.00, None,
        '[{"criterion":"Price","weight":45},{"criterion":"Brand/Quality","weight":30},{"criterion":"Warranty","weight":15},{"criterion":"Lead Time","weight":10}]',
        None, None,
        "SYSTEM", "Trade store tool panel for field operations teams",
    ),
    (
        "RFQ-2024-000009", "CLOSED", "NO_AWARD",
        "Electrical Components & MRO Supplies — Site Maintenance Panel",
        "Supply of cables, conduit, switchgear, outlets, lighting and terminal blocks for site maintenance",
        "26121611", "Engineering & Maintenance",
        "2024-07-15", "2024-08-09 17:00", "2024-09-01",
        None, None,
        "AUD", 200000.00, None,
        '[{"criterion":"Price","weight":40},{"criterion":"Stock Availability","weight":35},{"criterion":"Technical Support","weight":25}]',
        None, "No award — all responses exceeded budget threshold; re-scope underway",
        "SYSTEM", "Re-RFQ planned for Q1 2025 with revised specifications",
    ),
    (
        "RFQ-2024-000010", "CLOSED", "AWARDED",
        "Stationery & General Office Consumables — Multi-Site Standing Offer",
        "Supply of paper, pens, folders, labels, toner and general office consumables for all offices",
        "44111500", "Corporate Services",
        "2024-08-01", "2024-08-23 17:00", "2024-09-10",
        "2024-10-01", "2025-09-30",
        "AUD", 80000.00, 72000.00,
        '[{"criterion":"Price","weight":55},{"criterion":"Range & Availability","weight":30},{"criterion":"Ordering Platform","weight":15}]',
        "ISPL-SUP-OS-006", "Most competitive pricing on core lines; online ordering portal available",
        "SYSTEM", "Annual stationery standing offer — all offices",
    ),
]

# ─── RFQ Lines ────────────────────────────────────────────────────────────────
# Columns: rfq_number, line_number, description, category_unspsc,
#          specification, quantity_required, unit_of_measure,
#          required_by_date, estimated_unit_price, estimated_line_total

RFQ_LINES = [
    # RFQ-2024-000001 — IT Hardware
    ("RFQ-2024-000001", 1, "Managed PoE+ Switch 48-Port",           "43222501", "AS/NZS compliant, minimum 48x1G PoE+ ports, managed, rack-mount",  10, "EA", "2024-07-15", 9000.00,  90000.00),
    ("RFQ-2024-000001", 2, "Integrated Services Router",            "43222501", "Dual WAN, VPN, SD-WAN capable, rack-mount 1U",                       4, "EA", "2024-07-15", 7000.00,  28000.00),
    ("RFQ-2024-000001", 3, "Rack Server 2U 64GB RAM",               "43211507", "Minimum 2x Intel Xeon, 64GB RAM, 2x SSD, RAID controller",           6, "EA", "2024-07-15",16000.00,  96000.00),

    # RFQ-2024-000002 — PPE
    ("RFQ-2024-000002", 1, "Steel Cap Safety Boot",                 "46181501", "AS/NZS 2210.3, sizes 7-13, composite toe cap preferred",           200, "PR", "2024-07-01",  150.00,  30000.00),
    ("RFQ-2024-000002", 2, "Hi-Vis Safety Vest Day/Night",          "46181609", "AS/NZS 1906.4 Class D/N, sizes S-3XL",                             500, "EA", "2024-07-01",   20.00,  10000.00),
    ("RFQ-2024-000002", 3, "Full Body Fall Arrest Harness",         "46181504", "AS/NZS 1891.1, adjustable, comfort padding, tool loops",            50,  "EA", "2024-07-01",  200.00,  10000.00),

    # RFQ-2024-000003 — Fleet
    ("RFQ-2024-000003", 1, "Scheduled Service — Light Commercial",  "25101507", "Full log-book service including oil, filter, inspect",             150, "EA", "2024-08-01",  190.00,  28500.00),
    ("RFQ-2024-000003", 2, "Tyre Supply & Fit — 245/70R16 AT",     "25172801", "Commercial-grade all-terrain, balanced & aligned",                  80, "EA", "2024-08-01",  280.00,  22400.00),
    ("RFQ-2024-000003", 3, "Roadworthy Certificate (VicRoads)",     "81141601", "Licenced tester, VicRoads RWC issued same day",                     40, "EA", "2024-08-01",  230.00,   9200.00),

    # RFQ-2024-000004 — Engineering
    ("RFQ-2024-000004", 1, "Site Investigation & Initiation Report","81101504", "Geotechnical brief, site visit report, project plan",                1, "EA", "2024-09-15",  50000.00,  50000.00),
    ("RFQ-2024-000004", 2, "Concept & Preliminary Engineering",     "81101504", "Min 3 design options, structural loads, regulatory review",          1, "EA", "2024-11-15",  90000.00,  90000.00),
    ("RFQ-2024-000004", 3, "IFC Drawing Package & BOQ",             "81101504", "Full IFC set, structural calcs, specifications, BOQ",                1, "EA", "2026-05-30", 140000.00, 140000.00),

    # RFQ-2024-000005 — ERP
    ("RFQ-2024-000005", 1, "ERP Licence & Configuration",          "81111506", "Finance, Procurement, Ops, Analytics modules, 200-user",             1, "EA", "2024-12-31", 250000.00, 250000.00),
    ("RFQ-2024-000005", 2, "Implementation & Integration Services", "81111506", "Full implementation, data migration, integrations",                  1, "EA", "2025-10-31", 300000.00, 300000.00),
    ("RFQ-2024-000005", 3, "Training & Post Go-Live Support",       "81111506", "End-user training (120 staff), hypercare, documentation",            1, "EA", "2025-12-31", 100000.00, 100000.00),

    # RFQ-2024-000006 — Office Furniture
    ("RFQ-2024-000006", 1, "Height Adjustable Sit-Stand Desk 1800mm","56101504","Electric adjustment, white MFC top, steel frame",                   20, "EA", "2024-07-15",  1400.00,  28000.00),
    ("RFQ-2024-000006", 2, "Ergonomic Task Chair — Premium",        "56101504", "Lumbar support, adjustable arms, mesh back, 5-year warranty",       20, "EA", "2024-07-15",  1500.00,  30000.00),

    # RFQ-2024-000007 — Cleaning
    ("RFQ-2024-000007", 1, "Multi-Surface Cleaning Chemical 5L",    "47131806", "Concentrated formula, eco-certified preferred, MSDS required",       50, "EA", "2024-11-15",    45.00,   2250.00),
    ("RFQ-2024-000007", 2, "Toilet Tissue 2-Ply 400 Sheet Ctn 36", "14111702", "Soft 2-ply, individually wrapped, certified FSC",                   60, "CT", "2024-11-15",    70.00,   4200.00),
    ("RFQ-2024-000007", 3, "Heavy Duty Bin Liner 240L Ctn 100",     "47121701", "Minimum 40 micron, UV stabilised black HDPE",                       30, "CT", "2024-11-15",    58.00,   1740.00),

    # RFQ-2024-000008 — Power Tools
    ("RFQ-2024-000008", 1, "18V Brushless Hammer Drill (Skin)",     "27111704", "Min 60Nm torque, 13mm chuck, variable speed, LED light",            20, "EA", "2024-11-15",  300.00,   6000.00),
    ("RFQ-2024-000008", 2, "18V Angle Grinder 125mm (Skin)",        "27111603", "Brushless motor, electronic brake, no-load 10,000 rpm",             15, "EA", "2024-11-15",  360.00,   5400.00),
    ("RFQ-2024-000008", 3, "18V 6.0Ah Li-Ion Battery",              "26111711", "Compatible with leading 18V platform (Makita/Milwaukee)",           40, "EA", "2024-11-15",  130.00,   5200.00),

    # RFQ-2024-000009 — Electrical
    ("RFQ-2024-000009", 1, "TPS Cable 2.5mm 2C+E 100m",            "26121611", "AS/NZS 5000.1 compliant, grey sheath, XLPE insulation",             30, "RL", "2024-09-15",  160.00,   4800.00),
    ("RFQ-2024-000009", 2, "MCB Circuit Breaker 20A 1P Curve C",   "39121004", "IEC 60898-1, DIN rail mount, 6kA breaking capacity",               100, "EA", "2024-09-15",  200.00,  20000.00),
    ("RFQ-2024-000009", 3, "LED Batten 1200mm 36W 4000K",           "39101601", "IP20, >4000lm, 50,000hr life, AS/NZS 61000 compliant",              80, "EA", "2024-09-15",  100.00,   8000.00),

    # RFQ-2024-000010 — Stationery
    ("RFQ-2024-000010", 1, "A4 80gsm Copy Paper — Carton 5 Reams", "14111507", "Acid-free, FSC certified, ream-wrapped",                            80, "CT", "2024-10-01",   55.00,   4400.00),
    ("RFQ-2024-000010", 2, "Ballpoint Pen Assorted Colours Box 50", "44121703", "Retractable, medium point, blue/black/red mix",                     40, "BX", "2024-10-01",    9.00,    360.00),
    ("RFQ-2024-000010", 3, "Lever Arch File A4 70mm — Pack 10",    "44122105", "Assorted colours, metal lever mechanism, spine label holder",        30, "PK", "2024-10-01",   34.00,   1020.00),
]

# ─── RFQ Supplier Responses ───────────────────────────────────────────────────
# Columns: rfq_number, supplier_id, submitted_at, response_status,
#          total_quoted_value, currency, validity_days, delivery_lead_days,
#          payment_terms_days, technical_score, commercial_score,
#          weighted_score, rank, notes

RFQ_RESPONSES = [
    ("RFQ-2024-000001", "ISPL-SUP-CT-001", "2024-05-30 16:45:00", "SUBMITTED", 310000.00, "AUD", 60, 10, 30, 88.0, 85.0, 86.9, 1, "Awarded vendor — highest weighted score across technical and commercial criteria"),
    ("RFQ-2024-000002", "ISPL-SUP-CT-002", "2024-06-06 14:20:00", "SUBMITTED",  85000.00, "AUD", 60,  3, 30, 84.0, 90.0, 86.7, 1, "Awarded vendor — most competitive pricing with full AS/NZS compliance"),
    ("RFQ-2024-000003", "ISPL-SUP-CT-003", "2024-06-27 17:00:00", "SUBMITTED", 480000.00, "AUD", 90,  2, 30, 82.0, 86.0, 83.6, 1, "Awarded vendor — best mobile coverage and price-to-service ratio"),
    ("RFQ-2024-000004", "ISPL-SUP-CT-004", "2024-07-11 15:30:00", "SUBMITTED", 500000.00, "AUD", 60,  0, 30, 92.0, 78.0, 86.8, 1, "Awarded vendor — strongest technical capability and key personnel credentials"),
    ("RFQ-2024-000005", "ISPL-SUP-CT-005", "2024-08-01 16:55:00", "SUBMITTED", 600000.00, "AUD", 90,  0, 30, 89.0, 82.0, 86.2, 1, "Awarded vendor — comprehensive solution with proven local implementation record"),
    ("RFQ-2024-000006", "ISPL-SUP-OF-001", "2024-06-20 12:10:00", "SUBMITTED",  68000.00, "AUD", 30,  7, 30, 78.0, 88.0, 82.0, 1, "Awarded vendor — competitive pricing, short lead times, full range available"),
    ("RFQ-2024-000007", "ISPL-SUP-CL-002", "2024-10-24 16:30:00", "SUBMITTED",  91000.00, "AUD", 60,  2, 30, 80.0, 83.0, 81.2, 1, "Submitted — under evaluation"),
    ("RFQ-2024-000008", "ISPL-SUP-TL-003", "2024-10-31 17:00:00", "SUBMITTED", 115000.00, "AUD", 60,  3, 30, 83.0, 87.0, 84.6, 1, "Submitted — under evaluation"),
    ("RFQ-2024-000009", "ISPL-SUP-EL-005", "2024-08-08 16:50:00", "SUBMITTED", 218000.00, "AUD", 60,  5, 30, 76.0, 62.0, 70.2, 1, "Submitted — exceeded budget; no award decision taken"),
    ("RFQ-2024-000010", "ISPL-SUP-OS-006", "2024-08-22 15:45:00", "SUBMITTED",  72000.00, "AUD", 60,  3, 30, 75.0, 91.0, 81.4, 1, "Awarded vendor — most competitive on core lines with online ordering capability"),
]

# ─── Insert Functions ─────────────────────────────────────────────────────────

def insert_purchase_orders(cursor):
    sql_po = """
        INSERT INTO purchase_orders (
            po_number, po_type, status, supplier_id, contract_number,
            po_date, required_by_date,
            delivery_address_line1, delivery_city, delivery_state,
            delivery_postcode, delivery_country,
            currency, subtotal_excl_tax, tax_amount, total_incl_tax,
            payment_terms_days, requested_by, approved_by, approved_at, notes
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """
    sql_line = """
        INSERT INTO purchase_order_lines (
            po_id, line_number, supplier_part_id, manufacturer_part_id,
            description, category_unspsc,
            quantity_ordered, unit_of_measure, unit_price, discount_pct,
            line_total_excl_tax, tax_rate_pct, line_tax_amount,
            quantity_received, quantity_invoiced, line_status, lead_time_days
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """

    print("\n  Purchase Orders")
    print(f"  {'PO Number':<20} {'Supplier ID':<22} {'Status':<22} {'Total (AUD)':>12}  {'Result'}")
    print(f"  {'-'*20} {'-'*22} {'-'*22} {'-'*12}  {'-'*10}")

    po_count = line_count = 0
    for po in PURCHASE_ORDERS:
        cursor.execute(sql_po, po)
        po_id = cursor.lastrowid
        po_number = po[0]
        lines = [l for l in PO_LINES if l[0] == po_number]
        for l in lines:
            cursor.execute(sql_line, (po_id,) + l[1:])
            line_count += 1
        po_count += 1
        print(f"  {po[0]:<20} {po[3]:<22} {po[2]:<22} {po[15]:>12,.2f}  inserted ({len(lines)} lines)")

    print(f"\n  → {po_count} purchase orders and {line_count} lines inserted")
    return po_count, line_count


def insert_rfqs(cursor):
    sql_rfq = """
        INSERT INTO request_for_quotation (
            rfq_number, rfq_type, status, title, description, category_unspsc,
            business_unit, issue_date, submission_deadline, award_date,
            contract_start_date, contract_end_date, currency,
            estimated_value, awarded_value, evaluation_criteria,
            awarded_supplier_id, award_justification, created_by, notes
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """
    sql_line = """
        INSERT INTO rfq_lines (
            rfq_id, line_number, description, category_unspsc,
            specification, quantity_required, unit_of_measure,
            required_by_date, estimated_unit_price, estimated_line_total
        ) VALUES (?,?,?,?,?,?,?,?,?,?)
    """

    print("\n  Request for Quotation (RFQ)")
    print(f"  {'RFQ Number':<22} {'Status':<12} {'Est. Value (AUD)':>16}  {'Result'}")
    print(f"  {'-'*22} {'-'*12} {'-'*16}  {'-'*10}")

    rfq_count = line_count = 0
    for rfq in RFQS:
        cursor.execute(sql_rfq, rfq)
        rfq_id = cursor.lastrowid
        rfq_number = rfq[0]
        lines = [l for l in RFQ_LINES if l[0] == rfq_number]
        for l in lines:
            cursor.execute(sql_line, (rfq_id,) + l[1:])
            line_count += 1
        rfq_count += 1
        est_val = rfq[13] if rfq[13] else 0
        print(f"  {rfq[0]:<22} {rfq[2]:<12} {est_val:>16,.2f}  inserted ({len(lines)} lines)")

    print(f"\n  → {rfq_count} RFQs and {line_count} lines inserted")
    return rfq_count, line_count


def insert_rfq_responses(cursor):
    sql = """
        INSERT INTO rfq_supplier_responses (
            rfq_id, supplier_id, submitted_at, response_status,
            total_quoted_value, currency, validity_days, delivery_lead_days,
            payment_terms_days, technical_score, commercial_score,
            weighted_score, rank, notes
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """

    print("\n  RFQ Supplier Responses")
    print(f"  {'RFQ Number':<22} {'Supplier ID':<22} {'Quoted Value':>14} {'W.Score':>8}  {'Result'}")
    print(f"  {'-'*22} {'-'*22} {'-'*14} {'-'*8}  {'-'*10}")

    resp_count = 0
    for r in RFQ_RESPONSES:
        rfq_number, supplier_id = r[0], r[1]
        rfq_id = cursor.execute(
            "SELECT rfq_id FROM request_for_quotation WHERE rfq_number = ?", (rfq_number,)
        ).fetchone()[0]
        cursor.execute(sql, (rfq_id,) + r[1:])
        resp_count += 1
        print(f"  {rfq_number:<22} {supplier_id:<22} {r[4]:>14,.2f} {r[11]:>8.1f}  inserted")

    print(f"\n  → {resp_count} supplier responses inserted")
    return resp_count


# ─── Main ─────────────────────────────────────────────────────────────────────

def main(db_path: str = DB_NAME):
    if not os.path.exists(db_path):
        print(f"\n  [ERROR]  Database '{db_path}' not found. Run procurement_db.py first.")
        return

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()

    print(f"\n{'='*72}")
    print(f"  Inserting dummy data into '{db_path}'")
    print(f"{'='*72}")

    try:
        po_count, po_lines   = insert_purchase_orders(cursor)
        rfq_count, rfq_lines = insert_rfqs(cursor)
        resp_count           = insert_rfq_responses(cursor)
        conn.commit()

        print(f"\n{'='*72}")
        print(f"  Summary")
        print(f"  {'─'*68}")
        print(f"  {'purchase_orders':<35} {po_count:>6} records")
        print(f"  {'purchase_order_lines':<35} {po_lines:>6} records")
        print(f"  {'request_for_quotation':<35} {rfq_count:>6} records")
        print(f"  {'rfq_lines':<35} {rfq_lines:>6} records")
        print(f"  {'rfq_supplier_responses':<35} {resp_count:>6} records")
        print(f"  {'─'*68}")
        print(f"  {'TOTAL':<35} {po_count+po_lines+rfq_count+rfq_lines+resp_count:>6} records")
        print(f"{'='*72}\n")

    except sqlite3.Error as e:
        conn.rollback()
        print(f"\n  [ERROR]  {e}")
    finally:
        conn.close()


if __name__ == "__main__":
    main(DB_NAME)
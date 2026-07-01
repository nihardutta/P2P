import os
import sqlite3
from typing import List, Dict, Optional, Any, Tuple
from langchain_community.vectorstores import Chroma
from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class ContractManager:
    """Manages contract storage and retrieval using Chroma vector store."""
    
    def __init__(self, persist_directory: str = "./chroma_db", procurement_db_path: str = "./procurement.db"):
        """Initialize the contract manager with Chroma vector store."""
        self.persist_directory = persist_directory
        self.procurement_db_path = procurement_db_path
        
        # Initialize NVIDIA embeddings
        nvidia_api_key = os.getenv("NVIDIA_API_KEY")
        if not nvidia_api_key:
            raise ValueError("NVIDIA_API_KEY not found in environment variables")
        
        self.embeddings = NVIDIAEmbeddings(
            model="nvidia/nv-embedqa-e5-v5",
            api_key=nvidia_api_key
        )
        
        # Initialize Chroma client
        self.client = chromadb.PersistentClient(path=persist_directory)
        
        # Initialize or load vector store
        self.vectorstore = Chroma(
            client=self.client,
            collection_name="contracts",
            embedding_function=self.embeddings
        )
        
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        )
    
    def add_contract(self, file_path: str, metadata: Optional[Dict] = None) -> bool:
        """
        Add a contract document to the vector store.
        
        Args:
            file_path: Path to the contract file (PDF or TXT)
            metadata: Optional metadata to attach to the document
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Load document based on file type
            if file_path.endswith('.pdf'):
                loader = PyPDFLoader(file_path)
            elif file_path.endswith('.txt'):
                loader = TextLoader(file_path)
            else:
                print(f"Unsupported file type: {file_path}")
                return False
            
            documents = loader.load()
            
            # Add metadata
            if metadata:
                for doc in documents:
                    doc.metadata.update(metadata)
            
            # Add file path to metadata
            for doc in documents:
                doc.metadata['source'] = file_path
            
            # Split documents into chunks
            splits = self.text_splitter.split_documents(documents)
            
            # Classify each chunk as line_item, commercial, or other
            for split in splits:
                split.metadata['chunk_type'] = self._classify_chunk(split.page_content)
            
            # Add to vector store
            self.vectorstore.add_documents(splits)
            
            print(f"Successfully added contract: {file_path}")
            return True
            
        except Exception as e:
            print(f"Error adding contract {file_path}: {str(e)}")
            return False
    
    def _classify_chunk(self, content: str) -> str:
        """
        Classify a contract chunk as 'line_item', 'commercial', or 'other'.
        
        Args:
            content: The text content of the chunk
            
        Returns:
            str: Classification type
        """
        content_lower = content.lower()
        
        # Keywords that indicate line items (product/service descriptions with pricing)
        line_item_keywords = [
            'item code:', 'item details:', 'description:', 'unit of measure:',
            'price:', 'lead time:', 'minimum order', 'unit price',
            'per unit', 'aud per', 'usd per', '$', 'each (ea)'
        ]
        
        # Keywords that indicate commercial terms
        commercial_keywords = [
            'payment terms:', 'delivery terms:', 'warranty:', 'contract validity:',
            'net 30', 'net 60', 'payment', 'delivery', 'shipping',
            'terms and conditions', 'liability', 'indemnity', 'termination',
            'invoice', 'discount', 'free delivery'
        ]
        
        # Count matches for each category
        line_item_score = sum(1 for keyword in line_item_keywords if keyword in content_lower)
        commercial_score = sum(1 for keyword in commercial_keywords if keyword in content_lower)
        
        # Classify based on scores
        if line_item_score >= 2:  # At least 2 line item indicators
            return 'line_item'
        elif commercial_score >= 1:  # At least 1 commercial indicator
            return 'commercial'
        else:
            return 'other'
    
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
        try:
            # Search with a higher k to account for filtering
            results = self.vectorstore.similarity_search(query, k=k*5)
            
            # Filter results to only include line_item or commercial chunks
            filtered_results = [
                doc for doc in results
                if doc.metadata.get('chunk_type') in ['line_item', 'commercial']
            ]
            
            # If we have enough filtered results, return them
            if len(filtered_results) >= k:
                return filtered_results[:k]
            
            # If not enough filtered results, return what we have
            # This ensures we always try to return relevant contract content
            return filtered_results if filtered_results else results[:k]
            
        except Exception as e:
            print(f"Error searching contracts: {str(e)}")
            return []
    
    def get_all_contracts(self) -> List[str]:
        """Get list of all contract sources in the database."""
        try:
            collection = self.client.get_collection("contracts")
            all_docs = collection.get()
            sources = set()
            if all_docs and 'metadatas' in all_docs and all_docs['metadatas']:
                for metadata in all_docs['metadatas']:
                    if metadata and 'source' in metadata:
                        sources.add(metadata['source'])
            return list(sources)
        except Exception as e:
            print(f"Error getting contracts: {str(e)}")
            return []
    
    def clear_database(self) -> bool:
        """Clear all contracts from the database."""
        try:
            self.client.delete_collection("contracts")
            self.vectorstore = Chroma(
                client=self.client,
                collection_name="contracts",
                embedding_function=self.embeddings
            )
            print("Database cleared successfully")
            return True
        except Exception as e:
            print(f"Error clearing database: {str(e)}")
            return False

    def import_cif_file(self, file_path: str) -> Tuple[bool, str]:
        """Parse a TAB-separated CIF file and insert records into cif_catalog_items."""
        if not os.path.exists(file_path):
            return False, f"CIF file not found: {file_path}"

        try:
            with open(file_path, "r", encoding="utf-8") as cif_file:
                raw_lines = [line.rstrip("\n\r") for line in cif_file]
        except Exception as e:
            return False, f"Failed to read CIF file: {str(e)}"

        lines = [line.strip() for line in raw_lines if line.strip()]
        if len(lines) < 5:
            return False, "Invalid CIF file: insufficient content."

        if lines[0] != "CIF_I_V3.0":
            return False, "Invalid CIF file header. Expected CIF_I_V3.0."

        if not lines[1].startswith("FIELDNAMES\t"):
            return False, "Invalid CIF file: FIELDNAMES row is missing."

        if lines[2] != "DATA":
            return False, "Invalid CIF file: DATA marker is missing."

        if lines[-1] != "ENDOFFILE":
            return False, "Invalid CIF file: ENDOFFILE marker is missing."

        headers = lines[1].split("\t")
        data_rows = lines[3:-1]
        if not data_rows:
            return False, "No catalogue items found in CIF file."

        expected_headers = [
            "FIELDNAMES",
            "SUPPLIER_ID",
            "SUPPLIER_PART_ID",
            "MANUFACTURER_PART_ID",
            "MANUFACTURER_NAME",
            "UNIT_PRICE",
            "CURRENCY",
            "UNIT_OF_MEASURE",
            "CLASSIFICATION",
            "DESCRIPTION_SHORT",
            "LEAD_TIME",
            "SUPPLIER_URL",
            "COUNTRY_OF_ORIGIN",
        ]
        if headers != expected_headers:
            return False, "Invalid CIF file columns."

        insert_query = """
        INSERT INTO cif_catalog_items (
            supplier_id,
            supplier_part_id,
            manufacturer_part_id,
            manufacturer_name,
            unit_price,
            currency,
            unit_of_measure,
            classification,
            description_short,
            lead_time_days,
            supplier_url,
            country_of_origin
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(supplier_id, supplier_part_id) DO UPDATE SET
            manufacturer_part_id = excluded.manufacturer_part_id,
            manufacturer_name = excluded.manufacturer_name,
            unit_price = excluded.unit_price,
            currency = excluded.currency,
            unit_of_measure = excluded.unit_of_measure,
            classification = excluded.classification,
            description_short = excluded.description_short,
            lead_time_days = excluded.lead_time_days,
            supplier_url = excluded.supplier_url,
            country_of_origin = excluded.country_of_origin,
            updated_at = datetime('now','utc')
        """

        inserted_count = 0
        try:
            conn = self._get_procurement_connection()
            cursor = conn.cursor()

            for row in data_rows:
                values = row.split("\t")
                if len(values) != len(expected_headers) - 1:
                    conn.rollback()
                    conn.close()
                    return False, f"Invalid CIF data row: {row}"

                cursor.execute(
                    insert_query,
                    (
                        values[0],
                        values[1],
                        values[2],
                        values[3],
                        float(values[4]),
                        values[5],
                        values[6],
                        values[7],
                        values[8],
                        int(values[9]),
                        values[10],
                        values[11],
                    ),
                )
                inserted_count += 1

            conn.commit()
            conn.close()
        except sqlite3.Error as e:
            return False, f"Failed to import CIF data: {str(e)}"
        except ValueError as e:
            return False, f"Invalid numeric value in CIF file: {str(e)}"

        return True, f"Successfully imported {inserted_count} catalogue item(s) from {os.path.basename(file_path)}."

    def search_catalogue_items(self, query: str) -> List[Dict[str, Any]]:
        """Search catalogue items by description, supplier part, manufacturer part, or supplier name."""
        if not os.path.exists(self.procurement_db_path):
            return []

        search_term = f"%{query.strip()}%"
        sql_query = """
        SELECT
            ci.catalog_item_id,
            ci.supplier_id,
            s.supplier_name,
            ci.supplier_part_id,
            ci.manufacturer_part_id,
            ci.manufacturer_name,
            ci.unit_price,
            ci.currency,
            ci.unit_of_measure,
            ci.classification,
            ci.description_short,
            ci.lead_time_days,
            ci.supplier_url,
            ci.country_of_origin
        FROM cif_catalog_items ci
        LEFT JOIN suppliers s
            ON s.supplier_id = ci.supplier_id
        WHERE ci.is_active = 1
          AND (
              ci.description_short LIKE ?
              OR ci.supplier_part_id LIKE ?
              OR ci.manufacturer_part_id LIKE ?
              OR ci.manufacturer_name LIKE ?
              OR s.supplier_name LIKE ?
          )
        ORDER BY ci.description_short
        """
        print(f"Executing catalogue search for: '{search_term}'")
        try:
            conn = self._get_procurement_connection()
            rows = conn.execute(
                sql_query,
                (search_term, search_term, search_term, search_term, search_term),
            ).fetchall()
            conn.close()
        except sqlite3.Error as e:
            print(f"Error searching catalogue items: {str(e)}")
            return []

        return [
            {
                "catalog_item_id": row["catalog_item_id"],
                "supplier_id": row["supplier_id"],
                "supplier_name": row["supplier_name"] or "Unknown Supplier",
                "supplier_part_id": row["supplier_part_id"],
                "manufacturer_part_id": row["manufacturer_part_id"],
                "manufacturer_name": row["manufacturer_name"],
                "unit_price": row["unit_price"],
                "currency": row["currency"],
                "unit_of_measure": row["unit_of_measure"],
                "classification": row["classification"],
                "description_short": row["description_short"],
                "lead_time_days": row["lead_time_days"],
                "supplier_url": row["supplier_url"],
                "country_of_origin": row["country_of_origin"],
            }
            for row in rows
        ]

    def _get_procurement_connection(self) -> sqlite3.Connection:
        """Create a SQLite connection for procurement data access."""
        conn = sqlite3.connect(self.procurement_db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _build_purchase_order_header(self, row: sqlite3.Row) -> Dict[str, Any]:
        """Build a purchase order header dictionary from a query row."""
        return {
            "po_id": row["po_id"],
            "po_number": row["po_number"],
            "po_type": row["po_type"],
            "status": row["status"],
            "supplier_id": row["supplier_id"],
            "supplier_name": row["supplier_name"] or "Unknown Supplier",
            "contract_number": row["contract_number"],
            "rfq_id": row["rfq_id"],
            "po_date": row["po_date"],
            "required_by_date": row["required_by_date"],
            "delivery_date_actual": row["delivery_date_actual"],
            "delivery_address": ", ".join(
                [
                    part for part in [
                        row["delivery_address_line1"],
                        row["delivery_address_line2"],
                        row["delivery_city"],
                        row["delivery_state"],
                        row["delivery_postcode"],
                        row["delivery_country"],
                    ] if part
                ]
            ),
            "delivery_instructions": row["delivery_instructions"],
            "currency": row["currency"],
            "subtotal_excl_tax": row["subtotal_excl_tax"],
            "tax_amount": row["tax_amount"],
            "total_incl_tax": row["total_incl_tax"],
            "payment_terms_days": row["payment_terms_days"],
            "requested_by": row["requested_by"],
            "approved_by": row["approved_by"],
            "approved_at": row["approved_at"],
            "rejection_reason": row["rejection_reason"],
            "notes": row["notes"],
            "lines": [],
        }

    def get_purchase_orders(self, po_number: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetch purchase order headers, or include line details for a specific PO number."""
        if not os.path.exists(self.procurement_db_path):
            return []

        header_query = """
        SELECT
            po.po_id,
            po.po_number,
            po.po_type,
            po.status,
            po.supplier_id,
            s.supplier_name,
            po.contract_number,
            po.rfq_id,
            po.po_date,
            po.required_by_date,
            po.delivery_date_actual,
            po.delivery_address_line1,
            po.delivery_address_line2,
            po.delivery_city,
            po.delivery_state,
            po.delivery_postcode,
            po.delivery_country,
            po.delivery_instructions,
            po.currency,
            po.subtotal_excl_tax,
            po.tax_amount,
            po.total_incl_tax,
            po.payment_terms_days,
            po.requested_by,
            po.approved_by,
            po.approved_at,
            po.rejection_reason,
            po.notes
        FROM purchase_orders po
        LEFT JOIN suppliers s
            ON s.supplier_id = po.supplier_id
        """

        detail_query = """
        SELECT
            po.po_id,
            po.po_number,
            po.po_type,
            po.status,
            po.supplier_id,
            s.supplier_name,
            po.contract_number,
            po.rfq_id,
            po.po_date,
            po.required_by_date,
            po.delivery_date_actual,
            po.delivery_address_line1,
            po.delivery_address_line2,
            po.delivery_city,
            po.delivery_state,
            po.delivery_postcode,
            po.delivery_country,
            po.delivery_instructions,
            po.currency,
            po.subtotal_excl_tax,
            po.tax_amount,
            po.total_incl_tax,
            po.payment_terms_days,
            po.requested_by,
            po.approved_by,
            po.approved_at,
            po.rejection_reason,
            po.notes,
            pol.po_line_id,
            pol.line_number,
            pol.catalog_item_id,
            pol.supplier_part_id AS line_supplier_part_id,
            pol.manufacturer_part_id,
            pol.description AS line_description,
            pol.category_unspsc,
            pol.quantity_ordered,
            pol.unit_of_measure,
            pol.unit_price,
            pol.discount_pct,
            pol.line_total_excl_tax,
            pol.tax_rate_pct,
            pol.line_tax_amount,
            pol.quantity_received,
            pol.quantity_invoiced,
            pol.line_status,
            pol.required_by_date AS line_required_by_date,
            pol.lead_time_days,
            pol.notes AS line_notes
        FROM purchase_orders po
        LEFT JOIN suppliers s
            ON s.supplier_id = po.supplier_id
        LEFT JOIN purchase_order_lines pol
            ON pol.po_id = po.po_id
        """

        try:
            conn = self._get_procurement_connection()
            if po_number:
                rows = conn.execute(
                    detail_query + " WHERE po.po_number = ? ORDER BY pol.line_number",
                    (po_number,),
                ).fetchall()
            else:
                rows = conn.execute(
                    header_query + " ORDER BY po.po_date DESC, po.po_number"
                ).fetchall()
            conn.close()
        except sqlite3.Error as e:
            print(f"Error fetching purchase orders: {str(e)}")
            return []

        purchase_orders: Dict[int, Dict[str, Any]] = {}
        for row in rows:
            po_id = row["po_id"]
            if po_id not in purchase_orders:
                purchase_orders[po_id] = self._build_purchase_order_header(row)

            if po_number and row["po_line_id"] is not None:
                purchase_orders[po_id]["lines"].append(
                    {
                        "po_line_id": row["po_line_id"],
                        "line_number": row["line_number"],
                        "catalog_item_id": row["catalog_item_id"],
                        "supplier_part_id": row["line_supplier_part_id"],
                        "manufacturer_part_id": row["manufacturer_part_id"],
                        "description": row["line_description"],
                        "category_unspsc": row["category_unspsc"],
                        "quantity_ordered": row["quantity_ordered"],
                        "unit_of_measure": row["unit_of_measure"],
                        "unit_price": row["unit_price"],
                        "discount_pct": row["discount_pct"],
                        "line_total_excl_tax": row["line_total_excl_tax"],
                        "tax_rate_pct": row["tax_rate_pct"],
                        "line_tax_amount": row["line_tax_amount"],
                        "quantity_received": row["quantity_received"],
                        "quantity_invoiced": row["quantity_invoiced"],
                        "line_status": row["line_status"],
                        "required_by_date": row["line_required_by_date"],
                        "lead_time_days": row["lead_time_days"],
                        "notes": row["line_notes"],
                    }
                )

        return list(purchase_orders.values())

    def _build_rfq_header(self, row: sqlite3.Row) -> Dict[str, Any]:
        """Build an RFQ header dictionary from a query row."""
        return {
            "rfq_id": row["rfq_id"],
            "rfq_number": row["rfq_number"],
            "rfq_type": row["rfq_type"],
            "status": row["status"],
            "title": row["title"],
            "description": row["description"],
            "category_unspsc": row["category_unspsc"],
            "business_unit": row["business_unit"],
            "issue_date": row["issue_date"],
            "submission_deadline": row["submission_deadline"],
            "award_date": row["award_date"],
            "contract_start_date": row["contract_start_date"],
            "contract_end_date": row["contract_end_date"],
            "currency": row["currency"],
            "estimated_value": row["estimated_value"],
            "awarded_value": row["awarded_value"],
            "evaluation_criteria": row["evaluation_criteria"],
            "awarded_supplier_id": row["awarded_supplier_id"],
            "awarded_supplier_name": row["awarded_supplier_name"] or "Not awarded",
            "award_justification": row["award_justification"],
            "created_by": row["created_by"],
            "approved_by": row["approved_by"],
            "approved_at": row["approved_at"],
            "notes": row["notes"],
            "lines": [],
            "quotations": [],
            "_line_ids": set(),
            "_response_ids": set(),
        }

    def get_rfqs_with_quotations(self, rfq_number: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetch RFQ headers, or include lines and quotations for a specific RFQ number."""
        if not os.path.exists(self.procurement_db_path):
            return []

        header_query = """
        SELECT
            rfq.rfq_id,
            rfq.rfq_number,
            rfq.rfq_type,
            rfq.status,
            rfq.title,
            rfq.description,
            rfq.category_unspsc,
            rfq.business_unit,
            rfq.issue_date,
            rfq.submission_deadline,
            rfq.award_date,
            rfq.contract_start_date,
            rfq.contract_end_date,
            rfq.currency,
            rfq.estimated_value,
            rfq.awarded_value,
            rfq.evaluation_criteria,
            rfq.awarded_supplier_id,
            awarded_supplier.supplier_name AS awarded_supplier_name,
            rfq.award_justification,
            rfq.created_by,
            rfq.approved_by,
            rfq.approved_at,
            rfq.notes
        FROM request_for_quotation rfq
        LEFT JOIN suppliers awarded_supplier
            ON awarded_supplier.supplier_id = rfq.awarded_supplier_id
        """

        detail_query = """
        SELECT
            rfq.rfq_id,
            rfq.rfq_number,
            rfq.rfq_type,
            rfq.status,
            rfq.title,
            rfq.description,
            rfq.category_unspsc,
            rfq.business_unit,
            rfq.issue_date,
            rfq.submission_deadline,
            rfq.award_date,
            rfq.contract_start_date,
            rfq.contract_end_date,
            rfq.currency,
            rfq.estimated_value,
            rfq.awarded_value,
            rfq.evaluation_criteria,
            rfq.awarded_supplier_id,
            awarded_supplier.supplier_name AS awarded_supplier_name,
            rfq.award_justification,
            rfq.created_by,
            rfq.approved_by,
            rfq.approved_at,
            rfq.notes,
            rl.rfq_line_id,
            rl.line_number AS rfq_line_number,
            rl.description AS rfq_line_description,
            rl.category_unspsc AS rfq_line_category_unspsc,
            rl.specification,
            rl.quantity_required,
            rl.unit_of_measure AS rfq_line_unit_of_measure,
            rl.required_by_date AS rfq_line_required_by_date,
            rl.estimated_unit_price,
            rl.estimated_line_total,
            rsr.response_id,
            rsr.supplier_id AS response_supplier_id,
            response_supplier.supplier_name AS response_supplier_name,
            rsr.submitted_at,
            rsr.response_status,
            rsr.total_quoted_value,
            rsr.currency AS response_currency,
            rsr.validity_days,
            rsr.delivery_lead_days,
            rsr.payment_terms_days,
            rsr.technical_score,
            rsr.commercial_score,
            rsr.weighted_score,
            rsr.rank,
            rsr.notes AS response_notes
        FROM request_for_quotation rfq
        LEFT JOIN suppliers awarded_supplier
            ON awarded_supplier.supplier_id = rfq.awarded_supplier_id
        LEFT JOIN rfq_lines rl
            ON rl.rfq_id = rfq.rfq_id
        LEFT JOIN rfq_supplier_responses rsr
            ON rsr.rfq_id = rfq.rfq_id
        LEFT JOIN suppliers response_supplier
            ON response_supplier.supplier_id = rsr.supplier_id
        """

        try:
            conn = self._get_procurement_connection()
            if rfq_number:
                rows = conn.execute(
                    detail_query + " WHERE rfq.rfq_number = ? ORDER BY rl.line_number, rsr.rank, rsr.response_id",
                    (rfq_number,),
                ).fetchall()
            else:
                rows = conn.execute(
                    header_query + " ORDER BY rfq.issue_date DESC, rfq.rfq_number"
                ).fetchall()
            conn.close()
        except sqlite3.Error as e:
            print(f"Error fetching RFQs and quotations: {str(e)}")
            return []

        rfqs: Dict[int, Dict[str, Any]] = {}
        for row in rows:
            rfq_id = row["rfq_id"]
            if rfq_id not in rfqs:
                rfqs[rfq_id] = self._build_rfq_header(row)

            if rfq_number and row["rfq_line_id"] is not None and row["rfq_line_id"] not in rfqs[rfq_id]["_line_ids"]:
                rfqs[rfq_id]["lines"].append(
                    {
                        "rfq_line_id": row["rfq_line_id"],
                        "line_number": row["rfq_line_number"],
                        "description": row["rfq_line_description"],
                        "category_unspsc": row["rfq_line_category_unspsc"],
                        "specification": row["specification"],
                        "quantity_required": row["quantity_required"],
                        "unit_of_measure": row["rfq_line_unit_of_measure"],
                        "required_by_date": row["rfq_line_required_by_date"],
                        "estimated_unit_price": row["estimated_unit_price"],
                        "estimated_line_total": row["estimated_line_total"],
                    }
                )
                rfqs[rfq_id]["_line_ids"].add(row["rfq_line_id"])

            if rfq_number and row["response_id"] is not None and row["response_id"] not in rfqs[rfq_id]["_response_ids"]:
                rfqs[rfq_id]["quotations"].append(
                    {
                        "response_id": row["response_id"],
                        "supplier_id": row["response_supplier_id"],
                        "supplier_name": row["response_supplier_name"] or "Unknown Supplier",
                        "submitted_at": row["submitted_at"],
                        "response_status": row["response_status"],
                        "total_quoted_value": row["total_quoted_value"],
                        "currency": row["response_currency"],
                        "validity_days": row["validity_days"],
                        "delivery_lead_days": row["delivery_lead_days"],
                        "payment_terms_days": row["payment_terms_days"],
                        "technical_score": row["technical_score"],
                        "commercial_score": row["commercial_score"],
                        "weighted_score": row["weighted_score"],
                        "rank": row["rank"],
                        "notes": row["response_notes"],
                    }
                )
                rfqs[rfq_id]["_response_ids"].add(row["response_id"])

        for rfq in rfqs.values():
            rfq.pop("_line_ids", None)
            rfq.pop("_response_ids", None)

        return list(rfqs.values())

# Made with Bob
"""
Contract Management Module
Handles contract storage, retrieval, and searching using Chroma vector store.
"""

import os
import re
import json
import sqlite3
import warnings
from typing import List, Optional, Dict, Tuple, Any

# Suppress image_processing warnings from transformers library (used by ChromaDB)
warnings.filterwarnings("ignore", message=".*image_processing.*")
warnings.filterwarnings("ignore", message=".*Accessing `__path__`.*")

from langchain_chroma import Chroma
from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_nvidia_ai_endpoints import ChatNVIDIA
import chromadb
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def initialize_contract_vectorstore(persist_directory: str = "./chroma_db"):
    """
    Initialize the Chroma vector store for contracts.
    
    Args:
        persist_directory: Directory to persist the vector store
        
    Returns:
        Tuple of (vectorstore, client, embeddings, text_splitter)
    """
    # Initialize NVIDIA embeddings
    nvidia_api_key = os.getenv("NVIDIA_API_KEY")
    if not nvidia_api_key:
        raise ValueError("NVIDIA_API_KEY not found in environment variables")
    
    embeddings = NVIDIAEmbeddings(
        model="nvidia/nv-embedqa-e5-v5",
        api_key=nvidia_api_key
    )
    
    # Initialize Chroma client
    client = chromadb.PersistentClient(path=persist_directory)
    
    # Initialize or load vector store
    vectorstore = Chroma(
        client=client,
        collection_name="contracts",
        embedding_function=embeddings
    )
    
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        length_function=len,
    )
    
    return vectorstore, client, embeddings, text_splitter


def classify_chunk(content: str) -> str:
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


def add_contract(vectorstore, text_splitter, file_path: str, metadata: Optional[Dict] = None) -> bool:
    """
    Add a contract document to the vector store.
    
    Args:
        vectorstore: The Chroma vectorstore instance
        text_splitter: The text splitter instance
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
        splits = text_splitter.split_documents(documents)
        
        # Classify each chunk as line_item, commercial, or other
        for split in splits:
            split.metadata['chunk_type'] = classify_chunk(split.page_content)
        
        # Add to vector store
        vectorstore.add_documents(splits)
        
        print(f"Successfully added contract: {file_path}")
        return True
        
    except Exception as e:
        print(f"Error adding contract {file_path}: {str(e)}")
        return False


def search_contracts(vectorstore, query: str, k: int = 3) -> List[Document]:
    """
    Search for relevant contracts based on query.
    Only returns chunks classified as 'line_item' or 'commercial' or any product or services that has pricing on it.
    
    Args:
        vectorstore: The Chroma vectorstore instance
        query: Search query describing the item/service needed
        k: Number of results to return
        
    Returns:
        List of relevant document chunks filtered to line items or commercial sections or product or services with pricing on it
    """
    try:
        # Search with a higher k to account for filtering
        results = vectorstore.similarity_search(query, k=k*5)
        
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


def search_contracts_full(vectorstore, query: str, k: int = 5) -> List[Document]:
    """
    Unfiltered similarity search over ALL contract chunks (line_item, commercial, and other).

    Used by query_contract_details so that non-pricing clauses such as warranty,
    shelf life, termination, liability, or any 'other'-classified chunk are also
    retrievable.

    Args:
        vectorstore: The Chroma vectorstore instance
        query: The question or search phrase
        k: Number of chunks to return

    Returns:
        List of the k most semantically similar document chunks, regardless of chunk_type
    """
    try:
        return vectorstore.similarity_search(query, k=k)
    except Exception as e:
        print(f"Error in full contract search: {str(e)}")
        return []


def get_all_contracts(client) -> List[str]:
    """
    Get list of all contract sources in the database.
    
    Args:
        client: The Chroma client instance
        
    Returns:
        List of contract source file paths
    """
    try:
        collection = client.get_collection("contracts")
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


def clear_database(client, embeddings, persist_directory: str = "./chroma_db"):
    """
    Clear all contracts from the database.
    
    Args:
        client: The Chroma client instance
        embeddings: The embeddings instance
        persist_directory: Directory where vector store is persisted
        
    Returns:
        Tuple of (success: bool, new_vectorstore)
    """
    try:
        client.delete_collection("contracts")
        vectorstore = Chroma(
            client=client,
            collection_name="contracts",
            embedding_function=embeddings
        )
        print("Database cleared successfully")
        return True, vectorstore
    except Exception as e:
        print(f"Error clearing database: {str(e)}")
        return False, None

def extract_contract_pricing(client, procurement_db_path: str = "./procurement.db", contract_source: Optional[str] = None) -> Tuple[bool, str]:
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
        client: The Chroma client instance
        procurement_db_path: Path to the procurement SQLite database
        contract_source: Optional specific contract source file to extract from
        
    Returns:
        Tuple of (success: bool, message: str)
    """
    try:
        # Get contract content from ChromaDB
        collection = client.get_collection("contracts")
        
        if contract_source:
            # Get specific contract
            results = collection.get(where={"source": contract_source})
        else:
            # Get all contracts
            results = collection.get()
        
        if not results or not results['documents']:
            return False, "No contracts found in ChromaDB"
        
        # Combine all chunks for the contract
        contract_text = "\n\n".join(results['documents'])
        
        # Initialize NVIDIA LLM for extraction
        nvidia_api_key = os.getenv("NVIDIA_API_KEY")
        if not nvidia_api_key:
            return False, "NVIDIA_API_KEY not found in environment variables"
        
        llm = ChatNVIDIA(
            model="meta/llama-3.1-70b-instruct",
            api_key=nvidia_api_key,
            temperature=0.1,
            max_tokens=2000
        )
        
        # Extract header information
        header_prompt = f"""Extract the following contract header information from the contract text below.
Return ONLY a JSON object with these exact fields (no additional text):
{{
    "contract_number": "the contract number",
    "supplier_name": "the supplier or vendor company name",
    "validity_start_date": "start date in YYYY-MM-DD format",
    "validity_end_date": "end date in YYYY-MM-DD format",
    "total_contract_value": "estimated total value as a number (sum of all line items if available, otherwise 0)",
    "currency": "currency code (e.g., AUD, USD)"
}}

Contract text:
{contract_text}

JSON response:"""
        
        header_response = llm.invoke(header_prompt)
        # Handle response content (can be string or list)
        if isinstance(header_response.content, list):
            header_text = str(header_response.content[0]) if header_response.content else ""
        else:
            header_text = str(header_response.content).strip()
        
        # Extract JSON from response (handle cases where LLM adds extra text)
        json_match = re.search(r'\{.*\}', header_text, re.DOTALL)
        if not json_match:
            return False, f"Failed to extract valid JSON from LLM response: {header_text}"
        
        header_data = json.loads(json_match.group())
        
        # Connect to procurement database
        conn = sqlite3.connect(procurement_db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Find supplier_id from supplier name
        supplier_name = header_data['supplier_name']
        cursor.execute(
            "SELECT supplier_id FROM suppliers WHERE supplier_name LIKE ?",
            (f"%{supplier_name}%",)
        )
        supplier_row = cursor.fetchone()
        
        if not supplier_row:
            conn.close()
            return False, f"Supplier '{supplier_name}' not found in database. Please add the supplier first."
        
        supplier_id = supplier_row['supplier_id']
        
        # Insert contract header
        cursor.execute("""
            INSERT INTO contracts_header (
                contract_number, supplier_id, supplier_name,
                validity_start_date, validity_end_date,
                total_contract_value, currency
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            header_data['contract_number'],
            supplier_id,
            supplier_name,
            header_data['validity_start_date'],
            header_data['validity_end_date'],
            float(header_data.get('total_contract_value', 0)),
            header_data.get('currency', 'AUD')
        ))
        
        contract_id = cursor.lastrowid
        
        # Extract line items
        lines_prompt = f"""Extract ALL line item details from the contract text below.
Return ONLY a JSON array where each object has these exact fields (no additional text):
[
    {{
        "item_description": "full item description",
        "unit_price": "price as a number (without currency symbols)",
        "currency": "currency code (e.g., AUD, USD)",
        "lead_time_days": "lead time in days as a number (extract from text like '5-7 business days' -> use 7)"
    }}
]

Contract text:
{contract_text}

JSON array response:"""
        
        lines_response = llm.invoke(lines_prompt)
        # Handle response content (can be string or list)
        if isinstance(lines_response.content, list):
            lines_text = str(lines_response.content[0]) if lines_response.content else ""
        else:
            lines_text = str(lines_response.content).strip()
        
        # Parse JSON array from response
        json_match = re.search(r'\[.*\]', lines_text, re.DOTALL)
        if not json_match:
            conn.rollback()
            conn.close()
            return False, f"Failed to extract valid JSON array from LLM response: {lines_text}"
        
        lines_data = json.loads(json_match.group())
        
        # Insert contract lines
        for idx, line in enumerate(lines_data, start=1):
            # Parse lead time (handle ranges like "5-7" by taking the max)
            lead_time = line.get('lead_time_days', 0)
            if isinstance(lead_time, str):
                # Extract numbers from string
                numbers = re.findall(r'\d+', str(lead_time))
                lead_time = max(map(int, numbers)) if numbers else 0
            
            cursor.execute("""
                INSERT INTO contracts_lines (
                    contract_id, contract_number, line_number,
                    item_description, unit_price, currency, lead_time_days
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                contract_id,
                header_data['contract_number'],
                idx,
                line['item_description'],
                float(line['unit_price']),
                line.get('currency', 'AUD'),
                int(lead_time)
            ))
        
        conn.commit()
        conn.close()
        
        return True, f"Successfully extracted and stored contract {header_data['contract_number']} with {len(lines_data)} line items"
        
    except json.JSONDecodeError as e:
        return False, f"Failed to parse JSON from LLM response: {str(e)}"
    except sqlite3.IntegrityError as e:
        return False, f"Database integrity error (contract may already exist): {str(e)}"
    except Exception as e:
        return False, f"Error extracting contract pricing: {str(e)}"

        print(f"Error clearing database: {str(e)}")
        return False, None

# Made with Bob
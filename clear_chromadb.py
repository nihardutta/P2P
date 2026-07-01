"""
Module to clear all content from ChromaDB vector store.
This is necessary when switching embedding models (e.g., from HuggingFace to NVIDIA).
"""
import os
import shutil
import chromadb
from pathlib import Path


def clear_chromadb(persist_directory: str = "./chroma_db", confirm: bool = True) -> bool:
    """
    Clear all content from ChromaDB by deleting the entire database directory.
    
    Args:
        persist_directory: Path to the ChromaDB persistence directory
        confirm: If True, ask for user confirmation before deletion
        
    Returns:
        bool: True if successful, False otherwise
    """
    db_path = Path(persist_directory)
    
    if not db_path.exists():
        print(f"ChromaDB directory '{persist_directory}' does not exist. Nothing to clear.")
        return True
    
    # Show what will be deleted
    print(f"\nChromaDB Directory: {db_path.absolute()}")
    print(f"Size: {get_directory_size(db_path):.2f} MB")
    
    # Count collections
    try:
        client = chromadb.PersistentClient(path=str(db_path))
        collections = client.list_collections()
        print(f"Collections: {len(collections)}")
        for col in collections:
            print(f"  - {col.name} ({col.count()} documents)")
    except Exception as e:
        print(f"Warning: Could not read collections: {e}")
    
    # Confirm deletion
    if confirm:
        print("\n⚠️  WARNING: This will permanently delete all ChromaDB data!")
        response = input("Are you sure you want to continue? (yes/no): ").strip().lower()
        if response not in ['yes', 'y']:
            print("Operation cancelled.")
            return False
    
    # Delete the directory
    try:
        shutil.rmtree(db_path)
        print(f"\n✓ Successfully deleted ChromaDB directory: {persist_directory}")
        return True
    except Exception as e:
        print(f"\n✗ Error deleting ChromaDB directory: {e}")
        return False


def get_directory_size(path: Path) -> float:
    """Get the total size of a directory in MB."""
    total_size = 0
    try:
        for item in path.rglob('*'):
            if item.is_file():
                total_size += item.stat().st_size
    except Exception:
        pass
    return total_size / (1024 * 1024)  # Convert to MB


def reset_chromadb_with_new_embeddings(persist_directory: str = "./chroma_db") -> bool:
    """
    Clear ChromaDB and verify it's ready for new embeddings.
    
    Args:
        persist_directory: Path to the ChromaDB persistence directory
        
    Returns:
        bool: True if successful, False otherwise
    """
    print("="*80)
    print("ChromaDB Reset for New Embeddings")
    print("="*80)
    
    # Clear existing database
    if not clear_chromadb(persist_directory, confirm=True):
        return False
    
    # Verify it's cleared
    db_path = Path(persist_directory)
    if db_path.exists():
        print(f"\n✗ Error: Directory still exists after deletion")
        return False
    
    print(f"\n✓ ChromaDB has been reset successfully")
    print(f"✓ Ready for new NVIDIA embeddings")
    print(f"\nNext steps:")
    print("1. Re-add your contracts using the application")
    print("2. Contracts will be automatically indexed with NVIDIA embeddings")
    
    return True


if __name__ == "__main__":
    import sys
    
    # Check for command line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] == "--force":
            # Force deletion without confirmation
            success = clear_chromadb(confirm=False)
        elif sys.argv[1] == "--reset":
            # Full reset with verification
            success = reset_chromadb_with_new_embeddings()
        else:
            print("Usage:")
            print("  python clear_chromadb.py           # Clear with confirmation")
            print("  python clear_chromadb.py --force   # Clear without confirmation")
            print("  python clear_chromadb.py --reset   # Full reset with verification")
            sys.exit(1)
    else:
        # Default: clear with confirmation
        success = reset_chromadb_with_new_embeddings()
    
    sys.exit(0 if success else 1)

# Made with Bob

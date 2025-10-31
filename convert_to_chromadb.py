#!/usr/bin/env python3
"""
Convert NumPy embeddings to ChromaDB
Migrates from legacy RAG/embeddings.npy to ChromaDB vector database
"""

import numpy as np
import chromadb
from pathlib import Path
import sys

def main():
    print("=" * 60)
    print("KAIRA RAG Migration: NumPy → ChromaDB")
    print("=" * 60)
    print()
    
    # Check if old embeddings exist
    embeddings_path = Path("RAG/embeddings.npy")
    chunks_path = Path("RAG/chunks.npy")
    
    if not embeddings_path.exists():
        print("❌ ERROR: RAG/embeddings.npy not found!")
        print("\nPlease run 'python embedding_script.py' first to create embeddings.")
        sys.exit(1)
    
    if not chunks_path.exists():
        print("❌ ERROR: RAG/chunks.npy not found!")
        print("\nPlease run 'python embedding_script.py' first to create chunks.")
        sys.exit(1)
    
    print("📂 Loading existing NumPy embeddings...")
    try:
        embeddings = np.load(str(embeddings_path))
        chunks = np.load(str(chunks_path), allow_pickle=True)
        print(f"   ✅ Loaded {len(chunks)} chunks")
        print(f"   ✅ Embedding dimension: {embeddings.shape[1]}")
    except Exception as e:
        print(f"❌ ERROR loading embeddings: {e}")
        sys.exit(1)
    
    print()
    print("🗄️  Creating ChromaDB database...")
    
    # Create ChromaDB directory
    chroma_dir = Path("chroma_db")
    chroma_dir.mkdir(exist_ok=True)
    
    try:
        # Initialize ChromaDB client
        client = chromadb.PersistentClient(path=str(chroma_dir))
        
        # Delete existing collection if it exists
        try:
            client.delete_collection("kaira_knowledge")
            print("   ⚠️  Deleted existing collection")
        except:
            pass
        
        # Create new collection
        collection = client.create_collection(
            name="kaira_knowledge",
            metadata={
                "description": "Thapar University knowledge base for KAIRA",
                "source": "Sat_Robo/documents",
                "embedding_model": "BAAI/bge-small-en-v1.5"
            }
        )
        print("   ✅ Created collection 'kaira_knowledge'")
        
    except Exception as e:
        print(f"❌ ERROR creating ChromaDB: {e}")
        sys.exit(1)
    
    print()
    print("📥 Importing embeddings into ChromaDB...")
    
    try:
        # Convert numpy arrays to lists for ChromaDB
        embeddings_list = embeddings.tolist()
        chunks_list = chunks.tolist() if isinstance(chunks, np.ndarray) else list(chunks)
        
        # Create IDs for each chunk
        ids = [f"chunk_{i}" for i in range(len(chunks_list))]
        
        # Add to ChromaDB in batches (to avoid memory issues)
        batch_size = 100
        total_batches = (len(chunks_list) + batch_size - 1) // batch_size
        
        for i in range(0, len(chunks_list), batch_size):
            batch_end = min(i + batch_size, len(chunks_list))
            batch_num = (i // batch_size) + 1
            
            collection.add(
                documents=chunks_list[i:batch_end],
                embeddings=embeddings_list[i:batch_end],
                ids=ids[i:batch_end]
            )
            
            print(f"   📦 Batch {batch_num}/{total_batches}: Added {batch_end - i} chunks")
        
        print(f"   ✅ Successfully imported {len(chunks_list)} chunks")
        
    except Exception as e:
        print(f"❌ ERROR importing embeddings: {e}")
        sys.exit(1)
    
    print()
    print("🧪 Verifying ChromaDB...")
    
    try:
        # Verify the collection
        final_count = collection.count()
        print(f"   ✅ Collection contains {final_count} documents")
        
        # Test query
        test_results = collection.query(
            query_texts=["Who is the director of Thapar?"],
            n_results=3
        )
        
        if test_results and test_results['documents']:
            print(f"   ✅ Test query successful")
            print(f"   📝 Sample result: {test_results['documents'][0][0][:100]}...")
        else:
            print("   ⚠️  Test query returned no results (this may be normal)")
            
    except Exception as e:
        print(f"⚠️  WARNING: Verification failed: {e}")
        print("   (Database was created but test query failed)")
    
    print()
    print("=" * 60)
    print("✅ MIGRATION COMPLETE!")
    print("=" * 60)
    print()
    print("Summary:")
    print(f"  • Migrated {len(chunks)} documents")
    print(f"  • Database location: {chroma_dir.absolute()}")
    print(f"  • Collection name: kaira_knowledge")
    print()
    print("Next steps:")
    print("  1. Start KAIRA: python kaira_unified.py")
    print("  2. The new system will use ChromaDB automatically")
    print()
    print("Note: Old NumPy files are preserved in RAG/ for backup")
    print()

if __name__ == "__main__":
    main()

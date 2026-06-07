import os
import chromadb
from services.embedder import GeminiEmbeddingFunction

# Resolve persist directory path
persist_dir = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
os.makedirs(persist_dir, exist_ok=True)

# Initialize persistent ChromaDB client
client = chromadb.PersistentClient(path=persist_dir)
gemini_embed_fn = GeminiEmbeddingFunction()

def get_or_create_collection(doc_id: str):
    """
    Retrieves or initializes a ChromaDB collection for the given document identifier.
    Uses cosine distance for similarity matching and our Gemini-powered embedder.
    """
    # ChromaDB collections must be alphanumeric and start with a letter/digit, 
    # and be 3 to 63 chars. Ensure doc_id matches this.
    safe_name = f"doc_{doc_id.replace('-', '_')}"
    return client.get_or_create_collection(
        name=safe_name,
        metadata={"hnsw:space": "cosine"},
        embedding_function=gemini_embed_fn
    )

def add_chunks(doc_id: str, chunks: list):
    """
    Saves chunks to ChromaDB with page metadata.
    """
    collection = get_or_create_collection(doc_id)
    documents = [c["text"] for c in chunks]
    metadatas = [{"page": c["page_number"], "chunk_index": c["chunk_index"]} for c in chunks]
    ids = [f"{doc_id}_chunk_{i}" for i, _ in enumerate(chunks)]
    
    collection.add(
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )

def query_chunks(doc_id: str, question: str, n_results: int = 5):
    """
    Queries ChromaDB to retrieve the top n_results closest text chunks.
    """
    collection = get_or_create_collection(doc_id)
    results = collection.query(
        query_texts=[question],
        n_results=n_results
    )
    return results

def delete_collection(doc_id: str):
    """
    Deletes the vector database collection associated with a document.
    """
    safe_name = f"doc_{doc_id.replace('-', '_')}"
    try:
        client.delete_collection(name=safe_name)
        return True
    except Exception as e:
        print(f"Error deleting collection {safe_name}: {e}")
        return False

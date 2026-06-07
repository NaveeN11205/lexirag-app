import os
import fitz  # PyMuPDF
from dotenv import load_dotenv

# Load env variables
load_dotenv()

from services.pdf_parser import extract_chunks
from db.chroma_store import add_chunks, query_chunks, delete_collection
from services.gemini import query_gemini

def create_dummy_pdf(filename: str):
    """
    Generates a 2-page dummy legal PDF document.
    """
    print(f"Creating dummy PDF: {filename}...")
    doc = fitz.open()
    
    # Page 1: NDA Definition
    page1 = doc.new_page()
    rect1 = fitz.Rect(50, 50, 500, 700)
    page1.insert_textbox(rect1, """MUTUAL NON-DISCLOSURE AGREEMENT
This Agreement is entered into on this 7th day of June 2026.
Section 1: Definition of Confidential Information.
Confidential Information refers to proprietary technical, business, financial, or developmental data disclosed by either party.
Section 2: Term of Agreement.
The term of this Agreement shall be five (5) years from the effective date, after which the obligations of non-disclosure shall expire.""")

    # Page 2: Obligations and Penalties
    page2 = doc.new_page()
    rect2 = fitz.Rect(50, 50, 500, 700)
    page2.insert_textbox(rect2, """Section 3: Obligations of Receiving Party.
The Receiving Party shall hold all Confidential Information in strict confidence and shall not disclose it to any third party.
Section 4: Penalties for Breach.
Any breach of this agreement shall result in immediate termination of joint projects and a penalty of fifty thousand dollars ($50,000) payable within thirty days of notice of breach.""")
    
    doc.save(filename)
    doc.close()
    print("Dummy PDF created successfully.")

def run_tests():
    pdf_filename = "test_contract.pdf"
    doc_id = "test_doc_uuid_123"
    
    # 1. Create the file
    create_dummy_pdf(pdf_filename)
    
    try:
        # 2. Extract chunks
        print("\n--- Testing PDF Text Chunking ---")
        chunks, file_type = extract_chunks(pdf_filename, chunk_size=50, overlap=10)
        print(f"Total chunks extracted: {len(chunks)} (File Type: {file_type})")
        for i, c in enumerate(chunks):
            print(f"Chunk {i+1} (Page {c['page_number']}): {c['text'][:100]}...")
            
        assert len(chunks) > 0, "Chunking returned 0 chunks."

        # 3. Add to ChromaDB
        print("\n--- Testing ChromaDB Insertion ---")
        add_chunks(doc_id, chunks)
        print("Successfully stored chunks in ChromaDB.")

        # 4. Query ChromaDB
        print("\n--- Testing Vector DB Search ---")
        question = "What is the penalty for breach?"
        results = query_chunks(doc_id, question, n_results=2)
        print(f"Retrieve matches for: '{question}'")
        
        # Verify structure
        assert "documents" in results, "Chroma query returned no documents."
        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]
        
        for idx, (doc, meta, dist) in enumerate(zip(documents, metadatas, distances)):
            similarity = 1.0 - dist
            print(f"Result {idx+1} (Page {meta['page']}, Sim: {similarity:.4f}): {doc[:150]}...")
            
        assert len(documents) > 0, "Vector store search retrieved no documents."

        # 5. Gemini Integration
        print("\n--- Testing Gemini LLM Synthesis ---")
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            print("WARNING: GEMINI_API_KEY is not set. Skipping Gemini query test.")
        else:
            # Reconstruct context chunks list
            context_chunks = []
            for doc, meta in zip(documents, metadatas):
                context_chunks.append({
                    "document": doc,
                    "metadata": meta
                })
            
            # Send to LLM
            answer = query_gemini(question, context_chunks)
            print("Gemini response:")
            print("-" * 40)
            print(answer)
            print("-" * 40)
            
            assert len(answer) > 0, "Gemini API returned an empty response."

    finally:
        # Clean up files and vector collection
        print("\n--- Cleaning Up Resources ---")
        if os.path.exists(pdf_filename):
            os.remove(pdf_filename)
            print(f"Removed temporary PDF {pdf_filename}.")
        
        # Clean up database collection
        delete_collection(doc_id)
        print("Deleted database collection.")

if __name__ == "__main__":
    run_tests()
    print("\nAll programmatic tests passed successfully!")

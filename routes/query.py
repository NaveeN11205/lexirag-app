import uuid
from fastapi import APIRouter, HTTPException
from typing import List
from models.schemas import QueryRequest, QueryResponse, SourceItem
from db.chroma_store import query_chunks, get_or_create_collection
from db.db_manager import (
    get_document, get_all_documents,
    create_conversation, add_message, add_message_source
)
from services.bm25 import BM25
from services.gemini import query_gemini

router = APIRouter()

@router.post("/query", response_model=QueryResponse)
async def query_document(request: QueryRequest):
    """
    Query route for LexiRAG 2.0.
    Integrates Hybrid Search, SQLite persistence, and confidence calculations.
    """
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
        
    document_ids = request.document_ids
    
    # If no document_ids provided, query across all indexed documents
    if not document_ids:
        all_docs = get_all_documents()
        document_ids = [d["doc_id"] for d in all_docs]
        
    # Check if we have any indexed files
    if not document_ids:
        return QueryResponse(
            answer="No documents have been indexed yet. Please upload a document to begin.",
            sources=[],
            conversation_id=request.conversation_id or str(uuid.uuid4()),
            confidence_score=0,
            confidence_label="Low Confidence"
        )

    # --- 1. PERSISTENT CONVERSATION INITIALIZATION ---
    conversation_id = request.conversation_id
    if not conversation_id:
        conversation_id = str(uuid.uuid4())
        # Truncate first question to create a readable chat session title
        title = question[:35] + "..." if len(question) > 35 else question
        create_conversation(conversation_id, title)
        
    # Persist the user message
    user_msg_id = str(uuid.uuid4())
    add_message(user_msg_id, conversation_id, "user", question)

    try:
        # --- 2. HYBRID RETRIEVAL PIPELINE ---
        
        # A. Semantic Search (ChromaDB)
        semantic_results = []
        for doc_id in document_ids:
            doc_meta = get_document(doc_id)
            filename = doc_meta["filename"] if doc_meta else doc_id
            
            results = query_chunks(doc_id, question, n_results=5)
            if results and results.get("documents") and results["documents"][0]:
                for doc, meta, dist in zip(results["documents"][0], results["metadatas"][0], results["distances"][0]):
                    semantic_results.append({
                        "text": doc,
                        "metadata": {**meta, "doc_id": doc_id, "filename": filename},
                        "distance": dist
                    })
                    
        # Sort semantic results by distance ascending (closest first)
        semantic_results.sort(key=lambda x: x["distance"])
        top_semantic = semantic_results[:5]

        # B. Keyword Search (BM25)
        # Construct corpus from ChromaDB collections for the selected documents
        corpus = []
        for doc_id in document_ids:
            doc_meta = get_document(doc_id)
            filename = doc_meta["filename"] if doc_meta else doc_id
            
            collection = get_or_create_collection(doc_id)
            all_data = collection.get(include=["documents", "metadatas"])
            if all_data and all_data.get("documents"):
                for c_id, doc, meta in zip(all_data["ids"], all_data["documents"], all_data["metadatas"]):
                    corpus.append({
                        "id": c_id,
                        "text": doc,
                        "metadata": {**meta, "doc_id": doc_id, "filename": filename}
                    })
                    
        # Score corpus using BM25
        top_keyword = []
        if corpus:
            bm25_retriever = BM25(corpus)
            bm25_scored = bm25_retriever.score(question)
            # Take top 5 keyword hits with score > 0
            top_keyword = [item for item in bm25_scored if item["bm25_score"] > 0][:5]

        # C. Fusion and Deduplication
        # Combine semantic matches and keyword matches.
        # Prioritize semantic matches, then interleave keyword matches.
        combined_chunks = []
        seen_texts = set()
        
        for item in top_semantic:
            txt_normalized = item["text"].strip().lower()
            if txt_normalized not in seen_texts:
                seen_texts.add(txt_normalized)
                combined_chunks.append({
                    "text": item["text"],
                    "metadata": item["metadata"],
                    "distance": item["distance"]
                })
                
        for item in top_keyword:
            txt_normalized = item["document"].strip().lower()
            if txt_normalized not in seen_texts:
                seen_texts.add(txt_normalized)
                # Map distance back based on cosine similarity estimation
                # If it's a keyword match but not in semantic list, assign a middle distance 0.45
                combined_chunks.append({
                    "text": item["document"],
                    "metadata": item["metadata"],
                    "distance": 0.45
                })
                
        # Limit context to top 6 chunks to stay within model limits
        final_context_chunks = combined_chunks[:6]
        
        if not final_context_chunks:
            answer = "This information is not found in the uploaded document."
            add_message(str(uuid.uuid4()), conversation_id, "assistant", answer)
            return QueryResponse(
                answer=answer,
                sources=[],
                conversation_id=conversation_id,
                confidence_score=0,
                confidence_label="Low Confidence"
            )

        # --- 3. CONFIDENCE SCORING CALCULATION ---
        # Cosine Similarity = 1 - Cosine Distance
        # Average distance of final context chunks
        best_distance = min([c["distance"] for c in final_context_chunks])
        best_similarity = 1.0 - best_distance
        
        confidence_pct = int(best_similarity * 100)
        
        # Guardrails against out-of-bounds metrics
        confidence_pct = max(0, min(100, confidence_pct))
        
        if confidence_pct >= 75:
            confidence_label = "High Confidence"
        elif confidence_pct >= 50:
            confidence_label = "Medium Confidence"
        else:
            confidence_label = "Low Confidence"
            
        # Grounding Rule: If confidence < 50%, do not speculate
        if confidence_pct < 50:
            answer = "I could not find a strong match in the uploaded documents. Please rephrase your question."
            add_message(str(uuid.uuid4()), conversation_id, "assistant", answer)
            return QueryResponse(
                answer=answer,
                sources=[],
                conversation_id=conversation_id,
                confidence_score=confidence_pct,
                confidence_label=confidence_label
            )

        # --- 4. GEMINI SYNTHESIS AND PERSISTENCE ---
        # Map back to query list
        llm_context_chunks = [
            {"document": c["text"], "metadata": c["metadata"]}
            for c in final_context_chunks
        ]
        
        # Query Gemini API
        answer = query_gemini(question, llm_context_chunks)
        
        # Persist assistant response
        assistant_msg_id = str(uuid.uuid4())
        add_message(assistant_msg_id, conversation_id, "assistant", answer)
        
        # Persist sources and map schema
        sources = []
        for c in final_context_chunks:
            meta = c["metadata"]
            # Save to database
            add_message_source(
                msg_id=assistant_msg_id,
                doc_id=meta["doc_id"],
                doc_name=meta["filename"],
                page=meta["page"],
                excerpt=c["text"]
            )
            # Add to response schema
            sources.append(SourceItem(
                document_id=meta["doc_id"],
                document_name=meta["filename"],
                page=meta["page"],
                excerpt=c["text"],
                distance=c["distance"]
            ))

        return QueryResponse(
            answer=answer,
            sources=sources,
            conversation_id=conversation_id,
            confidence_score=confidence_pct,
            confidence_label=confidence_label
        )
        
    except ValueError as ve:
        raise HTTPException(status_code=500, detail=str(ve))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Query execution failed: {str(e)}"
        )

import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import routes and database cleaners
from routes.upload import router as upload_router
from routes.query import router as query_router
from db.chroma_store import delete_collection
from db.db_manager import (
    init_db, get_all_conversations, get_conversation_history,
    delete_conversation_db, get_all_documents, delete_document_db
)

app = FastAPI(
    title="LexiRAG API",
    description="Backend API for Legal Research Retrieval-Augmented Generation (RAG) assistant",
    version="1.0.0"
)

# CORS Configuration for local frontend flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ingest & Query Endpoints
app.include_router(upload_router)
app.include_router(query_router)

# Database initialization on startup
@app.on_event("startup")
async def startup_event():
    init_db()

# Serve raw PDF file for viewer
@app.get("/document/{doc_id}/pdf")
async def serve_pdf(doc_id: str):
    """
    Serves the raw PDF file from the uploaded_files directory.
    """
    file_path = os.path.join(BASE_DIR, "uploaded_files", f"{doc_id}.pdf")
    if os.path.exists(file_path):
        return FileResponse(file_path, media_type="application/pdf")
    raise HTTPException(status_code=404, detail="PDF document not found on server.")

# Fetch all conversations list
@app.get("/conversations")
async def get_conversations():
    return get_all_conversations()

# Fetch specific conversation history
@app.get("/conversation/{conv_id}/history")
async def get_history(conv_id: str):
    return get_conversation_history(conv_id)

# Delete specific conversation session
@app.delete("/conversation/{conv_id}")
async def delete_conversation(conv_id: str):
    delete_conversation_db(conv_id)
    return {"status": "deleted", "conversation_id": conv_id}

# Fetch all indexed documents
@app.get("/documents")
async def get_documents():
    return get_all_documents()

# Delete index database collection route and associated metadata
@app.delete("/document/{doc_id}")
async def delete_document_collection(doc_id: str):
    """
    Deletes the document's vector store, SQLite records, and PDF storage file.
    """
    # 1. Delete from SQLite DB
    delete_document_db(doc_id)
    
    # 2. Delete from ChromaDB
    success = delete_collection(doc_id)
    
    # 3. Delete physical PDF file from disk
    pdf_path = os.path.join(BASE_DIR, "uploaded_files", f"{doc_id}.pdf")
    if os.path.exists(pdf_path):
        try:
            os.remove(pdf_path)
        except Exception as e:
            print(f"Error removing physical PDF: {e}")
            
    if not success:
        # If SQLite metadata deleted but Chroma collection had issues, still return success 
        # as the metadata is already purged and file removed.
        return {"status": "partial_deleted", "doc_id": doc_id, "detail": "SQLite records and PDF file removed. Chroma vector database might not have existed."}
        
    return {"status": "deleted", "doc_id": doc_id}

# Static file serving pathways (HTML, CSS, JS)
# Enables local open in browser at http://localhost:8000/
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

@app.get("/")
async def serve_landing_root():
    index_path = os.path.join(BASE_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    raise HTTPException(status_code=404, detail="index.html not found.")

@app.get("/index.html")
async def serve_landing():
    index_path = os.path.join(BASE_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    raise HTTPException(status_code=404, detail="index.html not found.")

@app.get("/app")
async def serve_app_clean():
    app_path = os.path.join(BASE_DIR, "app.html")
    if os.path.exists(app_path):
        return FileResponse(app_path)
    raise HTTPException(status_code=404, detail="app.html not found.")

@app.get("/app.html")
async def serve_app():
    app_path = os.path.join(BASE_DIR, "app.html")
    if os.path.exists(app_path):
        return FileResponse(app_path)
    raise HTTPException(status_code=404, detail="app.html not found.")

@app.get("/dashboard")
async def serve_dashboard_clean():
    dashboard_path = os.path.join(BASE_DIR, "dashboard.html")
    if os.path.exists(dashboard_path):
        return FileResponse(dashboard_path)
    raise HTTPException(status_code=404, detail="dashboard.html not found.")

@app.get("/dashboard.html")
async def serve_dashboard():
    dashboard_path = os.path.join(BASE_DIR, "dashboard.html")
    if os.path.exists(dashboard_path):
        return FileResponse(dashboard_path)
    raise HTTPException(status_code=404, detail="dashboard.html not found.")

@app.get("/dashboard.js")
async def serve_dashboard_js():
    js_path = os.path.join(BASE_DIR, "dashboard.js")
    if os.path.exists(js_path):
        return FileResponse(js_path, media_type="application/javascript")
    raise HTTPException(status_code=404, detail="dashboard.js not found.")

@app.get("/style.css")
async def serve_css():
    css_path = os.path.join(BASE_DIR, "style.css")
    if os.path.exists(css_path):
        return FileResponse(css_path, media_type="text/css")
    raise HTTPException(status_code=404, detail="style.css not found.")

@app.get("/app.js")
async def serve_js():
    js_path = os.path.join(BASE_DIR, "app.js")
    if os.path.exists(js_path):
        return FileResponse(js_path, media_type="application/javascript")
    raise HTTPException(status_code=404, detail="app.js not found.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

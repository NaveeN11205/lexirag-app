import os
import uuid
import shutil
import tempfile
from fastapi import APIRouter, UploadFile, File, HTTPException
from models.schemas import UploadResponse
from services.pdf_parser import extract_chunks
from db.chroma_store import add_chunks
from db.db_manager import insert_document, update_document_summary
from services.gemini import generate_summary_and_faqs
import fitz

router = APIRouter()

# Permanent directory for serving uploaded files via PDF.js viewer
UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploaded_files"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

MAX_SIZE_MB = int(os.getenv("MAX_PDF_SIZE_MB", "50"))

@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...), category: str = "legal"):
    """
    Ingests a PDF file, copies it permanently to the upload directory,
    extracts chunks (with OCR fallback), indexes in ChromaDB, inserts metadata in SQLite,
    generates summary overview and FAQs, and updates database records.
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
        
    doc_id = str(uuid.uuid4())
    temp_file_path = os.path.join(tempfile.gettempdir(), f"{doc_id}_{file.filename}")
    
    # Save file block by block to check size limits
    total_bytes = 0
    try:
        with open(temp_file_path, "wb") as buffer:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_SIZE_MB * 1024 * 1024:
                    raise HTTPException(
                        status_code=400,
                        detail=f"File exceeds maximum size limit of {MAX_SIZE_MB}MB."
                    )
                buffer.write(chunk)
    except HTTPException:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        raise
    except Exception as e:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {str(e)}")

    # Parse and chunk text using PyMuPDF (falls back to Tesseract OCR if text is empty)
    try:
        chunks, file_type = extract_chunks(temp_file_path)
        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="The uploaded PDF does not contain extractable text."
            )
            
        # Copy the PDF permanently to the UPLOAD_DIR for the PDF.js viewer
        permanent_path = os.path.join(UPLOAD_DIR, f"{doc_id}.pdf")
        shutil.copyfile(temp_file_path, permanent_path)
        
        # Add chunks to ChromaDB vector store
        add_chunks(doc_id, chunks)
        
        # Read total pages
        doc = fitz.open(temp_file_path)
        total_pages = len(doc)
        doc.close()
        
        # Insert document metadata into SQLite
        insert_document(
            doc_id=doc_id,
            filename=file.filename,
            total_pages=total_pages,
            total_chunks=len(chunks),
            file_type=file_type,
            category=category
        )
        
        # Generate AI Summary & FAQs asynchronously/sequentially using Gemini
        all_text = " ".join([c["text"] for c in chunks])
        summary_data = generate_summary_and_faqs(all_text)
        
        # Save summary and FAQs to SQLite
        update_document_summary(
            doc_id=doc_id,
            overview=summary_data["overview"],
            clauses=summary_data["key_clauses"],
            findings=summary_data["findings"],
            faqs=summary_data["faqs"]
        )
        
    except ValueError as ve:
        # Graceful value errors (e.g. Scanned PDF with missing Tesseract)
        raise HTTPException(status_code=400, detail=str(ve))
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Ingestion processing failed: {str(e)}"
        )
    finally:
        # Clean up temp file
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
            
    return UploadResponse(
        doc_id=doc_id,
        filename=file.filename,
        total_pages=total_pages,
        total_chunks=len(chunks),
        file_type=file_type,
        category=category,
        status="indexed"
    )

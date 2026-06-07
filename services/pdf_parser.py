import fitz  # PyMuPDF
import os
import io
from typing import List, Dict, Any, Tuple

# Try to initialize Tesseract OCR path gracefully
TESSERACT_AVAILABLE = False
try:
    import pytesseract
    from PIL import Image
    # Check if tesseract command is found in path
    pytesseract.get_tesseract_version()
    TESSERACT_AVAILABLE = True
except Exception:
    # If not on PATH, check default Windows Program Files path
    common_win_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.exists(common_win_path):
        try:
            pytesseract.pytesseract.tesseract_cmd = common_win_path
            pytesseract.get_tesseract_version()
            TESSERACT_AVAILABLE = True
        except Exception:
            TESSERACT_AVAILABLE = False
    else:
        TESSERACT_AVAILABLE = False

def ocr_page_text(page) -> str:
    """
    Renders a PyMuPDF page to an image and performs OCR using Tesseract.
    """
    if not TESSERACT_AVAILABLE:
        raise ValueError("Tesseract OCR is not installed or configured on the system path.")
        
    # Render page to a high-resolution pixmap (150 DPI)
    pix = page.get_pixmap(dpi=150)
    img_data = pix.tobytes("png")
    
    # Load using PIL
    from PIL import Image
    image = Image.open(io.BytesIO(img_data))
    
    # Perform OCR
    text = pytesseract.image_to_string(image)
    return text.strip()

def extract_chunks(pdf_path: str, chunk_size: int = 400, overlap: int = 100) -> Tuple[List[Dict[str, Any]], str]:
    """
    Extracts text page-by-page from a PDF file. If any page has no extractable text,
    it falls back to Tesseract OCR (if available).
    
    Returns:
        Tuple[chunks_list, file_type_string]
        file_type_string can be "Text PDF" or "OCR Processed"
    """
    doc = fitz.open(pdf_path)
    chunks = []
    file_type = "Text PDF"
    
    for page_num, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        
        # Fallback to OCR if page text is empty
        if not text:
            if TESSERACT_AVAILABLE:
                try:
                    text = ocr_page_text(page)
                    if text:
                        file_type = "OCR Processed"
                except Exception as e:
                    print(f"OCR failed on page {page_num}: {e}")
            else:
                # Scanned page but Tesseract is not installed
                raise ValueError(
                    f"Page {page_num} of this document contains no extractable text. "
                    "Tesseract OCR is not installed or configured on your system path. "
                    "Please install Tesseract OCR on your machine or upload a text-selectable PDF."
                )
                
        if not text:
            continue
            
        words = text.split()
        if len(words) <= chunk_size:
            chunks.append({
                "text": text,
                "page_number": page_num,
                "chunk_index": 0
            })
            continue
            
        for i in range(0, len(words), chunk_size - overlap):
            chunk_words = words[i:i + chunk_size]
            if len(chunk_words) < 50 and len(chunks) > 0:
                break
            chunk = " ".join(chunk_words)
            chunks.append({
                "text": chunk,
                "page_number": page_num,
                "chunk_index": i
            })
            
    doc.close()
    return chunks, file_type

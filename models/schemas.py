from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class QueryRequest(BaseModel):
    document_ids: List[str]  # Empty means query across all documents
    question: str
    conversation_id: Optional[str] = None  # If null, backend generates a new session

class SourceItem(BaseModel):
    document_id: str
    document_name: str
    page: int
    excerpt: str
    distance: float

class QueryResponse(BaseModel):
    answer: str
    sources: List[SourceItem]
    conversation_id: str
    confidence_score: int  # percentage (e.g. 85)
    confidence_label: str  # 'High Confidence', 'Medium Confidence', 'Low Confidence'

class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    total_pages: int
    total_chunks: int
    file_type: str  # 'Text PDF' or 'OCR Processed'
    category: str
    status: str

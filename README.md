# ⚖️ LexiRAG 2.0 — Enterprise-Grade Legal & Document Intelligence Assistant

LexiRAG 2.0 is an advanced artificial intelligence research assistant designed to parse, index, summarize, and query complex PDF documents (such as legal contracts, corporate compliance handbooks, insurance policies, and technical manuals) with **page-level source citations**. 

Built with **FastAPI**, **ChromaDB**, **SQLite**, and **Google Gemini 2.5**, it features a multi-page dashboard splitting administrative file management from side-by-side chat workspaces.

---

## 🌟 Key Features

* **Multi-Page Dashboard Architecture**:
  * **Document Library Hub (`dashboard.html`)**: A dedicated library grid to upload PDFs, set ingest categories, delete indexes, and review full-screen AI-generated summaries and suggested FAQ lists in a detailed inspector panel.
  * **Chat Workspace (`app.html`)**: A streamlined workspace focused purely on side-by-side PDF previewing and chatting.
* **Side-by-Side PDF Viewer & Citation Jumping**: Features a native PDF preview panel. Clicking on verification citations (e.g. `Employee_Policy.pdf - Page 12`) tells the PDF viewer to automatically scroll and jump directly to that page using URL hash fragments.
* **Hybrid Search Retrieval**: Combines semantic context matching (ChromaDB vectors utilizing Gemini embedding functions) with keyword keyword ranking (custom BM25 retriever) to maximize match accuracy.
* **Tesseract OCR Ingestion Fallback**: Automatically triggers page-by-page Optical Character Recognition (OCR) if a scanned or image-only PDF is uploaded.
* **Conversations & Message Persistence**: Uses a local SQLite database (`lexirag.db`) to preserve recent chat logs, questions, assistant responses, and page citations across server restarts.
* **Relevance Guardrail block**: Calculates query confidence percentages. If the confidence matches `< 50%`, the system enforces a strict grounding rule to prevent LLM hallucinations.

---

## 🛠️ Technology Stack

* **Frontend**: HTML5 (Semantic Structure), CSS3 (Custom Variables, Gold/Dark Theme styling), Vanilla Javascript.
* **Backend**: FastAPI (Python), Uvicorn.
* **Databases**: SQLite (Persistent SQL Metadata) + ChromaDB (Vector Embeddings).
* **AI Engine**: Google Gemini API (`gemini-2.5-flash` and `models/gemini-embedding-001`).
* **PDF Parser**: PyMuPDF (fitz) + Tesseract OCR (pytesseract).

---

## ⚙️ Local Quickstart

### 1. Prerequisites
Install **Tesseract OCR** on your system:
* **Windows**: Download the installer from UB Mannheim and add Tesseract to your PATH (default: `C:\Program Files\Tesseract-OCR\tesseract.exe`).
* **Mac**: Run `brew install tesseract`.

### 2. Installation
Clone the repository and install Python packages:
```bash
git clone https://github.com/YOUR_USERNAME/lexirag.git
cd lexirag
pip install -r requirements.txt
```

### 3. Environment Setup
Create a `.env` file in the root folder:
```env
GEMINI_API_KEY=your_gemini_api_key_here
CHROMA_PERSIST_DIR=./chroma_db
SQLITE_DB_PATH=./lexirag.db
UPLOAD_DIR=./uploaded_files
```

### 4. Run the Application
Start the FastAPI server locally:
```bash
python main.py
```
Open **[http://localhost:8000/](http://localhost:8000/)** in your web browser.

---

## 🐳 Docker Deployment (Recommended)

Run the application inside a container with persistent storage directories:

```bash
# Build Docker Image
docker build -t lexirag:latest .

# Run Container with Volume Mappings
docker run -d \
  -p 8000:8000 \
  -v ${PWD}/data:/app/data \
  -e GEMINI_API_KEY="your_gemini_api_key" \
  -e SQLITE_DB_PATH="/app/data/lexirag.db" \
  -e CHROMA_PERSIST_DIR="/app/data/chroma_db" \
  -e UPLOAD_DIR="/app/data/uploaded_files" \
  --name lexirag-container \
  lexirag:latest
```

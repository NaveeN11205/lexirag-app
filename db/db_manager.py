import sqlite3
import os
import json
from datetime import datetime

DB_PATH = os.getenv("SQLITE_DB_PATH", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lexirag.db"))

def get_db_connection():
    """
    Returns a connection to the SQLite database.
    Enforces foreign keys and returns dictionary-like rows.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """
    Initializes the database schema if tables do not exist.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Documents Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        doc_id TEXT PRIMARY KEY,
        filename TEXT NOT NULL,
        total_pages INTEGER,
        total_chunks INTEGER,
        file_type TEXT, -- 'Text PDF' or 'OCR Processed'
        category TEXT, -- 'legal', 'corporate', etc.
        summary_overview TEXT,
        summary_clauses TEXT,
        summary_findings TEXT,
        faqs_json TEXT, -- JSON array of questions
        upload_time TEXT
    );
    """)
    
    # 2. Conversations Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        created_at TEXT
    );
    """)
    
    # 3. Messages Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL,
        role TEXT CHECK(role IN ('user', 'assistant')) NOT NULL,
        content TEXT NOT NULL,
        timestamp TEXT,
        FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE CASCADE
    );
    """)
    
    # 4. Sources Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sources (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id TEXT NOT NULL,
        document_id TEXT NOT NULL,
        document_name TEXT NOT NULL,
        page_number INTEGER NOT NULL,
        excerpt TEXT NOT NULL,
        FOREIGN KEY (message_id) REFERENCES messages (id) ON DELETE CASCADE
    );
    """)
    
    conn.commit()
    conn.close()

# --- DOCUMENT TRANSACTIONS ---

def insert_document(doc_id: str, filename: str, total_pages: int, total_chunks: int, file_type: str, category: str):
    conn = get_db_connection()
    conn.execute("""
    INSERT INTO documents (doc_id, filename, total_pages, total_chunks, file_type, category, upload_time)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (doc_id, filename, total_pages, total_chunks, file_type, category, datetime.now().isoformat()))
    conn.commit()
    conn.close()

def update_document_summary(doc_id: str, overview: str, clauses: str, findings: str, faqs: list):
    # Enforce string types for database storage (handles cases where Gemini responds with lists)
    if not isinstance(overview, str):
        if isinstance(overview, list):
            overview = "\n".join([str(item) for item in overview])
        else:
            overview = str(overview) if overview is not None else ""
            
    if not isinstance(clauses, str):
        if isinstance(clauses, list):
            clauses = "\n".join([str(item) for item in clauses])
        else:
            clauses = str(clauses) if clauses is not None else ""
            
    if not isinstance(findings, str):
        if isinstance(findings, list):
            findings = "\n".join([str(item) for item in findings])
        else:
            findings = str(findings) if findings is not None else ""

    conn = get_db_connection()
    conn.execute("""
    UPDATE documents
    SET summary_overview = ?, summary_clauses = ?, summary_findings = ?, faqs_json = ?
    WHERE doc_id = ?
    """, (overview, clauses, findings, json.dumps(faqs), doc_id))
    conn.commit()
    conn.close()

def get_document(doc_id: str):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def get_all_documents():
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM documents ORDER BY upload_time DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def delete_document_db(doc_id: str):
    conn = get_db_connection()
    conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
    conn.commit()
    conn.close()

# --- CONVERSATION TRANSACTIONS ---

def create_conversation(conv_id: str, title: str):
    conn = get_db_connection()
    conn.execute("""
    INSERT INTO conversations (id, title, created_at)
    VALUES (?, ?, ?)
    """, (conv_id, title, datetime.now().isoformat()))
    conn.commit()
    conn.close()

def get_all_conversations():
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM conversations ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def delete_conversation_db(conv_id: str):
    conn = get_db_connection()
    conn.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
    conn.commit()
    conn.close()

# --- MESSAGE & SOURCE TRANSACTIONS ---

def add_message(msg_id: str, conv_id: str, role: str, content: str):
    conn = get_db_connection()
    conn.execute("""
    INSERT INTO messages (id, conversation_id, role, content, timestamp)
    VALUES (?, ?, ?, ?, ?)
    """, (msg_id, conv_id, role, content, datetime.now().isoformat()))
    conn.commit()
    conn.close()

def add_message_source(msg_id: str, doc_id: str, doc_name: str, page: int, excerpt: str):
    conn = get_db_connection()
    conn.execute("""
    INSERT INTO sources (message_id, document_id, document_name, page_number, excerpt)
    VALUES (?, ?, ?, ?, ?)
    """, (msg_id, doc_id, doc_name, page, excerpt))
    conn.commit()
    conn.close()

def get_conversation_history(conv_id: str):
    """
    Returns messages and their associated citations for a conversation session.
    """
    conn = get_db_connection()
    # Query all messages
    msg_rows = conn.execute("""
    SELECT * FROM messages 
    WHERE conversation_id = ? 
    ORDER BY timestamp ASC
    """, (conv_id,)).fetchall()
    
    history = []
    for m in msg_rows:
        m_dict = dict(m)
        # Query citations for this message if assistant
        sources = []
        if m_dict['role'] == 'assistant':
            src_rows = conn.execute("SELECT * FROM sources WHERE message_id = ?", (m_dict['id'],)).fetchall()
            sources = [dict(s) for s in src_rows]
        
        m_dict['sources'] = sources
        history.append(m_dict)
        
    conn.close()
    return history

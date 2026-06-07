import google.generativeai as genai
import os
from typing import List, Dict, Any

def query_gemini(question: str, context_chunks: List[Dict[str, Any]]) -> str:
    """
    Sends the user question and relevant document chunks to Gemini.
    Instructs the LLM to only answer based on context and include page citations.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is not set.")
        
    genai.configure(api_key=api_key)
    
    # We use gemini-2.5-flash for performance and API compatibility
    model = genai.GenerativeModel("gemini-2.5-flash")
    
    # Format the context from retrieved chunks
    context = "\n\n".join([
        f"[Page {c['metadata']['page']}]: {c['document']}"
        for c in context_chunks
    ])
    
    # Strictly aligned to the safety, accuracy, and system prompt requirements
    prompt = f"""You are a precise document research and legal tech assistant. Answer the user's question based ONLY 
on the provided document excerpts. Be accurate and concise. At the end of your answer, 
always include a "Sources" section listing the exact page numbers and sections you 
used. If the answer is not found in the excerpts, say "This information is not 
found in the uploaded document." Never hallucinate or invent any information.

DOCUMENT EXCERPTS:
{context}

QUESTION: {question}

ANSWER:"""

    response = model.generate_content(prompt)
    return response.text

import json

def generate_summary_and_faqs(text: str) -> dict:
    """
    Analyzes the indexed document text and generates a structured summary overview
    along with a list of 5 context-relevant FAQ questions.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is not set.")
        
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-2.5-flash")
    
    # Restrict input context to first 120,000 characters to stay within safe prompt token limits
    sample_text = text[:120000]
    
    prompt = f"""Analyze the document text provided below and generate a structured analysis:
1. OVERVIEW: A 3-sentence high-level summary of the document's purpose, background, and target audience.
2. KEY CLAUSES/TOPICS: Bullet points of the 4 most critical sections, policies, or clauses in this document.
3. FINDINGS/RESPONSIBILITIES: Bullet points of key responsibilities, deadlines, or penalties described.
4. FAQs: Exactly 5 common questions that a reader would ask about this document, formatted as a JSON string list.

Respond in this exact JSON format:
{{
  "overview": "...",
  "key_clauses": "...",
  "findings": "...",
  "faqs": ["Question 1?", "Question 2?", "Question 3?", "Question 4?", "Question 5?"]
}}

Return ONLY valid JSON.

DOCUMENT TEXT:
{sample_text}
"""
    try:
        response = model.generate_content(prompt)
        res_text = response.text.strip()
        
        # Strip markdown syntax wrapping if present
        if res_text.startswith("```json"):
            res_text = res_text[7:]
        if res_text.endswith("```"):
            res_text = res_text[:-3]
        res_text = res_text.strip()
        
        data = json.loads(res_text)
        return {
            "overview": data.get("overview", "No summary overview available."),
            "key_clauses": data.get("key_clauses", "No key clauses extracted."),
            "findings": data.get("findings", "No key findings extracted."),
            "faqs": data.get("faqs", ["What are the key obligations?", "Summarize Section 3", "What are the penalties?"])
        }
    except Exception as e:
        print(f"Error generating document summary: {e}")
        # Graceful fallback mapping to keep upload process working
        return {
            "overview": "Summary overview generation failed due to API processing errors.",
            "key_clauses": "• Key obligations and clauses not available.",
            "findings": "• Key compliance guidelines not available.",
            "faqs": [
                "What are the key obligations?",
                "Summarize Section 3",
                "What are the penalties?"
            ]
        }

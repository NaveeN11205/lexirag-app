import time
import os
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted
from chromadb.api.types import Documents, Embeddings, EmbeddingFunction

class GeminiEmbeddingFunction(EmbeddingFunction):
    """
    Custom ChromaDB Embedding Function utilizing Google's gemini-embedding-001.
    Implements document batching and exponential backoff to handle API rate limits.
    """
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if self.api_key:
            genai.configure(api_key=self.api_key)

    def __call__(self, input: Documents) -> Embeddings:
        api_key = self.api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable is not set.")
            
        genai.configure(api_key=api_key)
        
        # Batch size for embedding calls.
        # Batching into 25 chunks of 400 words (~15,000 tokens) balances single-request capacity
        # and minimizes the number of API requests (RPM) to prevent rate limits.
        batch_size = 25
        embeddings = []
        
        for i in range(0, len(input), batch_size):
            batch = input[i:i+batch_size]
            
            # Retry mechanism with exponential backoff for rate limit (429) errors
            max_retries = 8
            backoff = 5.0  # Initial sleep time in seconds (5s, 10s, 20s, 40s, 80s...)
            
            for attempt in range(max_retries):
                try:
                    response = genai.embed_content(
                        model="models/gemini-embedding-001",
                        content=batch,
                        task_type="retrieval_document"
                    )
                    embeddings.extend(response['embedding'])
                    break  # Successful batch embedding, exit retry loop
                except ResourceExhausted as e:
                    # Google's API specific 429 ResourceExhausted exception
                    if attempt == max_retries - 1:
                        raise e
                    print(f"Rate limit hit during embedding batch {i//batch_size}. Retrying in {backoff}s...")
                    time.sleep(backoff)
                    backoff *= 2.0  # Exponential increase
                except Exception as e:
                    err_msg = str(e).lower()
                    # Catch general exceptions that denote quota limit exhausts
                    if "429" in err_msg or "quota" in err_msg or "exhausted" in err_msg or "rate limit" in err_msg:
                        if attempt == max_retries - 1:
                            raise e
                        print(f"Quota warning detected: {e}. Retrying in {backoff}s...")
                        time.sleep(backoff)
                        backoff *= 2.0
                    else:
                        raise e
            
            # Pause between batches to respect the 20,000 Tokens Per Minute (TPM) limit
            if i + batch_size < len(input):
                time.sleep(5.0)
                
        return embeddings

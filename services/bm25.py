import math
import re
from typing import List, Dict, Any

class BM25:
    """
    Lightweight, zero-dependency implementation of the BM25 retrieval algorithm.
    Ranks text chunks based on query keyword frequencies.
    """
    def __init__(self, corpus: List[Dict[str, Any]], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus = corpus  # List of items: {"text": str, "metadata": dict, "id": str}
        self.N = len(corpus)
        self.avgdl = 0.0
        self.doc_freqs = []
        self.doc_lengths = []
        self.idf = {}
        self._initialize()

    def _tokenize(self, text: str) -> List[str]:
        """
        Tokenizes text into lowercase alphanumeric words.
        """
        return re.findall(r'\b\w+\b', text.lower())

    def _initialize(self):
        total_len = 0
        df = {}  # Document frequency of terms
        
        for doc in self.corpus:
            tokens = self._tokenize(doc["text"])
            self.doc_lengths.append(len(tokens))
            total_len += len(tokens)
            
            # Count term occurrences in this chunk
            freq = {}
            for term in tokens:
                freq[term] = freq.get(term, 0) + 1
            self.doc_freqs.append(freq)
            
            # Count unique terms in document for IDF
            for term in set(tokens):
                df[term] = df.get(term, 0) + 1
                
        self.avgdl = total_len / self.N if self.N > 0 else 0.0
        
        # Calculate IDF values
        for term, freq in df.items():
            # Standard BM25 IDF formula with smoothing
            self.idf[term] = math.log(1.0 + (self.N - freq + 0.5) / (freq + 0.5))

    def score(self, query: str) -> List[Dict[str, Any]]:
        """
        Computes BM25 relevance scores for all documents in the corpus.
        Returns the corpus items enriched with a 'bm25_score' field, sorted descending.
        """
        query_terms = self._tokenize(query)
        scored_corpus = []
        
        for idx, doc in enumerate(self.corpus):
            score = 0.0
            doc_len = self.doc_lengths[idx]
            freqs = self.doc_freqs[idx]
            
            for term in query_terms:
                if term in freqs:
                    tf = freqs[term]
                    idf = self.idf.get(term, 0.0)
                    # BM25 tf scaling formula
                    numerator = tf * (self.k1 + 1.0)
                    denominator = tf + self.k1 * (1.0 - self.b + self.b * (doc_len / self.avgdl))
                    score += idf * (numerator / denominator)
                    
            scored_corpus.append({
                "document": doc["text"],
                "metadata": doc["metadata"],
                "id": doc["id"],
                "bm25_score": score
            })
            
        # Sort documents by BM25 score descending
        scored_corpus.sort(key=lambda x: x["bm25_score"], reverse=True)
        return scored_corpus

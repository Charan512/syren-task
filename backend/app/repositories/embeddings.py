"""Lightweight deterministic multilingual embedding and hybrid search scorer."""
from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Set

import numpy as np

EMBEDDING_DIM = 96

# Multilingual domain synonym normalization so EN/TE/HI/Tenglish/Hinglish align in vector space.
SYNONYM_MAP: Dict[str, str] = {
    "స్కీమ్": "scheme offer discount",
    "ఆఫర్": "scheme offer discount",
    "తగ్గింపు": "discount percentage off",
    "ఉచితం": "free goods bonus",
    "కిరాణా": "kirana grocery",
    "బేకరీ": "bakery",
    "పాన్": "pan",
    "కోలా": "cola",
    "మామిడి": "mango",
    "మ్యాంగో": "mango",
    "నిమ్మ": "lemon",
    "లెమన్": "lemon",
    "నీరు": "water aqua",
    "సోడా": "soda",
    "స్టాక్": "stock inventory",
    "ఆర్డర్": "order",
    "स्कीम": "scheme offer discount",
    "ऑफर": "scheme offer discount",
    "छूट": "discount percentage off",
    "मुफ्त": "free goods bonus",
    "किराना": "kirana grocery",
    "बेकरी": "bakery",
    "कोला": "cola",
    "आम": "mango",
    "मैंगो": "mango",
    "नींबू": "lemon",
    "पानी": "water aqua",
    "सोडा": "soda",
    "enti": "what scheme",
    "yojana": "scheme",
    "chhoot": "discount",
    "muft": "free",
    "dukan": "shop outlet",
    "taggayi": "drop decrease",
    "taggindi": "drop decrease",
    "kam": "drop decrease",
}


def normalize_for_search(text: str) -> str:
    """Normalize multilingual text by appending canonical English equivalents."""
    lowered = text.lower()
    extras: List[str] = []
    for token, replacement in SYNONYM_MAP.items():
        if token in lowered:
            extras.append(replacement)
    if extras:
        return f"{lowered} {' '.join(extras)}"
    return lowered


def tokenize(text: str) -> Set[str]:
    """Extract alphanumeric + Unicode word tokens."""
    normalized = normalize_for_search(text)
    return set(re.findall(r"[\w\u0900-\u097f\u0c00-\u0c7f]+", normalized))


def embed_text(text: str) -> List[float]:
    """Compute a deterministic L2-normalized dense vector via feature hashing."""
    normalized = normalize_for_search(text)
    vec = np.zeros(EMBEDDING_DIM, dtype=np.float32)

    words = re.findall(r"[\w\u0900-\u097f\u0c00-\u0c7f]+", normalized)
    for word in words:
        h = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
        vec[h % EMBEDDING_DIM] += 2.0

    # Add character 3-grams for fuzzy/code-mixed resilience
    compact = re.sub(r"\s+", " ", normalized).strip()
    if len(compact) >= 3:
        for i in range(len(compact) - 2):
            gram = compact[i : i + 3]
            h = int(hashlib.md5(gram.encode("utf-8")).hexdigest(), 16)
            vec[h % EMBEDDING_DIM] += 0.5

    norm = float(np.linalg.norm(vec))
    if norm > 0.0:
        vec = vec / norm
    return [round(float(x), 6) for x in vec]


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Compute cosine similarity between two equal-length float lists."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def hybrid_score(query: str, query_vec: List[float], doc_text: str, doc_vec: List[float]) -> float:
    """Combine dense vector cosine similarity with token overlap (BM25 proxy)."""
    vec_sim = max(0.0, cosine_similarity(query_vec, doc_vec))
    q_tokens = tokenize(query)
    d_tokens = tokenize(doc_text)
    if not q_tokens or not d_tokens:
        kw_score = 0.0
    else:
        kw_score = len(q_tokens & d_tokens) / float(len(q_tokens))
    return round(0.6 * vec_sim + 0.4 * kw_score, 4)

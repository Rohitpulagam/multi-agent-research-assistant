"""Training-free hybrid retrieval with reciprocal rank fusion."""
import os
import re
from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer


@lru_cache(maxsize=1)
def encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(os.environ['EMBED_MODEL'], device='cpu')


def rank(q, docs, limit):
    if not docs:
        return []
    texts = [d['text'] for d in docs]
    vectorizer = TfidfVectorizer(stop_words='english', token_pattern=r'(?u)\b\w+\b')
    scores = np.zeros(len(docs))
    reasons = [[] for _ in docs]
    try:
        matrix = vectorizer.fit_transform([q, *texts])
    except ValueError:
        matrix = None
    if matrix is not None:
        lexical = (matrix[1:] @ matrix[0].T).toarray().ravel()
        terms = vectorizer.get_feature_names_out()
        for pos,i in enumerate(np.argsort(-lexical,kind='stable'),1):
            if lexical[i] <= 0:
                break
            scores[i] += 1/(60+pos)
            matched = matrix[i+1].multiply(matrix[0]).indices
            reasons[i].append('Matching words: '+', '.join(terms[matched][:7]))
    degraded = False
    if os.getenv('EMBED_MODEL'):
        try:
            import faiss
            vectors = encoder().encode([q,*texts],normalize_embeddings=True).astype('float32')
            index = faiss.IndexFlatIP(vectors.shape[1])
            index.add(vectors[1:])
            distances, order = index.search(vectors[:1],len(texts))
            for pos,i in enumerate(order[0],1):
                scores[i] += 1/(60+pos)
                reasons[i].append('Semantic rank '+str(pos)+' of '+str(len(docs)))
        except (ImportError,OSError,RuntimeError,ValueError):
            degraded = True
    results = []
    for i in np.argsort(-scores,kind='stable')[:limit]:
        why = ' · '.join(reasons[i]) or 'No keyword match. Included for context only.'
        if degraded:
            why += ' · Semantic search unavailable'
        results.append(dict(docs[i],why=why))
    return results

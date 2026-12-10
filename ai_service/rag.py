"""Chroma retrieval over the versioned synthetic DS handoff."""

import hashlib
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from ai_service.demo_data import PACKAGE
from ai_service.retrieval import index as source_index


ROOT = Path(__file__).resolve().parents[1]
INDEX_DIR = ROOT / ".local_chroma"
COLLECTION = "sultaf_synthetic_v1"
CHUNKING = "recipe_6_overlap_1_generic_80_overlap_16_v1"
RETRIEVAL = "tfidf_chroma_bm25_rrf_v1"
KNOWLEDGE_DIR = ROOT / "knowledge_base"
FILTER_KEYS = {"source_type", "source_kind", "category", "status", "id_bahan", "available"}


def corpus():
    docs, _, _ = source_index()
    return [*docs, *knowledge_documents()]


def knowledge_documents():
    documents = []
    for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
        if path.name == "README.md":
            continue
        raw = path.read_text(encoding="utf-8")
        match = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", raw, flags=re.DOTALL)
        if not match:
            raise ValueError(f"Metadata knowledge base tidak ada: {path.name}")
        metadata = dict(line.split(": ", 1) for line in match.group(1).splitlines())
        source_id = metadata.get("source_id", "")
        if not re.fullmatch(r"kb:[a-z0-9-]+", source_id) or not metadata.get("category") or metadata.get("status") not in {"draft", "approved"}:
            raise ValueError(f"Metadata knowledge base tidak valid: {path.name}")
        documents.append({"source_id": source_id, "source_type": "knowledge", "source_kind": "knowledge",
                          "category": metadata["category"], "status": metadata["status"],
                          "content": match.group(2).strip()})
    if len({doc["source_id"] for doc in documents}) != len(documents):
        raise ValueError("source_id knowledge base harus unik")
    return documents


def fingerprint(docs):
    payload = json.dumps(docs, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def chunk_document(doc):
    """Index short records whole and split longer records without losing their parent ID."""
    content = doc["content"]
    if doc["source_type"] == "recipe" and " Bahan: " in content:
        heading, ingredient_text = content.split(" Bahan: ", 1)
        ingredients = ingredient_text.removesuffix(".").split(", ")
        if len(ingredients) > 6:
            pieces = []
            for start in range(0, len(ingredients), 5):
                pieces.append(f"{heading} Bahan: {', '.join(ingredients[start:start + 6])}.")
                if start + 6 >= len(ingredients):
                    break
            return pieces
    words = content.split()
    if len(words) <= 80:
        return [content]
    pieces = []
    for start in range(0, len(words), 64):
        pieces.append(" ".join(words[start:start + 80]))
        if start + 80 >= len(words):
            break
    return pieces


def chunks(docs):
    return [{**doc, "chunk_id": f"{doc['source_id']}#c{position:02d}", "content": content,
             "chunk_index": position}
            for doc in docs for position, content in enumerate(chunk_document(doc), start=1)]


def build_index():
    import chromadb

    docs = corpus()
    pieces = chunks(docs)
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform([piece["content"] for piece in pieces]).toarray().astype("float32")
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(INDEX_DIR))
    try:
        client.delete_collection(COLLECTION)
    except chromadb.errors.NotFoundError:
        pass
    collection = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
    collection.add(ids=[piece["chunk_id"] for piece in pieces],
                   documents=[piece["content"] for piece in pieces],
                   metadatas=[{"source_id": piece["source_id"], "chunk_index": piece["chunk_index"],
                               "source_type": piece["source_type"], "source_kind": piece.get("source_kind", "other"),
                               "id_bahan": piece.get("id_bahan", ""), "available": piece.get("available", False),
                               "category": piece.get("category", ""), "status": piece.get("status", "synthetic")}
                              for piece in pieces],
                   embeddings=matrix.tolist())
    joblib.dump(vectorizer, INDEX_DIR / "vectorizer.joblib")
    (INDEX_DIR / "manifest.json").write_text(json.dumps({"dataset": str(PACKAGE), "sha256": fingerprint(docs),
                                                         "document_count": len(docs), "chunk_count": len(pieces),
                                                         "chunking": CHUNKING, "retrieval": RETRIEVAL,
                                                         "embedding": "tfidf_word_1_2"}, indent=2), encoding="utf-8")
    query_index.cache_clear()
    return len(pieces)


@lru_cache(maxsize=1)
def query_index():
    import chromadb

    if not (INDEX_DIR / "manifest.json").exists():
        build_index()
    manifest = json.loads((INDEX_DIR / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["sha256"] != fingerprint(corpus()) or manifest.get("chunking") != CHUNKING
            or manifest.get("retrieval") != RETRIEVAL):
        build_index()
    client = chromadb.PersistentClient(path=str(INDEX_DIR))
    pieces = chunks(corpus())
    tokenized = [tokens(piece["content"]) for piece in pieces]
    frequencies = Counter(term for words in tokenized for term in set(words))
    average_length = sum(map(len, tokenized)) / max(1, len(tokenized))
    return client.get_collection(COLLECTION), joblib.load(INDEX_DIR / "vectorizer.joblib"), pieces, tokenized, frequencies, average_length


def tokens(text):
    return re.findall(r"(?u)\b\w+\b", text.casefold())


def matching_filter(piece, filters):
    return all(piece.get(key, "synthetic" if key == "status" else "") == value for key, value in filters.items())


def bm25_rank(query, pieces, tokenized, frequencies, average_length, filters, limit):
    terms = set(tokens(query))
    count = len(pieces)
    ranked = []
    for piece, words in zip(pieces, tokenized):
        if not matching_filter(piece, filters):
            continue
        term_counts = Counter(words)
        length_factor = 1.2 * (0.25 + 0.75 * len(words) / average_length)
        score = sum(math.log(1 + (count - frequencies[term] + 0.5) / (frequencies[term] + 0.5))
                    * (term_counts[term] * 2.2) / (term_counts[term] + length_factor)
                    for term in terms if term_counts[term])
        if score > 0:
            ranked.append((piece["chunk_id"], score))
    ranked.sort(key=lambda row: (-row[1], row[0]))
    return [chunk_id for chunk_id, _ in ranked[:limit]]


def retrieve(query: str, limit: int = 5, *, available_offers_for: str | None = None,
             metadata_filter: dict | None = None):
    collection, vectorizer, pieces, tokenized, frequencies, average_length = query_index()
    embedding = vectorizer.transform([query]).toarray().astype("float32")[0]
    filters = dict(metadata_filter or {})
    if set(filters) - FILTER_KEYS:
        raise ValueError("Filter metadata tidak dikenal")
    if available_offers_for:
        filters.update({"source_kind": "offer", "id_bahan": available_offers_for, "available": True})
    elif not filters and re.search(r"\b(alamat|lokasi|di mana|dimana)\b", query.casefold()):
        filters["source_kind"] = "shop"
    elif not filters and re.search(r"\b(kontak|telepon|telp|whatsapp|email)\b|jam (?:buka|operasional)", query.casefold()):
        filters["source_kind"] = "shop"
    elif not filters and re.search(r"\b(sop|prosedur|panduan|alur|aturan|persetujuan)\b", query.casefold()):
        filters["source_type"] = "knowledge"
    clauses = [{key: value} for key, value in filters.items()]
    where = {"$and": clauses} if len(clauses) > 1 else clauses[0] if clauses else None
    candidate_count = min(collection.count(), max(20, limit * 8))
    vector_ids = []
    if np.any(embedding):
        result = collection.query(query_embeddings=[embedding.tolist()], n_results=candidate_count, where=where,
                                  include=["distances"])
        vector_ids = [chunk_id for chunk_id, distance in zip(result["ids"][0], result["distances"][0])
                      if float(distance) < 1.0]
    lexical_ids = bm25_rank(query, pieces, tokenized, frequencies, average_length, filters, candidate_count)
    fused = Counter()
    for ranking in (vector_ids, lexical_ids):
        for rank, chunk_id in enumerate(ranking, start=1):
            fused[chunk_id] += 1 / (60 + rank)
    by_chunk_id = {piece["chunk_id"]: piece for piece in pieces}
    parent_docs = {doc["source_id"]: doc for doc in corpus()}
    hits = []
    seen = set()
    for chunk_id, fused_score in sorted(fused.items(), key=lambda row: (-row[1], row[0])):
        piece = by_chunk_id[chunk_id]
        source_id = piece["source_id"]
        if source_id in seen:
            continue
        seen.add(source_id)
        # A recipe answer needs every ingredient even when one chunk ranked highest.
        content = parent_docs[source_id]["content"] if piece["source_type"] == "recipe" else piece["content"]
        hits.append({"source_id": source_id, "source_type": piece["source_type"], "content": content,
                     "status": piece.get("status", "synthetic"), "category": piece.get("category", ""),
                     "score": round(min(1.0, fused_score * 61 / 2), 4)})
        if len(hits) == limit:
            break
    return hits

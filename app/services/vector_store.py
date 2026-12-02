from functools import lru_cache
import math

import chromadb

from app.config import get_settings
from app.services.llm import embed_query, iter_embedding_batches


@lru_cache
def collection():
    client = chromadb.PersistentClient(path=str(get_settings().chroma_path))
    return client.get_or_create_collection("research_chunks", metadata={"hnsw:space": "cosine"})


def add_chunks(document_id: str, chunks: list[dict]):
    if not chunks:
        return {"stored": 0, "reused": 0}
    coll = collection()
    stored = reused = 0
    batch_size = max(1, min(100, get_settings().gemini_embedding_batch_size))
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]
        ids = [chunk["id"] for chunk in batch]
        existing = coll.get(ids=ids, include=["documents"])
        existing_by_id = dict(zip(existing["ids"], existing.get("documents") or []))
        to_embed = [chunk for chunk in batch if chunk["id"] not in existing_by_id or existing_by_id[chunk["id"]] != chunk["text"]]
        stale_ids = [chunk["id"] for chunk in batch if chunk["id"] in existing_by_id and existing_by_id[chunk["id"]] != chunk["text"]]
        if stale_ids:
            coll.delete(ids=stale_ids)
        if to_embed:
            # Gemini receives one request per batch; each complete batch is persisted immediately.
            embeddings = next(iter_embedding_batches([chunk["text"] for chunk in to_embed]))[1]
            coll.add(
                ids=[chunk["id"] for chunk in to_embed],
                documents=[chunk["text"] for chunk in to_embed],
                metadatas=[{"document_id": document_id, "filename": chunk["filename"], "page": chunk["page"], "chunk_index": chunk["chunk_index"]} for chunk in to_embed],
                embeddings=embeddings,
            )
            confirmed = coll.get(ids=[chunk["id"] for chunk in to_embed], include=["documents"])
            confirmed_by_id = dict(zip(confirmed["ids"], confirmed.get("documents") or []))
            if any(confirmed_by_id.get(chunk["id"]) != chunk["text"] for chunk in to_embed):
                raise RuntimeError("ChromaDB did not confirm that every embedded chunk was stored.")
            stored += len(to_embed)
        reused += len(batch) - len(to_embed)
    return {"stored": stored, "reused": reused}


def search(query: str, document_ids: list[str] | None = None, top_k: int | None = None) -> list[dict]:
    coll = collection()
    if coll.count() == 0:
        return []
    kwargs = {"query_embeddings": [embed_query(query)], "n_results": min(top_k or get_settings().top_k, coll.count()), "include": ["documents", "metadatas", "distances"]}
    if document_ids:
        kwargs["where"] = {"document_id": {"$in": document_ids}}
    result = coll.query(**kwargs)
    matches = []
    for i, text in enumerate(result["documents"][0]):
        meta = result["metadatas"][0][i]
        matches.append({"text": text, **meta, "distance": result["distances"][0][i]})
    return matches


def search_balanced(query: str, document_ids: list[str], total_top_k: int = 18) -> list[dict]:
    """Retrieve evidence from every selected paper instead of letting one dominate."""
    if not document_ids:
        return []
    per_document = min(8, max(3, math.ceil(total_top_k / len(document_ids))))
    matches = []
    for document_id in dict.fromkeys(document_ids):
        matches.extend(search(query, [document_id], top_k=per_document))
    return sorted(matches, key=lambda item: item["distance"])


def delete_document(document_id: str):
    collection().delete(where={"document_id": document_id})


def chunk_count(document_id: str) -> int:
    return collection().count() if not document_id else len(collection().get(where={"document_id": document_id}, include=[])['ids'])

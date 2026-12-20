"""Minimal OpenSearch + local Ollama RAG chatbot.

Run with: uvicorn app:app --reload --port 8000
"""
from __future__ import annotations

import os
from typing import Any

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from opensearchpy import OpenSearch, helpers

OPENSEARCH_URL = os.getenv("OPENSEARCH_URL", "http://localhost:9200")
OPENSEARCH_INDEX = os.getenv("OPENSEARCH_INDEX", "opspilot_knowledge")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
CHAT_MODEL = os.getenv("OLLAMA_CHAT_MODEL", "llama3.2:3b")
TOP_K = int(os.getenv("TOP_K", "4"))

app = FastAPI(title="OpsPilot Local RAG Chatbot", version="1.0.0")
client = OpenSearch(OPENSEARCH_URL)


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    top_k: int = Field(default=TOP_K, ge=1, le=10)


class IngestRequest(BaseModel):
    documents: list[dict[str, str]]


def embed_text(text: str) -> list[float]:
    """Create an embedding locally through Ollama; no cloud API is used."""
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/embed",
            json={"model": EMBED_MODEL, "input": text},
            timeout=60,
        )
        response.raise_for_status()
        vectors = response.json().get("embeddings", [])
        if not vectors or not vectors[0]:
            raise ValueError("Ollama returned an empty embedding.")
        return vectors[0]
    except (requests.RequestException, ValueError, KeyError) as exc:
        raise RuntimeError(f"Embedding request failed: {exc}") from exc


def generate_answer(question: str, context: str) -> str:
    """Generate a grounded answer using Ollama's OpenAI-compatible endpoint."""
    system = (
        "You are a helpful knowledge-base assistant. Answer using only the "
        "provided context. If the context does not contain the answer, say "
        "you do not have enough information. Do not invent facts. Cite the "
        "provided source titles in square brackets when possible."
    )
    try:
        response = requests.post(
            f"{OLLAMA_URL}/v1/chat/completions",
            json={
                "model": CHAT_MODEL,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
                ],
            },
            timeout=120,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()
    except (requests.RequestException, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Generation request failed: {exc}") from exc


def ensure_index() -> None:
    """Create a cosine-similarity vector index if it does not exist."""
    if client.indices.exists(index=OPENSEARCH_INDEX):
        return
    # nomic-embed-text produces 768-dimensional vectors.
    client.indices.create(
        index=OPENSEARCH_INDEX,
        body={
            "settings": {"index": {"knn": True}},
            "mappings": {
                "properties": {
                    "doc_id": {"type": "keyword"},
                    "title": {"type": "text"},
                    "text": {"type": "text"},
                    "source": {"type": "keyword"},
                    "embedding": {
                        "type": "knn_vector",
                        "dimension": 768,
                        "method": {
                            "name": "hnsw",
                            "space_type": "cosinesimil",
                            "engine": "lucene",
                        },
                    },
                }
            },
        },
    )


def index_documents(documents: list[dict[str, str]]) -> int:
    actions = []
    for i, doc in enumerate(documents):
        title = doc.get("title", "").strip()
        text = doc.get("text", "").strip()
        if not title or not text:
            continue
        vector = embed_text(f"{title}\n{text}")
        actions.append({
            "_index": OPENSEARCH_INDEX,
            "_id": doc.get("id") or f"doc-{i}",
            "_source": {
                "doc_id": doc.get("id") or f"doc-{i}",
                "title": title,
                "text": text,
                "source": doc.get("source", "user-uploaded"),
                "embedding": vector,
            },
        })
    if not actions:
        return 0
    success, _ = helpers.bulk(client, actions, refresh=True)
    return success


@app.on_event("startup")
def startup() -> None:
    try:
        ensure_index()
    except Exception as exc:
        # Keep startup error visible through /health rather than hiding it.
        app.state.startup_error = str(exc)


@app.get("/health")
def health() -> dict[str, Any]:
    try:
        opensearch_ok = client.ping()
        return {
            "status": "ok" if opensearch_ok else "degraded",
            "opensearch": opensearch_ok,
            "index": OPENSEARCH_INDEX,
            "ollama_url": OLLAMA_URL,
            "embedding_model": EMBED_MODEL,
            "generation_model": CHAT_MODEL,
            "startup_error": getattr(app.state, "startup_error", None),
        }
    except Exception as exc:
        return {"status": "degraded", "opensearch": False, "error": str(exc)}


@app.post("/ingest")
def ingest(payload: IngestRequest) -> dict[str, int]:
    try:
        ensure_index()
        count = index_documents(payload.documents)
        return {"indexed": count}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/chat")
def chat(payload: ChatRequest) -> dict[str, Any]:
    try:
        ensure_index()
        query_vector = embed_text(payload.question)
        result = client.search(
            index=OPENSEARCH_INDEX,
            body={
                "size": payload.top_k,
                "query": {
                    "knn": {
                        "embedding": {
                            "vector": query_vector,
                            "k": payload.top_k,
                        }
                    }
                },
                "_source": ["title", "text", "source"],
            },
        )
        hits = result.get("hits", {}).get("hits", [])
        if not hits:
            return {
                "answer": "I could not find relevant information in the knowledge base.",
                "sources": [],
            }
        context_parts = []
        sources = []
        for hit in hits:
            source = hit.get("_source", {})
            title = source.get("title", "Untitled")
            context_parts.append(f"[{title}]\n{source.get('text', '')}")
            sources.append({
                "title": title,
                "source": source.get("source", "unknown"),
                "score": hit.get("_score"),
            })
        answer = generate_answer(payload.question, "\n\n".join(context_parts))
        return {"answer": answer, "sources": sources}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Chat request failed: {exc}") from exc

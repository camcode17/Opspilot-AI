# OpsPilot — OpenSearch + Local Ollama RAG Chatbot

This is a separate assignment implementation inside the existing OpsPilot repository. It does not replace the original Flask workflow application.

## What it does

A user asks a question about the operations knowledge base. The application:
1. Converts the question into an embedding using a locally running Ollama embedding model.
2. Performs vector similarity search against documents stored in OpenSearch.
3. Sends the retrieved passages and the question to a locally running Ollama language model.
4. Returns an answer with the retrieved source titles.

This is Retrieval-Augmented Generation (RAG). OpenSearch stores and retrieves the knowledge documents and their vectors. Ollama runs both models locally. No hosted LLM or embedding API is used.

## Stack

- Python + FastAPI
- OpenSearch 2.17 (vector index / k-NN search)
- Ollama with `nomic-embed-text` (768-dimensional embeddings)
- Ollama with `llama3.2:3b` (answer generation)
- Requests and opensearch-py

## Prerequisites

- Python 3.10+
- Docker Desktop
- Ollama installed and running

## Run locally

### 1. Start OpenSearch

From this directory:

```bash
docker compose up -d
```

Wait until OpenSearch responds at http://localhost:9200.

### 2. Pull local models

In a terminal:

```bash
ollama pull nomic-embed-text
ollama pull llama3.2:3b
```

Ollama normally serves its API at http://localhost:11434.

### 3. Install Python dependencies

Windows PowerShell:

```powershell
cd opensearch-rag
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS/Linux:

```bash
cd opensearch-rag
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 4. Start the API

```bash
uvicorn app:app --reload --port 8000
```

Check http://localhost:8000/health and interactive API docs at http://localhost:8000/docs.

### 5. Index the sample knowledge base

Open a second terminal in this directory (with the virtual environment active):

```bash
python ingest.py
```

The script embeds the sample documents locally and stores their text, metadata, and vectors in OpenSearch.

### 6. Ask a question

```bash
curl -X POST http://localhost:8000/chat -H "Content-Type: application/json" -d "{\"question\":\"What should I do when a task is blocked?\"}"
```

Or use the interactive Swagger UI at http://localhost:8000/docs and submit a POST to `/chat`.

## API

- `GET /health` — checks OpenSearch connectivity and reports configured local models.
- `POST /ingest` — accepts documents with `id`, `title`, `text`, and optional `source`; creates embeddings and indexes them in OpenSearch.
- `POST /chat` — accepts `question` and optional `top_k`; retrieves relevant documents and generates a grounded answer.

Example chat body:

```json
{
  "question": "How should IT handle laptop and account access for a new employee?",
  "top_k": 4
}
```

## Architecture

```
Question
   |
   v
Ollama embedding model (nomic-embed-text)
   |
   v
Question vector
   |
   v
OpenSearch k-NN vector search
   |
   v
Top matching document passages
   |
   v
Prompt + context
   |
   v
Ollama generation model (llama3.2:3b)
   |
   v
Answer + source metadata
```

## Design notes

- Embeddings are generated locally at ingestion and query time using the same embedding model.
- The OpenSearch vector field is configured for 768 dimensions, matching `nomic-embed-text`.
- The chatbot uses the retrieved documents as context and instructs the model to say when the knowledge base does not contain an answer.
- The original OpsPilot app remains unchanged; this assignment lives in its own folder.

## Limitations and next steps

This is a focused local MVP. For production use, add authentication, document-level access control, chunking for long documents, ingestion deduplication/versioning, relevance thresholds, structured logging, and automated evaluation of retrieval and answer quality.

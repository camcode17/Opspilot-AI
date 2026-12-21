

\# OpsPilot - OpenSearch + Local Ollama RAG Chatbot



This is a separate assignment implementation inside the existing OpsPilot repository. It does not replace the original Flask workflow application.



\## What it does



A user asks a question about the operations knowledge base. The application:



1\. Converts the question into an embedding using a locally running Ollama embedding model.

2\. Performs vector similarity search against documents stored in OpenSearch.

3\. Sends the retrieved passages and the question to a locally running Ollama language model.

4\. Returns an answer with the retrieved source titles.



This is Retrieval-Augmented Generation (RAG). OpenSearch stores and retrieves the knowledge documents and their vectors. Ollama runs both models locally. No hosted LLM or embedding API is used.



\## Technology Stack



\- Python + FastAPI

\- OpenSearch 2.17 (vector index / k-NN search)

\- Ollama with `nomic-embed-text` (768-dimensional embeddings)

\- Ollama with `llama3.2:3b` (answer generation)

\- Requests and opensearch-py

\- Pytest and FastAPI TestClient for automated testing



\## Prerequisites



\- Python 3.10+

\- Docker Desktop

\- Ollama installed and running



\## Run locally



\### 1. Start OpenSearch



From this directory:



```bash

docker compose up -d

```



Wait until OpenSearch responds at http://localhost:9200.



\### 2. Pull local models



In a terminal:



```bash

ollama pull nomic-embed-text

ollama pull llama3.2:3b

```



Ollama normally serves its API at http://localhost:11434.



\### 3. Install Python dependencies



Windows PowerShell:



```powershell

py -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

python -m pip install -r requirements.txt

```



macOS/Linux:



```bash

python3 -m venv .venv

source .venv/bin/activate

python -m pip install -r requirements.txt

```



\### 4. Start the API



```bash

python -m uvicorn app:app --reload --port 8000

```



Check http://localhost:8000/health and interactive API docs at http://localhost:8000/docs.



\### 5. Index the sample knowledge base



Open a second terminal in this directory (with the virtual environment active):



```bash

python ingest.py

```



The script embeds the sample documents locally and stores their text, metadata, and vectors in OpenSearch.



\### 6. Ask a question



```bash

curl -X POST http://localhost:8000/chat -H "Content-Type: application/json" -d "{\\"question\\":\\"What should I do when a task is blocked?\\"}"

```



Or use the interactive Swagger UI at http://localhost:8000/docs and submit a POST to `/chat`.



\## API Endpoints



\- `GET /health` - Checks OpenSearch connectivity and reports configured local models.

\- `POST /ingest` - Accepts documents with `id`, `title`, `text`, and optional `source`; creates embeddings and indexes them in OpenSearch.

\- `POST /chat` - Accepts `question` and optional `top\_k`; retrieves relevant documents and generates a grounded answer.



Example chat body:



```json

{

&#x20; "question": "How should IT handle laptop and account access for a new employee?",

&#x20; "top\_k": 4

}

```



\## Automated Tests



The project includes automated tests for:



\- Health endpoint response.

\- Invalid question validation.

\- Successful RAG chat response.

\- Empty document retrieval.

\- Embedding service failure handling.

\- Document ingestion.



Run the tests from the `opensearch-rag` directory:



```bash

python -m pytest tests/test\_app.py -v

```



The tests mock external OpenSearch and Ollama interactions, so they do not require live model calls.



\## Architecture



```text

Question

&#x20;  |

&#x20;  v

Ollama embedding model (nomic-embed-text)

&#x20;  |

&#x20;  v

Question vector

&#x20;  |

&#x20;  v

OpenSearch k-NN vector search

&#x20;  |

&#x20;  v

Top matching document passages

&#x20;  |

&#x20;  v

Prompt + context

&#x20;  |

&#x20;  v

Ollama generation model (llama3.2:3b)

&#x20;  |

&#x20;  v

Answer + source metadata

```



\## Design Notes



\- Embeddings are generated locally at ingestion and query time using the same embedding model.

\- The OpenSearch vector field is configured for 768 dimensions, matching `nomic-embed-text`.

\- The chatbot uses retrieved documents as context and instructs the model to say when the knowledge base does not contain an answer.

\- The original OpsPilot app remains unchanged; this assignment lives in its own folder.



\## Limitations and Future Improvements



This is a focused local MVP. Potential production improvements include authentication, document-level access control, chunking for long documents, ingestion deduplication and versioning, relevance thresholds, structured logging, and automated evaluation of retrieval and answer quality.




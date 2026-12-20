# OpsPilot — AI-powered business operations assistant

OpsPilot is a lightweight operations inbox for small teams. It turns plain-language work requests into prioritised, owned and trackable tasks. A human reviews AI recommendations before a task is created.

## Problem
Small teams coordinate work through chats, emails and spreadsheets. Requests lose ownership, deadlines become hard to see, and managers manually chase updates.

## MVP solution
Capture a request, analyse it, review suggested priority/team/owner/next steps, then track its status from one dashboard.

## Features
- Operations dashboard with total, open, critical and blocked counts.
- Request intake with title, description and optional due date.
- AI-assisted triage through Groq API when configured.
- Transparent keyword-based fallback when no API key is configured or the API is unavailable.
- Human review: recommendations are advisory and are shown for review before the user saves a task.
- Workflow status tracking: New, In Progress, Blocked and Done.
- Seeded example requests and attention signals.

## Tech stack
- Python 3.10+
- Flask REST endpoints
- HTML, CSS and vanilla JavaScript
- SQLite
- Optional Groq Chat Completions API (default model: llama-3.3-70b-versatile)
- pytest

## Project structure
```
Opspilot-AI/
├── app.py                 # Flask API, triage logic and SQLite persistence
├── requirements.txt       # Python dependencies
├── .env.example           # Optional Groq configuration template
├── .gitignore
├── README.md
├── DEMO_SCRIPT.md         # Short walkthrough for the demo recording
├── templates/
│   └── index.html         # Responsive UI, styling and browser interactions
└── tests/
    └── test_app.py        # API and workflow tests
```

## Setup and run

### 1. Clone the public repository
```bash
git clone https://github.com/camcode17/Opspilot-AI.git
cd Opspilot-AI
```

### 2. Create and activate a virtual environment

**Windows PowerShell:**
```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python app.py
```

Open http://127.0.0.1:5000. The app creates and seeds its SQLite database on first run. Groq is optional; leave GROQ_API_KEY blank to use the local rules engine.

To enable Groq, add your key to the local .env file. Never commit .env or publish API keys.

## Tests
```bash
pytest -q
```

## API
| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | Health and AI mode |
| GET | /api/dashboard | Tasks and metrics |
| POST | /api/analyse | Analyse a request without saving |
| POST | /api/tasks | Create a task |
| PATCH | /api/tasks/<id> | Update status, priority, owner or department |
| DELETE | /api/tasks/<id> | Delete a task |

## Architecture
Browser UI → Flask API → (Groq API if configured, otherwise local rules) → SQLite → Dashboard.

## Demo video
**Video link:** (https://youtu.be/iY71G1yPiQM)

## Known limitations
- Local, single-user MVP; authentication, roles and multi-tenant isolation are not implemented.
- SQLite is intended for a demo/local MVP, not high-concurrency production use.
- Fallback triage is keyword-based and is not a substitute for operational judgement.
- Groq requires internet access and is subject to service availability and account limits.
- Owner recommendations are team/role suggestions, not directory-backed assignments.
- No notifications, cloud sync or external business-data integrations.

## References and AI tools
- Groq API: https://console.groq.com/docs/quickstart
- Flask: https://flask.palletsprojects.com/
- SQLite: https://www.sqlite.org/docs.html
- Python: https://docs.python.org/3/
- pytest: https://docs.pytest.org/
- ChatGPT was used for AI-assisted development and documentation; the author should review and understand the submitted implementation.
- No external datasets or pretrained model files are bundled.

## Inspiration
The concept is a focused operations-request workflow inspired by the workflow automation category represented by Workflow86 (https://www.ycombinator.com/companies/workflow86). OpsPilot is an independent MVP and does not claim to reproduce Workflow86's product.

## Deployment
Not deployed in this MVP. Run locally using the instructions above.
## CloudCosmos Assignment: OpenSearch + Local Ollama RAG Chatbot

A separate implementation of the take-home assignment is available in [`opensearch-rag/`](opensearch-rag/README.md). It uses FastAPI, OpenSearch vector search, and locally running Ollama models for embeddings (`nomic-embed-text`) and generation (`llama3.2:3b`). See that folder's README for setup and run instructions. The original OpsPilot Flask application remains unchanged.

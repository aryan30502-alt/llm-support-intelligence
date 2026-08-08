# Zycus AI Support Tools

An AI-powered internal support and Technical Account Manager (TAM) tooling system designed to intelligently process support tickets, automatically retrieve knowledge-base articles, draft responses, and proactively identify at-risk accounts through temporal ticket analysis.

## What This Project Does

This system operates in two core modes:
- **Reactive Ticket Triage**: Evaluates raw support tickets in real-time, classifies the product area and issue category, assigns a P1-P4 urgency score, retrieves the most relevant knowledge-base documentation (RAG), and generates a draft response for the support engineer.
- **Proactive TAM Account Health Summarisation**: Analyzes the last 90 days of an account's ticket history to flag operational risks, extract explicit churn signals with verbatim customer quotes, and generate actionable executive summaries and talking points for the TAM's upcoming Quarterly Business Review (QBR).

## Architecture

The system is built on a lightweight, deterministic pipeline:

**Ticket Triage Pipeline**
Raw Ticket → Pydantic Structured Input → FAISS Vector Retrieval (RAG) → LLM Classification & Reasoning → Pydantic Structured Output Validation → API Response

**TAM Account Brief Pipeline**
Account ID → Account Summary Lookup → Temporal Ticket Filtering (90-day window) → LLM Risk & Churn Extraction → Pydantic Structured Output Validation → API Response

## Features

- Fully isolated, deterministic 90-day time-window filtering.
- Localized RAG using `sentence-transformers` and `faiss-cpu` (no external vector DB required).
- Programmatic LLM-as-a-judge evaluation harness testing 12 discrete scenarios, including adversarial inputs.
- Highly constrained prompt engineering to prevent false-positive churn flags on generic escalation tickets.
- Streamlit UI for non-technical stakeholders.
- FastAPI REST endpoints for programmatic access.

## Tech Stack

- Python 3.10+
- Groq (`llama-3.1-8b-instant`)
- FAISS & Sentence-Transformers (RAG)
- FastAPI (REST API)
- Streamlit (UI)
- Pydantic (Structured JSON Output)

## Project Structure

```
zycus-ai-intern/
├── data/                  # Synthetic mock dataset
├── knowledge-base/        # Markdown KB articles
├── prompts/               # Centralized prompt templates
├── src/
│   ├── api.py             # FastAPI implementation
│   ├── data_loader.py     # Deterministic dataset parsing
│   ├── retriever.py       # FAISS RAG implementation
│   ├── tam_brief.py       # Task 2 business logic
│   └── triage.py          # Task 1 business logic
├── tests/
│   ├── eval_harness.py    # Automated LLM-as-a-judge tests
│   └── test_determinism.py# Reproducibility verification
├── app.py                 # Streamlit UI
├── requirements.txt       # Dependencies
└── DESIGN_NOTE.md         # Architecture and scaling decisions
```

## Setup & Installation

Clone the repository and navigate to the project directory:

```bash
git clone <repository_url>
cd zycus-ai-intern
```

Create and activate a virtual environment:

```bash
python -m venv venv

# On Windows:
.\venv\Scripts\Activate.ps1

# On Linux/macOS:
source venv/bin/activate
```

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Set up your environment variables:

```bash
cp .env.example .env
```
Edit `.env` and add your valid `GROQ_API_KEY`. (Never commit your `.env` file).

## Running the Project

### 1. Streamlit Dashboard (UI)
Launch the interactive dashboard for TAMs and Support Engineers:
```bash
streamlit run app.py
```
Navigate to `http://localhost:8501`.

### 2. FastAPI Server (REST endpoints)
Start the API backend:
```bash
uvicorn src.api:app
```
Navigate to `http://127.0.0.1:8000/docs` to test the endpoints via Swagger UI.

### 3. Evaluation Harness
Run the automated test suite to verify classification, RAG retrieval, and JSON parsing:
```bash
python -m tests.eval_harness
```
Results will be saved to `eval_report.json`.

## Security

- **Environment Variables**: Managed securely via `python-dotenv`. The `.env` file is heavily `.gitignore`'d, ensuring no credentials are ever committed.
- **Data Sandboxing**: The system only processes data originating from the provided synthetic dataset. No external web scraping or 3rd-party factual APIs are leveraged, ensuring no data poisoning.
- **Prompt Injection**: LLM prompts strictly segregate system instructions from user ticket payloads via JSON stringification, minimizing injection risk.

## Limitations

- **LLM Rate Limiting**: The free tier of the Groq API enforces strict Tokens-Per-Day (TPD) and Requests-Per-Minute (RPM) limits. The codebase defaults to `llama-3.1-8b-instant` to avoid quota exhaustion during evaluation.
- **Synthetic Data Constraints**: The deterministic 90-day lookback window is anchored to the maximum timestamp found within `tickets.json` rather than `datetime.now()` to ensure the tests never silently age out.

## Future Improvements

- **Streaming Output**: Implementing `stream=True` in the Groq client to reduce perceived latency on the Triage draft response generation.
- **Caching**: Implementing Redis or simple LRU caching on the `/account/{id}/brief` endpoint since account histories rarely change second-by-second.
- **Scalable Retrieval**: Migrating from in-memory FAISS to a persistent vector database (e.g., Pinecone or pgvector) to handle millions of KB articles across horizontal replicas.

## Assignment Coverage

| Requirement | Implementation | Status |
| :--- | :--- | :--- |
| Task 1: Triage Agent | Implemented in `src/triage.py` & `api.py`. Classifies P1-P4, recommends team, uses RAG for KB. | Complete |
| Task 2: TAM Brief | Implemented in `src/tam_brief.py`. Extracts churn, calculates 90-day window, flags risks. | Complete |
| Task 3: Evaluation | Implemented in `tests/eval_harness.py`. 12 tests spanning T1/T2, including adversarial. | Complete |
| Task 4: Design Note | Provided in `DESIGN_NOTE.md`. Covers PII, scaling, latency, and failures. | Complete |
| Clean Install | Requirements pinned, venv installation verified. | Complete |
| Dataset Compliance | Strictly uses `tickets.json`, `accounts.json`, and the local KB folder. | Complete |
| UI/API | Streamlit and FastAPI both fully implemented. | Complete |

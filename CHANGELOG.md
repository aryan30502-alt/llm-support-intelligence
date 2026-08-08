# Changelog

All notable changes to this project will be documented in this file.

## [1.0.0] - 2026-08-08

### Added
- Complete Ticket Triage pipeline (Task 1) with localized RAG (FAISS + Sentence-Transformers).
- Proactive TAM Account Brief pipeline (Task 2) with deterministic 90-day time-window filtering.
- Automated LLM-as-a-judge evaluation harness testing 12 distinct edge cases.
- Pydantic structured output enforcement.
- Streamlit UI Dashboard (`app.py`).
- FastAPI REST endpoints (`src/api.py`).
- Strict prompt guarding to differentiate between operational escalations and true churn threats.
- comprehensive `DESIGN_NOTE.md` covering enterprise failure modes and scaling limitations.

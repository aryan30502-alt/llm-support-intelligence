# Design Note: AI for Technical Support & TAM Teams

This document details the architectural decisions and trade-offs considered when designing this system for a production environment.

## 1. Top 3 Production Failure Modes

**Failure Mode A: LLM API Timeout or Rate Limiting**
- **Detection**: Monitoring HTTP 429 (Too Many Requests) or 504 (Gateway Timeout) response codes from the Groq API endpoint. APM tools (e.g., Datadog) should trigger alerts when error rates exceed 1%.
- **Mitigation**: Implement an exponential backoff retry mechanism (using libraries like `tenacity`). If the primary model (e.g., `llama-3.3-70b-versatile`) fails persistently, gracefully degrade to a faster fallback model (e.g., `llama-3.1-8b-instant`). For async workflows, queue the request in a dead-letter queue (DLQ) for later processing.

**Failure Mode B: RAG Hallucination or Context Poisoning**
- **Detection**: Implement a secondary evaluation LLM (or use the existing `eval_harness.py` logic in a shadow testing environment) to flag when the drafted response contains entities or URLs not present in the retrieved KB document.
- **Mitigation**: Strictly constrain the LLM via the system prompt to *only* use provided context. Set `temperature=0` to reduce creative variance. Limit the FAISS retriever to return only the Top-K=1 most highly correlated document, minimizing the risk of conflicting information entering the context window.

**Failure Mode C: Malformed JSON Output**
- **Detection**: Pydantic validation fails during the `model_validate_json` step, throwing a `ValidationError` when the LLM outputs conversational text instead of raw JSON.
- **Mitigation**: Utilize the Groq API's native JSON mode (`response_format={"type": "json_object"}`). In severe cases where the schema is repeatedly broken, wrap the generation call in a validation loop that feeds the error back to the LLM for self-correction up to 3 times before returning a structured fallback error object to the UI.

## 2. Latency vs Quality Trade-off

A concrete trade-off exists between the depth of RAG retrieval/reasoning and the Time-to-First-Byte (TTFB) experienced by the support engineer.
- Currently, using a 70B parameter model guarantees high-quality, nuanced draft responses but introduces higher latency compared to an 8B model.
- **If Latency is the Hard Constraint**: We would switch the default model to `llama-3.1-8b-instant`, pre-compute FAISS embeddings asynchronously rather than dynamically, and implement **streaming output**. Streaming allows the support engineer to begin reading the draft response immediately, drastically reducing perceived latency even if total generation time remains similar. 

## 3. PII and Data Sensitivity

Enterprise support tickets inherently contain Personally Identifiable Information (PII) and sensitive operational data.
- **Handling PII**: Before any ticket data is transmitted to an external LLM API, it must pass through a local scrubbing layer (e.g., using Microsoft Presidio) to redact emails, IP addresses, and authorization tokens.
- **Preventing Leakage**: We ensure sensitive data is not leaked to external APIs by strictly utilizing enterprise-grade models with zero-data-retention agreements (where the vendor guarantees API inputs are not used for model training). Furthermore, the RAG vector store (FAISS) is hosted entirely within the trusted VPC network, ensuring proprietary KB documents are never exposed to the public internet during the embedding search phase.

## 4. 10x Scaling

If ticket volume increases 10x, the current architecture will experience bottlenecks in two specific areas:
- **What Breaks First**: The in-memory FAISS vector store. Loading the entire index into RAM on a single application node works for 500 tickets, but at 10x scale, memory consumption and search latency will degrade. Secondly, synchronous API endpoints will exhaust worker threads, leading to 503 Service Unavailable errors.
- **Resolution**: 
  1. Migrate the vector store from local FAISS to a distributed, scalable database like Pinecone, Milvus, or PostgreSQL with `pgvector`.
  2. Decouple the architecture by introducing a message broker (e.g., Kafka or RabbitMQ) and Celery workers. The FastAPI endpoints will instantly acknowledge receipt of the ticket (HTTP 202) and push the triage task to a queue, allowing background workers to scale horizontally and process tickets asynchronously without blocking the main web server.

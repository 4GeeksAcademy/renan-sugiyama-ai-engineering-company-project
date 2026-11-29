# Nexova RAG Design

## RAG process

The implementation uses the repository's four explicit RAG responsibilities without an orchestration framework:

1. `data/process/rag.py` loads the four Nexova Markdown documents from `docs/company-knowledge-base/`.
2. `setup()` parses them into complete semantic sections and applies consistent normalization.
3. `embed()` sends each chunk or query to the dedicated embeddings model.
4. The chunk vectors and metadata are upserted into Qdrant collection `nexova_knowledge`.
5. `data/pipelines/rag.py::retrieve()` embeds the question, searches the collection for `k` neighbors, and filters hits below `min_score`.
6. `generate_answer()` receives only surviving payload dictionaries and assembles a prompt for the dedicated chat model.
7. `query()` composes retrieval and generation. The FastAPI route calls only `query()`.
8. The API returns only `{"answer":"..."}`; raw Qdrant objects, chunk lists, and scores are never serialized.

```mermaid
flowchart LR
    A[Four Nexova Markdown documents] --> B[setup and semantic chunking]
    B --> C[Dedicated embedding model]
    C --> D[Qdrant nexova_knowledge]
    E[Question] --> F[Same embed function]
    F --> G[retrieve and minimum-score filter]
    D --> G
    G --> H[generate_answer prompt]
    H --> I[Dedicated generation model]
    I --> J[Final answer JSON]
```

## Source and payload contract

The corpus is limited to:

- `nexova-service-lines.en.md`, mapped to `source_document: service-lines`
- `nexova-pricing-model.en.md`, mapped to `source_document: pricing-model`
- `nexova-hiring-process-sla.en.md`, mapped to `source_document: hiring-process-sla`
- `nexova-objection-handling.en.md`, mapped to `source_document: objection-handling`

Every payload contains:

- `company: nexova`
- `source_document`
- `section`
- `language: en`
- `chunk_index`
- `text`

## Chunking strategy

Chunking is semantic rather than fixed-size. Each Markdown source is divided into complete business units, with no sentence or commercial rule split across chunks:

- Service lines: 4 chunks. The executive, support outsourcing, training, and contracting-independence units remain separate and complete.
- Pricing model: 3 chunks. Each business line retains its full fee, billing, cancellation, or quotation rule.
- Hiring process SLA: 5 chunks. Executive, managerial, technical, escalation, and restrictive-geography units are isolated while preserving timing caveats.
- Objection handling: 4 chunks. Each objection is paired with its complete suggested response and approval or transparency condition.

The implementation currently produces 16 chunks. This heading-independent manual strategy fits the small fixed corpus because it avoids arbitrary character boundaries and preserves commercial conditions in one retrievable unit.

## Embedding and Qdrant practices

- Embeddings model: `madrid-spain/openrouter/perplexity/pplx-embed-v1-0.6b`
- Generation model: `madrid-spain/openrouter/deepseek/deepseek-v4-flash`
- The model IDs are distinct and the provider APIs are also separate.
- Environment values are read from `.env.local`: `EMBEDDING_MODEL`, `EMBEDDING_API_KEY`, `EMBEDDING_BASE_URL`, `GENERATION_MODEL`, `GENERATION_API_KEY`, and `GENERATION_BASE_URL`.
- Qdrant runs locally at `http://localhost:6333` and collection name is `nexova_knowledge`.
- The live embedding dimension is 1024.
- Qdrant distance metric: cosine.
- Text is stripped and line breaks are normalized before embedding. Numbers, percentages, USD amounts, schedules, and guarantee wording are preserved.
- The same `embed()` function and preprocessing are used for index chunks and query text.
- Setup is idempotent through clear-and-reload: collection `nexova_knowledge` is recreated deterministically on every setup run, followed by 16 point upserts.

## Retrieval threshold

The public pipeline default is `k = 5` and `min_score = 0.45`. Retrieval asks Qdrant for at most five points, excludes every score below 0.45, and may return fewer than five payloads.

The 0.45 threshold was used with the first measured live retrieval set. Against the 12-question gold set, 11 of 12 correct chunks were present in the top 3:

- Recall@3: `91.67%`
- Threshold: `0.45`
- Evaluated questions: `12`
- Indexed points: `16`

This meets the BRIEFING requirement of at least 80%. Re-tune if the corpus or embedding model changes.

## Generation policy

`generate_answer()` is separate from `retrieve()` so it can be reused independently. The prompt:

- addresses Nexova SDRs and account managers;
- uses only retrieved payload text;
- states that the knowledge base lacks sufficient information when no context survives;
- preserves 22%, 30/30/40, 6-month, average-delivery, and USD facts exactly;
- rejects discounts below 22% and defers approval to Marcos Ibáñez;
- defers alternative payment schedules to Finance and the commercial relationship condition;
- keeps competitor-client handling transparent.

## Local commands

```bash
# Start local Qdrant
TELEMETRY_POSTGRES_PASSWORD=local-validation \
TELEMETRY_OWNER_PASSWORD=local-validation \
TELEMETRY_INGEST_PASSWORD=local-validation \
docker compose up -d qdrant

# Index or recreate Nexova knowledge
uv run python -c "from data.process.rag import setup; print(setup())"

# Run mocked pipeline tests
uv run python -m pytest tests/pipelines/test_rag.py -q

# Run retrieval evaluation
uv run python -m data.eval.evaluate_rag

# Start API
PYTHONPATH=. uv run uvicorn main:app --app-dir services/knowledge-api --host 127.0.0.1 --port 8006

# Start UI
npm --prefix uis/backoffice/knowledge-assistant run dev
```

Open the UI at `http://localhost:3002` and the API health endpoint at `http://localhost:8006/health`. The root `start-all.sh` runner starts Qdrant, indexes Nexova knowledge, launches the API, and launches this UI.

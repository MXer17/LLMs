# LocalAI

LocalAI is a collection of local AI engineering projects. The active application is the [Document Assistant](projects/document-assistant/). It answers questions about uploaded PDFs and cites a filename and PDF page when it can trace the supporting quote to a single source.

## Architecture

The application has two paths. **Ingestion** prepares searchable passages once per document. **Chat** retrieves relevant passages for each question and asks a local model to answer from that evidence.

```mermaid
flowchart TD
    UI["Streamlit · localhost:8501"] -->|HTTP| API["FastAPI · localhost:8000"]
    CLI["Batch CLI · ingest_pdfs.py"] --> Store
    API -->|Upload| Store["Shared ingestion service"]
    Store -->|Original file| Disk["uploads/ · UUID filenames"]
    Store -->|PDF| Parse["Docling · page text and tables"]
    Parse --> Split["Page-aware chunking"]
    Split -->|Batch of up to 32| Embed["Nomic · passage embeddings"]
    Embed -->|768-dimensional vectors| Write["Commit document and chunks"]
    Write --> DB[("PostgreSQL 17 + pgvector · Docker")]
    API -->|Question and optional filters| Rewrite["Qwen · search rewrites"]
    Rewrite --> Query["Nomic · query embeddings"]
    Query --> Search["Filtered vector and full-text searches"]
    Rewrite -->|Search terms| Search
    DB -->|Ranked passages| Search
    Search --> Fuse["Reciprocal Rank Fusion · top 15"]
    Fuse --> Context["Optional reranking and distance filter"]
    Context --> Answer["Qwen · answer and supporting quote"]
    Answer --> Check["Python · verify quote and attach citation"]
    Check -->|Answer or abstention| API
```

Ollama serves both models locally on port 11434. The default chat model is `qwen3.5:9b`. Docling uses its own local models, with automatic accelerator selection. Its first conversion may download model weights. The database runs in Docker, while the API, UI and importer run on the host.

### How a PDF becomes searchable

1. [FastAPI](projects/document-assistant/app/main.py) accepts individual uploads. The [batch importer](projects/document-assistant/ingest_pdfs.py) reads a directory directly, so it can run without the API or UI. Both call [the same storage service](projects/document-assistant/app/services/ingestion.py).
2. [Docling](projects/document-assistant/app/services/docling_pdf.py) extracts text and table cells with page provenance. [The chunker](projects/document-assistant/app/services/document_processor.py) keeps passages on a single page, targets 1,200 characters with 200 characters of prose overlap, and repeats table headers across chunks. Oversized rows fall back to text splitting.
3. Ollama embeds the chunks using `nomic-embed-text`, the same model used for questions. The importer then writes the document and all its vectors in one PostgreSQL transaction. A failed write rolls back that document. Cleanup of the separate file copy is best effort.

The [database schema](infrastructure/databases/init.sql) links each `documents` record to many `document_chunks` rows. A chunk is unique within a document by its index. Deleting the parent cascades to its chunks. The original PDF stays on disk until deletion.

**Current limits.** The file size limit is 25 MiB. OCR is disabled, so use PDFs with selectable text. The API stores DOCX and TXT uploads without indexing them. Changing parsers only affects future imports. Existing vectors retain their original extraction format.

### How a question becomes a cited answer

1. The UI sends the current question and optional document IDs and one-based PDF page. A year in the question does not restrict filing dates. Later filings can report earlier years.
2. [Query rewriting](projects/document-assistant/app/services/query_rewriter.py) keeps the original question and adds up to three alternatives. For each query, [PostgreSQL search](projects/document-assistant/app/services/postgres_vector_store.py) applies the same filters before selecting up to ten cosine-distance matches and ten English full-text matches.
3. [Retrieval](projects/document-assistant/app/services/retrieval.py) combines the lists by adding `1 / (60 + rank)` for each appearance of a chunk. This lets the two methods vote using positions even though their raw scores have different scales.
4. The best 15 candidates can be reordered by the [local reranker](projects/document-assistant/app/services/reranker.py), disabled by default. Passages with a best cosine distance above 0.60 are excluded.
5. [Answer generation](projects/document-assistant/app/services/rag.py) requests an answer and a continuous quote. Python normalizes whitespace and checks the quote against the passages. If there is no evidence or the quote cannot identify one filename and page, the assistant abstains. Matching a quote verifies its location. It cannot guarantee the model interpreted the quote correctly.

## Run locally

Use PowerShell from the repository root. The tested environment uses Windows, Python 3.14, Docker Desktop and Ollama.

1. For a new installation, copy [the Compose example](infrastructure/docker/.env.example) to `infrastructure/docker/.env` and set a private `POSTGRES_PASSWORD`. Start the database and apply the schema once PostgreSQL is healthy.

   ```powershell
   docker compose -f infrastructure/docker/docker-compose.yml up -d
   docker compose -f infrastructure/docker/docker-compose.yml ps
   Get-Content -Raw infrastructure/databases/init.sql | docker exec -i localai-postgres psql -v ON_ERROR_STOP=1 -U localai -d localai
   ```

2. In `projects/document-assistant/.env`, set `DATABASE_URL` to `postgresql://localai:<url-encoded-password>@localhost:5432/localai`. Keep both environment files out of Git. [Settings](projects/document-assistant/app/config.py) also accept `OLLAMA_BASE_URL`, `CHAT_MODEL`, `EMBEDDING_MODEL` and `RERANKER_ENABLED`.

3. Prepare the local models and Python environment. For the tested NVIDIA setup, run the optional CUDA installation command after activating the environment.

   ```powershell
   ollama pull qwen3.5:9b
   ollama pull nomic-embed-text
   Set-Location projects/document-assistant
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   # Optional for the tested RTX 5080 setup
   python -m pip install --index-url https://download.pytorch.org/whl/cu130 torch==2.14.1+cu130 torchvision==0.29.1+cu130
   python -m pip install -r requirements.txt
   python -m pip install streamlit
   python -m uvicorn app.main:app --reload
   ```

4. In a second terminal, enter `projects/document-assistant`, activate the environment and run `python -m streamlit run ui.py`. Open [the assistant](http://localhost:8501) or [the API documentation](http://localhost:8000/docs).

The API exposes `GET /`, `POST /chat`, `GET /documents`, `POST /documents` and `DELETE /documents/{document_id}`. This is a local development setup. The API has no authentication and the Compose file publishes port 5432 on all host interfaces.

## Batch ingestion and evaluation

Run commands below from the activated application directory. Preview a batch with `python -m ingest_pdfs <folder> --limit 10`. The CLI checks SHA-256 hashes against stored PDFs and earlier files in the batch. It skips duplicates and reports filename conflicts. Writing requires both `--apply` and a positive `--limit`. Run one importer at a time. Use `--only` with explicit filenames to resume the same selection without advancing to other files.

The [parser benchmark](projects/document-assistant/benchmark_parsers.py) reads complete 3M annual reports for 2016, 2018 and 2019. With the models cached and FinanceBench in the local project layout, run each parser separately so they do not compete for resources.

```powershell
$env:HF_HUB_OFFLINE = '1'
$pdfs = '../../datasets/datasets/financebench/pdfs'
python -m benchmark_parsers docling $pdfs
python -m benchmark_parsers pymupdf $pdfs
```

The benchmark excludes a warm-up page, embedding and database writes. It checks five known financial rows with their years, units and pages. GPU samples cover the entire device. Use [the FinanceBench evaluator](projects/document-assistant/evaluate_financebench.py) separately to measure retrieval and answer behavior against the indexed corpus.

### Warm parser comparison

One run on a Windows workstation with 20 logical processors and an RTX 5080 produced the following results across the three reports.

| Parser | Elapsed | Average process CPU | Average device GPU | Chunks | Verified rows |
|---|---:|---:|---:|---:|---:|
| Docling | 176.79 s | 39.2% | 28.0% | 2,553 | 5/5 |
| PyMuPDF | 115.94 s | 92.8% | 1.3% | 2,242 | 5/5 |

Docling left more CPU capacity available while PyMuPDF finished sooner. The row checks cover selected financial evidence only. Docling warned about dropped cells, and the current adapter omitted three pages classified as document indexes in the 2016 report. See the [project notes](PROJECT_CONTEXT.md) for the coverage check.

See [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) for experiment results, limitations and the roadmap.

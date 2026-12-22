# LocalAI — Project Context

## Objective
Build five local AI applications while learning production-minded AI engineering. The developer has Java, C#, enterprise automation and RPA experience and is learning Python and AI application architecture. Work incrementally, explaining decisions and testing each milestone.

## Projects
1. Document Assistant — active; local RAG, PostgreSQL/pgvector migration working, retrieval improvements underway.
2. AI Voice Receptionist — planned; speech recognition, synthesis, conversational workflows.
3. AI Invoice Processing — planned; OCR, structured extraction, validation.
4. AI Research Assistant — planned; retrieval, tool use, agent orchestration, citations.
5. AI Evaluation Platform — planned; datasets, retrieval and answer metrics, regression testing, observability.

## Environment
- Windows 11, PowerShell, VS Code, Python 3.14, RTX 5080 (16 GB VRAM), 32 GB RAM.
- Repository: `C:\Users\nickh\GitHub\LLMs\LocalAI`; GitHub `https://github.com/MXer17/LLMs.git`, branch master.
- Last confirmed pushed MVP commit: `72ab301 Build local Rag document assistant`. Later changes may be uncommitted; inspect git status.
- Ollama runs natively at http://localhost:11434. Current chat model: `qwen3.5:9b` (configured and installed). Embeddings: `nomic-embed-text` (768 dimensions). Earlier experiments used `qwen3:8b`.
- Docker Desktop Linux engine; Open WebUI at http://localhost:3000.
- PostgreSQL 17 with pgvector in Docker container `localai-postgres`, port 5432, database/user `localai`. Connection string in project `.env` (do not expose credentials).
- FastAPI at http://localhost:8000; Streamlit at http://localhost:8501.
- Project directory: `projects/document-assistant`.
- Activate environment from project directory: `.\.venv\Scripts\Activate.ps1`.
- Backend: `python -m uvicorn app.main:app --reload`.
- UI in separate activated terminal: `python -m streamlit run ui.py`.
- Docker Compose: `infrastructure/docker/docker-compose.yml`; database schema: `infrastructure/databases/init.sql`.
- Dependencies include fastapi, uvicorn, ollama, pymupdf, chromadb (legacy), python-multipart, pydantic-settings, streamlit, requests, psycopg[binary], pgvector, numpy.

## Repository layout
Root folders: projects/, shared/, infrastructure/, experiments/, documentation/, datasets/ (some may not yet exist). Keep datasets, virtual environments, uploads, local databases and secrets out of Git.

## Document Assistant architecture
- `app/config.py`: Pydantic settings, Ollama URL, chat and embedding models, database_url loaded from `.env` relative to working directory.
- `app/main.py`: FastAPI endpoints GET /, POST /chat, GET/POST /documents, DELETE /documents/{id}. Upload limit 25 MB, UUID filenames, PDF indexing, cleanup on failure. DOCX/TXT currently accepted but not indexed.
- `app/services/llm.py`: Ollama client, `generate_response(prompt)` calls Qwen chat and returns message content. The API health response supplies the configured model name to Streamlit.
- `app/services/ingestion.py`: shared storage for HTTP uploads and the batch CLI. Embeds before opening the PostgreSQL transaction and commits document metadata and all vectors together. Filesystem cleanup is best effort.
- `app/services/document_processor.py`: Docling page extraction via `docling_pdf.py`, prose chunks of 1200 with 200 overlap, repeated Markdown table headers, metadata document_name/page/chunk_index. PyMuPDF remains for comparison tests.
- `app/services/database.py`: context-managed psycopg connection with dict_row and register_vector.
- `app/services/document_repository.py`: add/get/list/delete documents and update status.
- `app/services/postgres_vector_store.py`: `create_embeddings(texts, batch_size=32)`, `add_chunks(chunks, document_id)`, `search_chunks(question, limit=5)`. Cosine distance via `<=>`, joins document metadata. Returns dictionaries with text, distance and metadata (document_id, document_name, page, chunk_index).
- `app/services/vector_store.py`: old Chroma implementation, retained temporarily.
- `app/services/rag.py`: uses the top 15 fused results from retrieval.py, filters best distance <=0.60, and requests JSON with an answer and a verbatim quote. Python matches whitespace-normalized text to one filename/page pair and supplies the citation. Missing or ambiguous evidence triggers abstention.
- `ui.py`: Streamlit upload/list/delete/chat with document and PDF page controls. Chat history not sent to backend yet.
- `app/services/query_rewriter.py`: latest confirmed implementation `generate_search_queries(question)` prompts Qwen for JSON array of three alternative queries (keyword, synonyms, formal terminology), prepends original, deduplicates, falls back to original on invalid JSON. Tested successfully.

## Database schema
`documents`: UUID id PK, name, stored_name, size, status, uploaded_at.
`document_chunks`: bigint identity PK, document_id UUID FK ON DELETE CASCADE, chunk_index, page_number, content, embedding VECTOR(768), UNIQUE(document_id, chunk_index).
Extension vector enabled. No HNSW index yet. Original Chroma documents not migrated; old files may remain on disk.

## Confirmed tests and findings
- Original Chroma MVP correctly answered NIST AI RMF questions and refused unrelated capital-of-France question; fictional Orchard PDF also worked.
- PostgreSQL connection, document CRUD, vector insertion/search/cascade deletion tests passed.
- Large embedding requests caused Ollama runner connection errors; batching at 32 resolved observed upload failures.
- FinanceBench cloned into `datasets/financebench`, 368 PDFs. Only five indexed so far: 3M 2015 (647 chunks), 2016 (795), 2017 (676), 2018 (662), 2019 (745). Total 3525 chunks, database about 30 MB.
- Original question: “What was 3M's total revenue in 2016?” Top 10 vector results missed annual revenue despite all passing 0.60 cutoff. Top irrelevant distance 0.1997.
- “What were 3M's total net sales in 2016?” also missed answer in top five.
- “3M 2016 annual consolidated net sales” retrieved correct evidence at rank 1, distance 0.2488: `3M_2017_10K.pdf`, PDF page 135, annual 2016 net sales 30,109 million USD ($30.109 billion).
- “2016 consolidated statement of income net sales” retrieved same evidence at rank 4; table of contents ranked higher.
- Important: distance is not proof of answer relevance. Later filings can contain valid historical evidence; don't blindly filter by filing year.
- Single-query rewriting was too conservative. Multi-query generation now produces original plus three alternatives. Confirmed revenue alternatives: `3M total revenue 2016`, `3M 2016 annual consolidated net sales`, `3M 2016 financial statement consolidated revenue`. Other tested questions: business segments, employee count, risks, capital of France. All returned sensible variations.

## Step 31 — Multi-query retrieval with Reciprocal Rank Fusion (verified, awaiting review)
Both files already existed. On 2026-12-19 the project venv ran `test_multi_query_retrieval.py` successfully with local services after the sandbox could not reach Ollama. The original question plus `3M total revenue 2016`, `3M 2016 annual consolidated net sales` and `3M 2016 income statement total revenue` returned 15 fused results. The known 2016 annual net sales evidence (30,109 million USD, `3M_2017_10K.pdf`, page 135) ranked **7th**. A top-five cutoff would miss it. This question appears in the rewrite prompt as an example, so this run does not establish general performance.

An in-memory mock check passed for query limits, chunk identity, one-based scoring, matched queries, minimum distance, ordering and truncation. No application changes or reindexing. Review the context cutoff before integration.

Verified behavior of `retrieve_documents(question, results_per_query=10, final_limit=15, rrf_k=60)`:
1. Call `generate_search_queries(question)`.
2. Search each query with `search_chunks(query, limit=results_per_query)`.
3. Deduplicate by tuple (document_id, chunk_index).
4. Accumulate RRF score `1 / (rrf_k + rank)` for each occurrence, ranks starting at 1.
5. Preserve result text/metadata, matched_queries list, minimum observed distance (diagnostic only).
6. Sort descending by RRF score and return final_limit results.

Test script calls retrieve_documents for original revenue question and prints rank, source, page, RRF score, best distance, matched query count, and chunk text. Run `python test_multi_query_retrieval.py` in activated project venv. Verify whether page 135 from 2017 filing with 30,109 million is retained and at what rank. RRF may favor repeated irrelevant chunks; do not assume success. Parameters are experimental. No dependencies or reindexing needed for this step.

## Step 32 — RAG integration verified, awaiting review (2026-12-19)
The developer approved proceeding after Step 31. Initial integration substituted 2015 sales and answered Paris from outside knowledge. A prompt-only citation check then accepted a wrong page (2016 filing p. 14, stock prices). Added quote matching, Ollama JSON mode for answers, temperature 0 and a 16,384-token chat context. Query rewrites still varied, so added an annual revenue synonym instruction after an unsupported run abstained on revenue.

Final Streamlit AppTest run used system Python for Streamlit (missing from the venv), a temporary loopback FastAPI server in the project venv, local Ollama and PostgreSQL. Only the UI API URL was replaced in memory. Timings include UI reruns.
- 3M 2016 revenue: $30,109 million, 3M_2017_10K.pdf page 135, 12.09 s. Verified the quote includes the annual column.
- Capital of France: expected abstention, 7.09 s.
- Project venv: `python -m unittest test_rag` passed 3 tests. Service diff whitespace check passed.

Limitations: one supporting quote per answer can reject valid multi-page answers. Text matching checks provenance, not meaning. The revenue example and synonym are in the rewrite prompt. Test unseen questions before generalizing. No reindexing or dependency changes.

## Step 33 — FinanceBench baseline (2026-12-19, awaiting review)
Run `python -m evaluate_financebench` from the activated project directory. The local checkout is under `datasets/datasets/financebench`. Two open-source cases match the five indexed 3M filings. The script observes the same retrieval used for each answer, before distance filtering. Each case has one target row, so Recall@K is the fraction finding that row in the specified filing/page. FinanceBench uses zero-based pages. Both row patterns were checked against PostgreSQL.

| ID | 2018 10-K target | Rank | Answer | Verified 2019 10-K citation | Seconds |
|---|---|---|---|---|---|
| 03029 | p. 60 chunk 238 | >15 or absent | $1,577 million capex | p. 46, 2018 investing cash flows | 12.44 |
| 04672 | p. 58 chunk 230 | >15 or absent | $8.738 billion net PP&E | p. 58, 2018 balance sheet column | 11.56 |

Strict Recall@5/10/15 and MRR@15 were all 0. Mean pipeline latency 12.00 s, 0/2 abstentions. Manual PDF review confirmed 2/2 amounts and 2/2 supporting citations. The PP&E reference says $8.70 billion, while both filings show $8,738 million. These are manual financial judgments, not exact string matches. Both citations use comparative figures in the later filing. This single two-question run is too small to generalize. No pipeline or index changes.

## Step 34 — Nomic prefix comparison (2026-12-19, awaiting review)
The developer approved temporary local re-embedding in memory. `python -m evaluate_prefixes` reads 3,525 stored vectors and re-embeds the texts with `search_document: ` in batches of 32. Within each case all arms share one set of rewrites, in-memory NumPy cosine search, and production RRF (10 per query, 15 fused, k=60). Query-only and paired use `search_query: `. No database writes, changes to application behavior or answer generation tests in this comparison.

Ranks below are 2018 reference / 2019 alternate before distance filtering. A dash means outside the fused top 15.

| Arm | Capex | Net PP&E | Strict Recall@15 | Either Recall@10 | Either Recall@15 | Either MRR@15 |
|---|---|---|---|---|---|---|
| Current | — / 6 | 11 / 6 | 50% | 100% | 100% | 0.167 |
| Query only | — / — | 10 / 13 | 50% | 50% | 50% | 0.050 |
| Paired | — / 8 | 14 / 12 | 50% | 50% | 100% | 0.104 |

Keep current embeddings. This small run found no paired-prefix gain. Compare arms within the run only. Rewrites can vary across runs and NumPy may break ties differently from PostgreSQL. The reference PP&E row appeared this time, unlike Step 33. Eight focused tests passed (`python -m unittest test_evaluate_prefixes test_evaluate_financebench test_rag`).

## Step 35 — Explicit metadata filtering (2026-12-19, awaiting review)
Streamlit and POST /chat support optional `filters` with `document_ids` (nonempty UUID list) and/or `page` (positive one-based PDF page). Blank sidebar controls omit these criteria. Chat is disabled if the document library fails to load. No automatic question parsing or company/year filtering. A reporting year alone leaves comparative filings eligible.

The same validated SearchFilters object reaches every rewritten search. Parameterized SQL matches any selected document AND the optional page before cosine ordering and LIMIT. Empty results never trigger an unfiltered retry. No schema changes or reindexing.

- Live local PostgreSQL/Ollama checks passed for unrestricted, one document, page only, combined multiple documents and page, and no matches. Page 58 across 2018 and 2019 returned five matching chunks.
- Streamlit AppTest (system Python, temporary loopback FastAPI in venv) returned 8,738 for FY2018 net PP&E in millions with 3M_2018_10K.pdf page 58 selected and cited. Same question with page 9999 correctly abstained.
- 11 tests passed via `python -m unittest test_search_filters test_evaluate_prefixes test_evaluate_financebench test_rag`. Evaluation wrappers updated for the optional filters argument.

## Step 36 — Hybrid retrieval (2026-12-19, awaiting review)
Chat uses `search_rankings` in postgres_vector_store.py for each rewrite. One embedding serves both lists. Each method returns up to ten hits under the same document/page filters. PostgreSQL English full-text search ORs normalized terms and orders by ts_rank, with cosine distance breaking ties. The vector-only search_chunks interface remains available. retrieval.py fuses each method/query list independently with equal RRF weight (k=60), tracks unique matched queries and methods, and returns 15 chunks. The RAG distance cutoff still applies to keyword hits. No migration, re-embedding or new dependencies. Full-text vectors are computed at query time, so measure cost before scaling.

Run `python -m evaluate_hybrid` in the project venv. One run used identical candidate lists for separate and combined scoring. Best ranks across the verified reference and alternate rows before the RAG cutoff:

| Method | Capex | Net PP&E | Recall@5 | Recall@10 | MRR@15 |
|---|---|---|---|---|---|
| Vector | 6 | 6 | 0% | 100% | 0.167 |
| Full text | miss | miss | 0% | 0% | 0 |
| Hybrid | 6 | 4 | 50% | 100% | 0.208 |

The strict PP&E reference moved from 11 to 7. Strict capex missed throughout. Two cases cannot establish a general gain. Live filters passed for page 58 of the 2018 filing, empty page 9999, and stop-word fallback to vectors. Streamlit AppTest returned $30,109 million in 19.77 s (verified 2016 filing p. 16) and abstained on France in 9.09 s. 13 tests passed via `python -m unittest test_hybrid test_search_filters test_evaluate_prefixes test_evaluate_financebench test_rag`.

## Step 37 — Local semantic reranking (2026-12-19, awaiting review)
Optional listwise Qwen3 8B reranking via existing Ollama, no model downloads. Hybrid search remains the default due to mixed results. Set `RERANKER_ENABLED=true` in the backend environment and restart to opt in, or pass `use_reranker=True` to retrieve_documents. The model reads the original question and up to 15 fused passages together and selects five IDs in order. Python validates the IDs and preserves the remaining RRF order, original metadata and scores. Invalid output or Ollama response/connection errors retain hybrid order. The RAG distance cutoff follows reranking.

Run `python -m evaluate_reranking` for a fresh paired comparison, independent of the flag. Each pair uses identical candidates. The two runs below had different shortlists. Ranks reflect the best verified 2018 or 2019 row before distance filtering.

| Run | Capex | Net PP&E | Recall@5 | MRR@15 | Mean added latency |
|---|---|---|---|---|---|
| 1 | 6 → 1 | 4 → 2 | 50% → 100% | 0.208 → 0.750 | 0.77 s |
| 2 | miss → miss | 1 → 5 | 50% → 50% | 0.500 → 0.100 | 0.49 s |

No reliable gain established. Reranking cannot rescue evidence absent from the shortlist. Before enabling by default, evaluate more questions and repeated runs with saved candidate lists. Streamlit AppTest with reranking active answered FY2018 capex ($1,577 million, 2019 filing p. 46, 18.96 s) and net PP&E ($8.738 billion, p. 58, 12.90 s) and abstained on France (10.79 s). 18 tests passed via `python -m unittest test_reranker test_hybrid test_search_filters test_evaluate_prefixes test_evaluate_financebench test_rag`.

## Step 38 — Annual financial tables (2026-12-19, awaiting review)
New PDF uploads use financial_tables.py via document_processor.py. PyMuPDF line detection runs on pages with adjacent years. Distinct year columns, labels, currency markers and blank cells become Markdown. Replace only uniquely matched spans of the page text. Table chunks repeat the header and preserve whole rows. Prose keeps the existing splitter and page/chunk metadata. Unsupported layouts (including repeated year groups), uncertain matches and oversized rows fall back to ordinary text. This does not add OCR or general support for borderless tables. FinanceBench evidence matching accepts Markdown separators.

Read-only full 2018 filing run: 160 nonempty pages, 8 converted tables, 672 chunks (previously 662), maximum 1,200 characters, 39.37 s before embeddings. Increased Streamlit upload read timeout to 180 s. Upload timing and retrieval quality after indexing remain unmeasured. No reindexing, uploads or database changes. Existing vectors still represent plain text.

24 tests passed via `python -m unittest test_financial_tables test_reranker test_hybrid test_search_filters test_evaluate_prefixes test_evaluate_financebench test_rag`. Checked five actual year/amount rows with units across 3M 2016 p. 16, 2018 pp. 58/60 and 2019 pp. 46/58. Real PDF checks require local FinanceBench.

## Step 39 — Sequential bulk PDF ingestion (verified, awaiting review)
From the project directory use `python -m ingest_pdfs ../../datasets/datasets/financebench/pdfs` for a read-only plan. To preview just two files append `--limit 2 --only 3M_2020_10K.pdf 3M_2021_10K.pdf`. Writes require both `--apply` and a positive `--limit`. Ask before any further ingestion. The limit counts new attempts, so use --only to constrain the exact file set. The CLI runs without the web server.

The importer hashes stored indexed PDFs and source bytes with SHA-256, skips duplicates, reports same-name conflicts and continues after individual failures. It checks headers and size during planning. Extraction and embedding run only on apply. Rerun the same selection to resume at document boundaries. Run one importer at a time. Hashes are computed on demand without a schema change, so concurrent writes are not protected from duplicates. A missing stored PDF stops the inventory check. An abrupt process kill may leave an orphan file.

The initial FinanceBench dry run scanned 368 PDFs and reported 355 new candidates, 10 duplicates (five existing and five within the collection), and three oversized Intel 10-Ks (2017–2019). The 25 MB limit was retained. Approval covered only the 2020 and 2021 3M 10-Ks.

The approved import indexed 3M 2020 (676 chunks, 17 Markdown table chunks). 2021 initially failed on a database DataError. Five NULs were found on page 1. Replacing NULs with spaces before embedding fixed the failure. The resume skipped 2020 and indexed 2021 (644 chunks, one Markdown table chunk). Verified exact source copies, one record per file, contiguous chunk indices, complete embeddings and two duplicates on the final dry run. Total: 7 documents, 4,845 vectors. Only the two new filings use Step 38 extraction. The Step 34 prefix experiment intentionally checks for the old 3,525-chunk corpus and will stop on this corpus.

29 tests passed via `python -m unittest test_ingestion test_financial_tables test_reranker test_hybrid test_search_filters test_evaluate_prefixes test_evaluate_financebench test_rag`. The new chat model was verified in configuration and the Ollama inventory. Ingestion uses Nomic, so Qwen 3.5 answer quality and latency have not been measured yet.

## Step 39.1 — First 10-file batch (2026-12-21)
Approved and indexed only 3M 2022 10-K, 3M 2023 Q2 10-Q and Activision Blizzard 2015–2022 10-Ks. All 10 succeeded in 302 seconds, adding 7,835 vectors. Database grew from 7 to 17 documents, 4,845 to 12,680 vectors, and 34,961,075 to 77,715,123 bytes. Verified byte-identical copies, one indexed record per input, contiguous chunk indices, 768 dimensions and 10 duplicate skips on repeat dry run. No earlier documents were reindexed.

Ollama reported Nomic 100% GPU placement. Across 56 device samples, maximum observed GPU usage was 33% and memory 1,840 MiB. Python used 76% of total CPU in a four-second sample. PyMuPDF table detection invokes layout analysis via ONNX Runtime without a CUDA provider here. PDF extraction precedes GPU embedding for each document. Consider profiling extraction and testing CPU limits before a larger batch. Additional ingestion requires approval.

## Step 39.2 — Docling migration (2026-12-21)
New PDFs from FastAPI and the CLI use the same cached Docling converter. Local table structure detection is enabled, OCR disabled for text-based PDFs. Device selection is automatic with four CPU threads requested. PyTorch used the RTX 5080. Page numbers come from the first provenance entry of each item. Items without provenance are skipped. The app supplies document IDs, filenames and chunk indices. Bibliographic metadata and chemistry recognition are unnecessary for the current financial QA workflow. Existing 17 documents / 12,680 vectors unchanged. No ingestion or reindexing during this migration.

Installed Docling 2.159.1 in the project venv. For the tested Windows GPU setup install `python -m pip install --index-url https://download.pytorch.org/whl/cu130 torch==2.14.1+cu130 torchvision==0.29.1+cu130` before `python -m pip install -r requirements.txt`. CUDA wheels are environment-specific. First conversion downloads weights from Hugging Face. After caching, offline conversion succeeded with `$env:HF_HUB_OFFLINE='1'`. No files are sent to an external inference service.

With `$env:TEST_DOCLING_PDFS='1'` and cached models, 32 tests passed via `python -m unittest test_docling_pdf test_ingestion test_financial_tables test_reranker test_hybrid test_search_filters test_evaluate_prefixes test_evaluate_financebench test_rag`. Both parsers preserved all five reference rows, years and units. Pip check passed. Full 2018 3M 10-K offline extraction and chunking took 65.6 s including converter initialization (earlier PyMuPDF run 39.4 s). 160 pages, 115 detected tables, 759 chunks, max 1,200 characters. Peak PyTorch allocation about 957 MB. One warning reported a dropped cell in a 2x7 table. Verified PP&E p. 58 and capex p. 60. No blanket accuracy or CPU improvement established. Compare warm runs before scaling up. PyMuPDF remains installed for the regression baseline.

## Step 39.2 — Sustained parser comparison (2026-12-21)
Run `python -m benchmark_parsers <docling|pymupdf> ../../datasets/datasets/financebench/pdfs` from the activated project directory for each parser. The README includes the exact PowerShell commands. Separate processes each warmed up on the same 2018 p. 58, then processed three complete filings in order. No OCR, embeddings, reindexing or database changes. Results below are one run per parser on the RTX 5080 workstation.

| 3M filing | Docling seconds / pages / chunks | PyMuPDF seconds / pages / chunks |
|---|---|---|
| 2016 | 58.96 / 230 / 909 | 39.22 / 233 / 810 |
| 2018 | 57.23 / 160 / 759 | 38.00 / 160 / 672 |
| 2019 | 60.60 / 186 / 885 | 38.73 / 186 / 760 |

Docling took 176.79 s at 3.26 nonempty pages/s. PyMuPDF took 115.94 s at 4.99 pages/s. Process CPU time divided by wall time and 20 logical processors averaged 39.2% versus 92.8%. Device-wide GPU samples averaged 28.0% versus 1.3%, peaked at 50% versus 25%, and showed peak device memory of 3,092 versus 1,131 MiB (167 and 90 samples respectively). Other GPU activity can affect these figures.

Both passed all five row/year/unit/page checks. Docling returned 362 tables and the legacy code formatted 30 annual tables. The detectors target different layouts, so those counts cannot establish accuracy. Docling warned of dropped cells. The run measured extraction and chunking only. The indexed corpus predates Docling, so these numbers do not measure retrieval quality.

Coverage check: the 2016 pages missing from the Docling chunks were 169, 186 and 204. They contain plan-administration section listings. Docling classified them as document_index plus a footer. Our adapter reads table grids only for items labeled table, so document_index contents were omitted. Preserve this distinction when interpreting coverage or deciding whether to include navigation pages in a later change.

## Remaining roadmap (incremental, not a single implementation request)
- Step 40: automated retrieval/answer evaluation. Establish a fresh baseline with the new model and corpus. Measure recall@k, ranking, correctness, citations, abstention and latency.
- DOCX/TXT extraction and indexing; reject unsupported content clearly until implemented.
- HNSW index and performance testing when scale warrants.
- Shared services, containerization, improved UI and observability; then remaining four projects.

## Technical debt / security before next commit
- Compose reads POSTGRES_PASSWORD from ignored infrastructure/docker/.env. For a new setup copy .env.example there to .env and configure the password. The Docker database port is still published on all interfaces. Consider restricting it to localhost.
- Schema initialization currently manual; consider migration/bootstrap approach.
- Update requirements.txt after migration; remove Chroma dependency only after verification and approval.
- Verify upload timeout and error handling.
- DB and filesystem operations are not atomic; cleanup is best effort.
- Query rewriting currently prompt-based JSON; structured outputs and exception fallback can improve reliability.
- Verify actual repo state and any differences from this handoff before editing. This document is based on conversation and reported tests, not a fresh inspection of local files.

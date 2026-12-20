# LocalAI — Agent Instructions

Read PROJECT_CONTEXT.md before beginning work. Inspect actual repository files and git status; the handoff may lag behind local changes.

## Working style
- This is a learning project, not a request to build everything autonomously.
- Work one small milestone at a time. Explain what will change, why it matters, and how it works. Relate Python concepts to Java/C# when helpful.
- Edit files directly in the workspace instead of asking the developer to copy large code blocks. Show concise summaries and important diffs.
- Run focused tests after each change and report actual results, failures and uncertainties. Never claim tests passed without running them.
- Stop at milestone boundaries for review. Ask before major architectural changes, new dependencies, destructive operations, reindexing, bulk ingestion, commits or pushes.
- Use Windows PowerShell and the project's existing virtual environment. Prefer `python -m pip` and `python -m` commands. Verify working directory and interpreter.
- Keep the implementation simple, modular, readable and production-minded. Avoid premature abstractions and unrelated refactoring.
- Preserve existing working functionality. Do not overwrite user changes or discard uncommitted work.
- Keep credentials, uploaded documents, datasets and generated local data out of Git. Do not read or print secrets unnecessarily or send local documents to external AI services.
- Use local Ollama models for application inference unless the developer explicitly approves a change.
- Update PROJECT_CONTEXT.md with confirmed milestone results and next steps after review.

## Immediate task
Continue Step 31 in PROJECT_CONTEXT.md. Inspect whether retrieval.py and test_multi_query_retrieval.py exist. Implement only missing Step 31 work, run the focused test if local services are available, report whether the correct annual revenue evidence is retrieved, then stop for review before modifying rag.py.

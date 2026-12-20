"""Run the fixed Step 33 cases against the local RAG pipeline, once per question."""

import json
import re
from pathlib import Path
from statistics import mean
from time import perf_counter
from unittest.mock import patch

from app.services import rag
from app.services.document_repository import get_documents


# Each case has one target row. A different chunk on the same page is a miss.
ROWS = {
    "financebench_id_03029": r"Purchases of property, plant and equipment \(PP&E\) \(1,577\)",
    "financebench_id_04672": r"Property, plant and equipment .? *net 8,738\b",
}


def load_cases():
    datasets = Path(__file__).resolve().parents[2] / "datasets"
    for root in (datasets, datasets / "datasets"):
        path = root / "financebench/data/financebench_open_source.jsonl"
        if path.is_file():
            break
    else:
        raise FileNotFoundError(f"FinanceBench JSONL missing under {datasets}")

    with path.open(encoding="utf-8") as stream:
        records = {case["financebench_id"]: case for case in map(json.loads, stream)}
    return [records[key] for key in ROWS]


def evidence_rank(results, filename, page, pattern):
    for rank, result in enumerate(results, start=1):
        meta = result["metadata"]
        if meta["document_name"] == filename and meta["page"] == page:
            # Match both legacy PDF text and Markdown table cells.
            text = " ".join(result["text"].replace("|", " ").split())
            if re.search(pattern, text, re.IGNORECASE):
                return rank
    return None


def metrics(ranks):
    # One required row per question, so recall is binary for each case.
    scores = {
        f"Recall@{k}": mean(rank is not None and rank <= k for rank in ranks)
        for k in (5, 10, 15)
    }
    scores["MRR@15"] = mean(1 / rank if rank and rank <= 15 else 0 for rank in ranks)
    return scores


def evaluate(case):
    key = case["financebench_id"]
    filename = case["doc_name"] + ".pdf"
    page = case["evidence"][0]["evidence_page_num"] + 1  # FinanceBench is zero-based.
    print(f"\n{key} | {case['question']}")
    results = []
    retrieve = rag.retrieve_documents

    # Observe the actual ranking used to generate this answer. A second search
    # could produce different rewrites and would also inflate latency.
    def capture(question, *, filters=None):
        results.extend(retrieve(question, filters=filters))
        return results

    with patch.object(rag, "retrieve_documents", capture):
        start = perf_counter()
        answer = rag.answer_from_documents(case["question"])
        elapsed = perf_counter() - start

    rank = evidence_rank(results, filename, page, ROWS[key])
    print(f"Target: {filename} p. {page} | rank: {rank or 'miss'} | {elapsed:.2f}s")
    print(f"Reference: {case['answer']}\nActual: {answer}")
    return rank, elapsed, answer == rag.NO_ANSWER


def main():
    cases = load_cases()
    documents = get_documents()
    missing = {case["doc_name"] + ".pdf" for case in cases} - {d["name"] for d in documents}
    if missing:
        raise RuntimeError(f"Missing filings: {missing}")
    print(f"Corpus: {len(documents)} documents")
    ranks, times, refusals = zip(*(evaluate(case) for case in cases))
    for name, score in metrics(ranks).items():
        print(f"{name}: {score:.3f}")
    print(f"Mean latency: {mean(times):.2f}s | Abstentions: {sum(refusals)}/{len(cases)}")
    print("Review answers and cited pages manually for units, rounding and alternate evidence.")


if __name__ == "__main__":
    main()

"""Evaluate RAG source retrieval against a small curated source-label set."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.assistant.rag import ProjectRAGPipeline


def load_cases(path: Path) -> list[dict[str, str]]:
    cases = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        case = json.loads(line)
        if not isinstance(case.get("question"), str) or not isinstance(case.get("expected_source"), str):
            raise ValueError(f"Invalid RAG evaluation case on line {line_number}.")
        cases.append(case)
    if not cases:
        raise ValueError("The RAG evaluation file contains no cases.")
    return cases


def hit_at_k(pipeline: ProjectRAGPipeline, cases: list[dict[str, str]], k: int = 3) -> dict[str, float | int]:
    hits = 0
    for case in cases:
        chunks = pipeline.retrieve(case["question"], top_k=k)
        if any(chunk.source_file.replace("\\", "/") == case["expected_source"] for chunk in chunks):
            hits += 1
    return {"hits": hits, "cases": len(cases), "hit_at_k": hits / len(cases)}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Measure source hit@3 for the local RAG index.")
    parser.add_argument("--eval-file", type=Path, default=ROOT / "tests" / "data" / "rag_eval.jsonl")
    parser.add_argument("--persist-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    pipeline = ProjectRAGPipeline(persist_dir=args.persist_dir)
    cases = load_cases(args.eval_file)
    if pipeline.get_collection().count() == 0:
        result = pipeline.ingest_documents(rebuild=False)
        print(f"Indexed {result['chunk_count']} chunks across {len(result['ingested_files'])} documents.")
    scores = hit_at_k(pipeline, cases, k=3)
    print(f"RAG hit@3: {scores['hits']}/{scores['cases']} ({scores['hit_at_k']:.3f})")
    return scores


if __name__ == "__main__":
    main()

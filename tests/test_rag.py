"""Unit tests for contextual, offline-testable ChromaDB retrieval."""

import hashlib
import re
from pathlib import Path
import pytest

from src.assistant.rag import ProjectRAGPipeline, RetrievedChunk


class TinyFakeEmbedder:
    model_name = "all-MiniLM-L6-v2"

    def __call__(self, texts):
        vectors = []
        for text in texts:
            vector = [0.0] * 64
            for token in re.findall(r"[a-z0-9]+", text.lower()):
                digest = hashlib.sha256(token.encode()).digest()
                vector[int.from_bytes(digest[:2], "big") % len(vector)] += 1.0
            vectors.append(vector)
        return vectors


@pytest.fixture
def temp_rag_pipeline(tmp_path):
    """Fixture providing an isolated RAG pipeline with temporary ChromaDB storage."""
    return ProjectRAGPipeline(persist_dir=tmp_path / "rag_test_db", embedder=TinyFakeEmbedder())


def test_markdown_chunking_deterministic():
    content = """# Architecture Overview
This is the introduction to the microgrid.

## Battery Storage System
Battery capacity is 500 kWh with symmetric 150 kW inverter limits.
Degradation is linear throughput cost of $0.02/kWh.

## Model Predictive Control
GNN-Transformer forecast feeds the 24-hour LP rolling horizon.
"""
    chunks = ProjectRAGPipeline.chunk_markdown(content, "docs/test_architecture.md", chunk_size=300, overlap=50)
    assert len(chunks) >= 3

    # Verify deterministic IDs and hashes
    c1 = chunks[0]
    assert "id" in c1
    assert "source" in c1
    assert "hash" in c1
    assert c1["source"] == "docs/test_architecture.md"
    assert "Document title: Architecture Overview" in c1["text"]
    assert "Section path: Architecture Overview" in c1["text"]
    assert all(len(chunk["text"]) <= 300 for chunk in chunks)

    # Running chunking again produces identical IDs
    chunks2 = ProjectRAGPipeline.chunk_markdown(content, "docs/test_architecture.md", chunk_size=300, overlap=50)
    assert [c["id"] for c in chunks] == [c["id"] for c in chunks2]


def test_rag_ingestion_and_retrieval(temp_rag_pipeline, tmp_path):
    pipeline = temp_rag_pipeline
    
    # Create sample docs in tmp_path
    doc_file = tmp_path / "sample_doc.md"
    doc_file.write_text(
        "## Battery Inverter Specifications\n"
        "The battery inverter power limit is strictly 150.0 kW symmetric charging and discharging.\n"
        "Nominal storage capacity is 500 kWh.\n",
        encoding="utf-8"
    )

    # Ingest document
    result = pipeline.ingest_documents(doc_rel_paths=[str(doc_file.resolve())], rebuild=True)
    assert result["status"] == "success"
    assert result["chunk_count"] > 0

    # Query document
    results = pipeline.retrieve("What is the battery inverter power limit?", top_k=1)
    assert len(results) == 1
    top = results[0]
    assert isinstance(top, RetrievedChunk)
    assert "150" in top.text
    assert top.relevance_score > 0.0
    assert pipeline.get_collection().metadata["embedding_model"] == "all-MiniLM-L6-v2"


def test_rag_empty_and_whitespace_query(temp_rag_pipeline):
    pipeline = temp_rag_pipeline
    assert pipeline.retrieve("") == []
    assert pipeline.retrieve("   ") == []


def test_rag_duplicate_prevention(temp_rag_pipeline, tmp_path):
    pipeline = temp_rag_pipeline
    doc_file = tmp_path / "doc.md"
    doc_file.write_text("## Test Section\nTest content for duplication checks.\n", encoding="utf-8")

    # Ingest once
    pipeline.ingest_documents(doc_rel_paths=[str(doc_file.resolve())], rebuild=True)
    count1 = pipeline.get_collection().count()

    # Ingest without rebuild should skip
    res2 = pipeline.ingest_documents(doc_rel_paths=[str(doc_file.resolve())], rebuild=False)
    assert res2["status"] == "skipped"
    assert pipeline.get_collection().count() == count1


def test_semantic_dedup_skips_identical_content_from_a_new_file(temp_rag_pipeline, tmp_path):
    pipeline = temp_rag_pipeline
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    content = "## Shared energy topic\nBattery reserve management prevents expensive grid purchases."
    first.write_text(content, encoding="utf-8")
    second.write_text(content, encoding="utf-8")

    pipeline.ingest_documents([str(first.resolve())], rebuild=True)
    original_count = pipeline.get_collection().count()
    result = pipeline.ingest_documents([str(second.resolve())])

    assert result["skipped_duplicate_count"] == 1
    assert result["chunk_count"] == 0
    assert pipeline.get_collection().count() == original_count


def test_hybrid_search_uses_lexical_terms_and_source_filter(temp_rag_pipeline, tmp_path):
    pipeline = temp_rag_pipeline
    battery_doc = tmp_path / "battery.md"
    forecast_doc = tmp_path / "forecast.md"
    battery_doc.write_text(
        "## Battery inverter\nThe 150 kW battery inverter enforces charge and discharge power limits.",
        encoding="utf-8",
    )
    forecast_doc.write_text(
        "## Forecast model\nThe GNN transformer predicts hourly renewable generation and electricity demand.",
        encoding="utf-8",
    )
    pipeline.ingest_documents(
        [str(battery_doc.resolve()), str(forecast_doc.resolve())],
        rebuild=True,
    )

    result = pipeline.retrieve("battery inverter power limits", top_k=2)
    filtered = pipeline.retrieve("battery inverter", top_k=2, source_filter=str(battery_doc.resolve()))

    assert result[0].source_file == str(battery_doc.resolve())
    assert len(filtered) == 1
    assert filtered[0].source_file == str(battery_doc.resolve())


def test_curated_rag_evaluation_hit_at_three(tmp_path):
    from scripts.eval_rag import hit_at_k, load_cases

    eval_path = Path(__file__).parent / "data" / "rag_eval.jsonl"
    cases = load_cases(eval_path)
    expected_sources = list(dict.fromkeys(case["expected_source"] for case in cases))
    pipeline = ProjectRAGPipeline(
        persist_dir=tmp_path / "rag_eval_db",
        embedder=TinyFakeEmbedder(),
    )
    pipeline.ingest_documents(expected_sources, rebuild=True)

    scores = hit_at_k(pipeline, cases, k=3)

    assert scores["cases"] == 15
    assert scores["hit_at_k"] >= 0.7

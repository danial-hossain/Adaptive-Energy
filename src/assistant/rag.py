"""Contextual ChromaDB retrieval with Sentence Transformers and hybrid ranking."""

from dataclasses import dataclass
import hashlib
import logging
import math
import os
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional

try:
    import chromadb
    from chromadb.api.models.Collection import Collection
except ImportError:
    chromadb = None
    Collection = Any
import yaml

logger = logging.getLogger("rag")

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PERSIST_DIR = ROOT / "data" / "rag_index"
CONFIG_PATH = ROOT / "configs" / "rag.yaml"
COLLECTION_NAME = "adaptive_energy_brain_kb"
CORE_DOCS = ["README.md"] + sorted(
    str(path.relative_to(ROOT)).replace("\\", "/")
    for path in (ROOT / "docs").glob("*.md")
)


@dataclass
class RetrievedChunk:
    """Represents a grounded passage retrieved from the knowledge base."""

    chunk_id: str
    text: str
    source_file: str
    section_title: str
    distance: float
    relevance_score: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "text": self.text,
            "source_file": self.source_file,
            "section_title": self.section_title,
            "distance": round(self.distance, 4),
            "relevance_score": round(self.relevance_score, 4),
        }


class SentenceTransformerEmbedder:
    """Lazily load the configured local Sentence Transformers model."""

    def __init__(self, model_name: str, local_files_only: bool = True):
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.model = SentenceTransformer(model_name, local_files_only=local_files_only)

    def __call__(self, texts: List[str]) -> List[List[float]]:
        return self.model.encode(texts, normalize_embeddings=True).tolist()


class ProjectRAGPipeline:
    """Manages persistent contextual embeddings and combined semantic/lexical retrieval."""

    def __init__(
        self,
        persist_dir: Optional[Path] = None,
        embedder: Optional[Callable[[List[str]], List[List[float]]]] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        env_dir = os.environ.get("RAG_PERSIST_DIR")
        self.persist_dir = Path(env_dir) if env_dir else (persist_dir or DEFAULT_PERSIST_DIR)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        if config is None:
            with CONFIG_PATH.open("r", encoding="utf-8") as config_file:
                config = yaml.safe_load(config_file)
        self.config = config
        self.embedding_model_name = config["embedding"]["model_name"]
        self._embedder = embedder
        self._client: Optional[chromadb.PersistentClient] = None
        self._collection: Optional[Collection] = None

    def _get_client(self):
        if chromadb is None:
            raise ImportError("ChromaDB is not installed.")
        if self._client is None:
            self._client = chromadb.PersistentClient(path=str(self.persist_dir))
        return self._client

    def _get_embedder(self):
        if self._embedder is None:
            self._embedder = SentenceTransformerEmbedder(
                self.embedding_model_name,
                local_files_only=self.config["embedding"].get("local_files_only", True),
            )
        return self._embedder

    def _encode(self, texts: List[str]) -> List[List[float]]:
        vectors = self._get_embedder()(texts)
        if len(vectors) != len(texts):
            raise ValueError("The embedding function must return one vector per text.")
        normalized = []
        for vector in vectors:
            values = [float(value) for value in vector]
            norm = math.sqrt(sum(value * value for value in values))
            if not values or norm == 0 or not math.isfinite(norm):
                raise ValueError("The embedding function returned an invalid vector.")
            normalized.append([value / norm for value in values])
        return normalized

    def get_collection(self) -> Collection:
        """Get or create the ChromaDB collection and record its embedding model."""
        if self._collection is None:
            client = self._get_client()
            metadata = {
                "description": "Adaptive Energy Brain contextual project documentation",
                "embedding_model": self.embedding_model_name,
            }
            self._collection = client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata=metadata,
            )
            current = self._collection.metadata or {}
            if any(current.get(key) != value for key, value in metadata.items()):
                self._collection.modify(metadata={**current, **metadata})
        return self._collection

    @staticmethod
    def _document_summary(content: str, title: str) -> str:
        for paragraph in re.split(r"\n\s*\n", content):
            text = " ".join(line.strip() for line in paragraph.splitlines() if line.strip())
            text = re.sub(r"^#{1,6}\s+", "", text).strip()
            if text:
                return text[:200]
        return f"Project documentation about {title}."

    @staticmethod
    def _split_long_paragraph(text: str, max_size: int, overlap: int) -> List[str]:
        parts = []
        remaining = text.strip()
        while len(remaining) > max_size:
            boundary = remaining.rfind(" ", 0, max_size + 1)
            if boundary < max_size // 2:
                boundary = max_size
            parts.append(remaining[:boundary].strip())
            next_start = max(1, boundary - overlap)
            remaining = remaining[next_start:].lstrip()
        if remaining:
            parts.append(remaining)
        return parts

    @staticmethod
    def chunk_markdown(
        content: str,
        source_path: str,
        chunk_size: int = 900,
        overlap: int = 150,
        document_summary: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Chunk by Markdown heading paths and paragraphs with a strict size cap."""
        if chunk_size < 200 or overlap < 0 or overlap >= chunk_size:
            raise ValueError("chunk_size must be at least 200 and overlap must be smaller than chunk_size.")

        title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else Path(source_path).stem.replace("_", " ")
        summary = document_summary or ProjectRAGPipeline._document_summary(content, title)
        sections: List[tuple[str, List[str]]] = []
        headings: List[str] = []
        section_path = "Introduction"
        paragraphs: List[str] = []
        paragraph_lines: List[str] = []

        def finish_paragraph():
            if paragraph_lines:
                paragraphs.append(" ".join(line.strip() for line in paragraph_lines).strip())
                paragraph_lines.clear()

        def finish_section():
            finish_paragraph()
            if paragraphs:
                sections.append((section_path, paragraphs.copy()))
                paragraphs.clear()

        for line in content.splitlines():
            heading = re.match(r"^(#{1,6})\s+(.+)$", line)
            if heading:
                finish_section()
                level = len(heading.group(1))
                headings[:] = headings[: level - 1]
                headings.append(heading.group(2).strip())
                section_path = " > ".join(headings)
            elif line.strip():
                paragraph_lines.append(line.strip())
            else:
                finish_paragraph()
        finish_section()

        chunks: List[Dict[str, Any]] = []
        for section, section_paragraphs in sections:
            header = (
                f"Document title: {title}\n"
                f"Section path: {section}\n"
                f"Document summary: {summary}\n"
                "---\n"
            )
            body_limit = chunk_size - len(header)
            if body_limit < 80:
                raise ValueError("chunk_size is too small for the contextual header.")
            expanded = []
            for paragraph in section_paragraphs:
                expanded.extend(
                    ProjectRAGPipeline._split_long_paragraph(paragraph, body_limit, min(overlap, body_limit // 2))
                )

            section_chunks = []
            current = ""
            for paragraph in expanded:
                candidate = f"{current}\n{paragraph}" if current else paragraph
                if len(candidate) <= body_limit:
                    current = candidate
                    continue
                if current:
                    section_chunks.append(current)
                    carry_length = min(overlap, max(0, body_limit - len(paragraph) - 1))
                    carry = current[-carry_length:].strip() if carry_length else ""
                    current = f"{carry}\n{paragraph}".strip() if carry else paragraph
                else:
                    current = paragraph[:body_limit]
            if current:
                section_chunks.append(current)

            for body in section_chunks:
                text = header + body
                content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
                chunks.append({
                    "id": f"{Path(source_path).stem}_{content_hash[:20]}",
                    "text": text,
                    "source": source_path,
                    "section": section,
                    "title": title,
                    "summary": summary,
                    "hash": content_hash,
                })
        return chunks

    def ingest_documents(
        self,
        doc_rel_paths: Optional[List[str]] = None,
        rebuild: bool = False,
    ) -> Dict[str, Any]:
        """Index documentation with contextual headers, explicit vectors, and semantic deduplication."""
        collection = self.get_collection()
        doc_paths = list(CORE_DOCS if doc_rel_paths is None else doc_rel_paths)
        existing_count = collection.count()

        if rebuild and existing_count:
            self._get_client().delete_collection(COLLECTION_NAME)
            self._collection = None
            collection = self.get_collection()
            existing_count = 0

        existing_metadata = collection.get(include=["metadatas"])
        existing_sources = {
            metadata.get("source")
            for metadata in (existing_metadata.get("metadatas") or [])
            if isinstance(metadata, dict)
        }
        if not rebuild and doc_paths and all(source in existing_sources for source in doc_paths):
            return {"status": "skipped", "reason": "already_populated", "chunk_count": existing_count}

        all_chunks: List[Dict[str, Any]] = []
        ingested_files = []
        missing_files = []
        for rel_path in doc_paths:
            full_path = Path(rel_path)
            if not full_path.is_absolute():
                full_path = ROOT / full_path
            if not full_path.is_file():
                logger.warning("RAG document missing: %s", rel_path)
                missing_files.append(rel_path)
                continue
            try:
                content = full_path.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                logger.error("Could not read RAG document %s: %s", rel_path, exc)
                missing_files.append(rel_path)
                continue
            all_chunks.extend(self.chunk_markdown(
                content,
                str(rel_path),
                chunk_size=self.config["chunking"]["max_size_chars"],
                overlap=self.config["chunking"]["overlap_chars"],
            ))
            ingested_files.append(str(rel_path))

        if not all_chunks:
            return {
                "status": "empty",
                "ingested_files": ingested_files,
                "missing_files": missing_files,
                "chunk_count": 0,
            }

        vectors = self._encode([chunk["text"] for chunk in all_chunks])
        existing = collection.get(include=["embeddings"])
        stored_embeddings = existing.get("embeddings")
        known_vectors = [
            [float(value) for value in vector]
            for vector in ([] if stored_embeddings is None else stored_embeddings)
            if vector is not None
        ]
        threshold = float(self.config["deduplication"]["cosine_similarity_threshold"])
        accepted = []
        skipped_duplicates = 0
        for chunk, vector in zip(all_chunks, vectors):
            if any(
                len(vector) == len(known) and sum(left * right for left, right in zip(vector, known)) > threshold
                for known in known_vectors
            ):
                skipped_duplicates += 1
                continue
            accepted.append((chunk, vector))
            known_vectors.append(vector)

        total_added = 0
        for start in range(0, len(accepted), 50):
            batch = accepted[start : start + 50]
            collection.upsert(
                ids=[chunk["id"] for chunk, _ in batch],
                documents=[chunk["text"] for chunk, _ in batch],
                embeddings=[vector for _, vector in batch],
                metadatas=[
                    {
                        "source": chunk["source"],
                        "section": chunk["section"],
                        "document_title": chunk["title"],
                        "document_summary": chunk["summary"],
                        "content_hash": chunk["hash"],
                    }
                    for chunk, _ in batch
                ],
            )
            total_added += len(batch)

        logger.info(
            "Indexed %s chunks from %s documents; skipped %s semantic duplicates.",
            total_added,
            len(ingested_files),
            skipped_duplicates,
        )
        return {
            "status": "success",
            "ingested_files": ingested_files,
            "missing_files": missing_files,
            "chunk_count": total_added,
            "skipped_duplicate_count": skipped_duplicates,
        }

    @staticmethod
    def _tokens(text: str) -> List[str]:
        return re.findall(r"[a-z0-9]+", text.lower())

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        source_filter: Optional[str] = None,
    ) -> List[RetrievedChunk]:
        """Combine normalized vector similarity and BM25 scores."""
        if not isinstance(query, str) or not query.strip():
            return []
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")

        collection = self.get_collection()
        if collection.count() == 0:
            self.ingest_documents(rebuild=False)
            if collection.count() == 0:
                return []

        where_filter = {"source": source_filter} if source_filter else None
        query_vector = self._encode([query])[0]
        results = collection.query(
            query_embeddings=[query_vector],
            n_results=collection.count(),
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0] or [{}] * len(docs)
        distances = results.get("distances", [[]])[0] or [0.0] * len(docs)
        ids = results.get("ids", [[]])[0] or [f"doc_{index}" for index in range(len(docs))]
        if not docs:
            return []

        from rank_bm25 import BM25Okapi

        bm25 = BM25Okapi([self._tokens(document or "") for document in docs])
        lexical_scores = [float(score) for score in bm25.get_scores(self._tokens(query))]
        lexical_max = max(lexical_scores, default=0.0)
        lexical_scores = [score / lexical_max if lexical_max > 0 else 0.0 for score in lexical_scores]
        vector_scores = [
            1.0 / (1.0 + max(0.0, float(distance))) if distance is not None else 0.5
            for distance in distances
        ]
        vector_weight = float(self.config["hybrid_search"]["vector_weight"])
        lexical_weight = float(self.config["hybrid_search"]["bm25_weight"])
        total_weight = vector_weight + lexical_weight
        ranked = []
        for index, (chunk_id, document, metadata, distance) in enumerate(zip(ids, docs, metas, distances)):
            combined = (
                vector_weight * vector_scores[index] + lexical_weight * lexical_scores[index]
            ) / total_weight
            ranked.append((combined, chunk_id, document, metadata, distance))
        ranked.sort(key=lambda result: (-result[0], result[1]))
        return [
            RetrievedChunk(
                chunk_id=chunk_id,
                text=document,
                source_file=metadata.get("source", "unknown"),
                section_title=metadata.get("section", "General"),
                distance=float(distance) if distance is not None else 0.0,
                relevance_score=score,
            )
            for score, chunk_id, document, metadata, distance in ranked[:top_k]
        ]


RAG_PIPELINE = ProjectRAGPipeline()

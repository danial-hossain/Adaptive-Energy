# Contextual project RAG

`src/assistant/rag.py` indexes `README.md` and every top-level `docs/*.md`
file. Chunks follow Markdown heading paths and paragraph boundaries, then
receive a deterministic header containing the document title, section path,
and a one-line summary. Chroma collection metadata records
`all-MiniLM-L6-v2`.

The Sentence Transformers model is loaded lazily and `configs/rag.yaml` sets
`local_files_only: true`; runtime ingestion and retrieval never download a
model. Cache `all-MiniLM-L6-v2` on the machine before indexing. Tests inject a
small deterministic fake embedder and do not load or download the model.
Semantic duplicates with cosine similarity above 0.95 are skipped. Retrieval
combines normalized vector similarity and BM25 using the versioned weights in
`configs/rag.yaml`.

```powershell
python scripts/ingest_rag_docs.py
python scripts/eval_rag.py
```

Ingestion reports indexed files, chunk count, and skipped duplicates. The
evaluation script reports source hit@3 for the 15 labelled questions in
`tests/data/rag_eval.jsonl`; the offline pytest evaluation requires hit@3 of
at least 0.7 using only the fake embedder.

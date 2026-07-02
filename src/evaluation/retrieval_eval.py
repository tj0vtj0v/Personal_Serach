from __future__ import annotations

import statistics

from common.config import load_app_config
from common.embedding_service import EmbeddingService
from retrieval.data_retriever import DataRetriever


def evaluate_retrieval(query: str, top_k: int = 5) -> None:
    app_config = load_app_config()
    embedding_service = EmbeddingService()
    retriever = DataRetriever(embedding_service, app_config.retrieval)
    results = retriever.get_data(query, k=top_k)

    if not results:
        print("=== Retrieval Evaluation ===")
        print(f"Query: {query}")
        print("No results found.")
        return

    scores = [score for _, score in results]
    sources = {chunk["file_path"] for chunk, _ in results}

    avg_score = statistics.mean(scores)
    diversity = len(sources)
    falloff = scores[0] - scores[-1] if len(scores) >= 2 else 0.0

    print("=== Retrieval Evaluation ===")
    print(f"Query: {query}")
    print(f"Top-{len(results)} Results:")
    for i, (chunk, score) in enumerate(results, 1):
        content_preview = chunk["content"][:120].replace("\n", " ")
        print(f"  {i}. [{score:.2f}] {chunk['file_path']}")
        print(f"     \"{content_preview}...\"")
    print()
    print("Metrics:")
    print(f"  avg_score:        {avg_score:.2f}")
    print(f"  source_diversity: {diversity}")
    print(f"  score_falloff:    {falloff:.2f}")

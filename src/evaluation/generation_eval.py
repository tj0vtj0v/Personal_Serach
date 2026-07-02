from __future__ import annotations

from common.config import load_app_config
from common.embedding_service import EmbeddingService
from evaluation.evaluator import Evaluator
from generation.answer_generator import AnswerGenerator
from retrieval.data_retriever import DataRetriever


def evaluate_generation(query: str, top_k: int = 5) -> None:
    app_config = load_app_config()
    embedding_service = EmbeddingService()
    retriever = DataRetriever(embedding_service, app_config.retrieval)
    answer_generator = AnswerGenerator(config=app_config.generation)
    evaluator = Evaluator(model="gemma4:12b")

    results = retriever.get_data(query, k=top_k)
    answer = answer_generator.generate_answer(query, results)
    eval_result = evaluator.evaluate(query, results, answer)

    print("=== Generation Evaluation ===")
    print(f"Query: {query}")
    print(f"Answer: {answer.content}")
    print()

    print("LLM-as-a-Judge Scores:")
    print(f"  context_relevance:  {eval_result.context_relevance:.2f}")
    print(f"  faithfulness:       {eval_result.faithfulness:.2f}")
    print(f"  answer_relevance:   {eval_result.answer_relevance:.2f}")
    print(f"  total_score:        {eval_result.total_score:.2f}")
    print(f"  feedback: {eval_result.feedback}")
    print()

    if answer.sources:
        unique_sources = sorted(set(answer.sources))
        print("Sources:")
        for src in unique_sources:
            print(f"  - {src}")

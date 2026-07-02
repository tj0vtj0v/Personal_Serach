from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from common.config import load_app_config
from common.embedding_service import EmbeddingService
from evaluation.evaluator import Evaluator
from generation.answer_generator import AnswerGenerator
from retrieval.data_retriever import DataRetriever
from retrieval.reranker import CrossEncoderReranker

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent
CSV_PATH = PROJECT_ROOT / "pareto_docs" / "Fragenliste KI Tool.csv"
LOG_DIR = PROJECT_ROOT / "pareto_docs" / "eval_logs"
DEFAULT_WORKERS = 2

_retriever: DataRetriever | None = None
_answer_generator: AnswerGenerator | None = None
_evaluator: Evaluator | None = None


def parse_questions(csv_path: Path) -> list[tuple[int, str]]:
    questions: list[tuple[int, str]] = []
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or not row[0].strip():
                continue
            first = row[0].strip().rstrip(".")
            if not first or not first.isdigit():
                continue
            if len(row) >= 2 and row[1].strip():
                questions.append((int(first), row[1].strip()))
    return questions


def initialize_worker() -> None:
    global _retriever, _answer_generator, _evaluator

    app_config = load_app_config()
    embedding_service = EmbeddingService()

    reranker = None
    if app_config.retrieval.enable_reranking:
        reranker = CrossEncoderReranker(app_config.retrieval.reranker_model)
        reranker.load()

    _retriever = DataRetriever(embedding_service, app_config.retrieval, reranker)
    _answer_generator = AnswerGenerator(config=app_config.generation)
    _evaluator = Evaluator(model="gemma4:12b")


def evaluate_question(task: tuple[int, int, str, int]) -> dict[str, object]:
    index, num, query, top_k = task
    if _retriever is None or _answer_generator is None or _evaluator is None:
        initialize_worker()

    start = time.time()
    success = True

    try:
        results = _retriever.get_data(query, k=top_k)
        answer = _answer_generator.generate_answer(query, results)
        eval_result = _evaluator.evaluate(query, results, answer)

        output_lines = [
            "=== Generation Evaluation ===",
            f"Query: {query}",
            f"Answer: {answer.content}",
            "",
            "LLM-as-a-Judge Scores:",
            f"  context_relevance:  {eval_result.context_relevance:.2f}",
            f"  faithfulness:       {eval_result.faithfulness:.2f}",
            f"  answer_relevance:   {eval_result.answer_relevance:.2f}",
            f"  total_score:        {eval_result.total_score:.2f}",
            f"  feedback: {eval_result.feedback}",
            "",
        ]

        if answer.sources:
            output_lines.append("Sources:")
            for src in sorted(set(answer.sources)):
                output_lines.append(f"  - {src}")

        output = "\n".join(output_lines) + "\n"
    except Exception as e:
        output = f"ERROR: {e}"
        success = False

    return {
        "index": index,
        "num": num,
        "query": query,
        "success": success,
        "output": output,
        "elapsed": time.time() - start,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def main() -> None:
    app_config = load_app_config()
    top_k = int(sys.argv[1]) if len(sys.argv) > 1 else app_config.retrieval.chunks_to_retrieve
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_WORKERS

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOG_DIR / f"eval_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.log"

    questions = parse_questions(CSV_PATH)
    print(f"Parsed {len(questions)} questions from {CSV_PATH}")
    print(f"Top-K: {top_k}")
    print(f"Workers: {workers}")

    header = (
        f"=== Pareto KI Batch Evaluation ===\n"
        f"Started: {datetime.now(timezone.utc).isoformat()}\n"
        f"Total questions: {len(questions)}\n"
        f"Top-K: {top_k}\n"
        f"Workers: {workers}\n"
        f"{'=' * 60}\n\n"
    )
    with open(log_file, "w", encoding="utf-8") as log:
        log.write(header)

    tasks = [(index, num, query, top_k) for index, (num, query) in enumerate(questions)]
    completed = 0
    next_log_index = 0
    pending_results: dict[int, dict[str, object]] = {}
    with ProcessPoolExecutor(max_workers=workers, initializer=initialize_worker) as executor:
        future_to_num = {executor.submit(evaluate_question, task): task[1] for task in tasks}
        for future in as_completed(future_to_num):
            result = future.result()
            completed += 1
            pending_results[int(result["index"])] = result

            while next_log_index in pending_results:
                log_result = pending_results.pop(next_log_index)
                entry = (
                    f"--- Question {log_result['num']}/{len(questions)} ---\n"
                    f"Timestamp: {log_result['timestamp']}\n"
                    f"Query: {log_result['query']}\n"
                    f"Duration: {log_result['elapsed']:.2f}s\n"
                    f"Success: {log_result['success']}\n"
                    f"{log_result['output']}\n"
                )
                with open(log_file, "a", encoding="utf-8") as log:
                    log.write(entry)
                next_log_index += 1

            status = "OK" if result["success"] else "FAIL"
            print(f"[{completed}/{len(questions)}] Question {result['num']} -> {result['elapsed']:.2f}s {status}")

    footer = (
        f"\n{'=' * 60}\n"
        f"Finished: {datetime.now(timezone.utc).isoformat()}\n"
    )
    with open(log_file, "a", encoding="utf-8") as log:
        log.write(footer)

    print(f"\nDone. Log: {log_file}")


if __name__ == "__main__":
    main()

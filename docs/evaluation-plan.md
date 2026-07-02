# Evaluation

## Purpose

The evaluation toolkit measures retrieval and generation quality. It is designed to be lightweight but meaningful, using intrinsic metrics for retrieval and an LLM-as-a-Judge for generation.

## Prerequisites

- Stack is running (`./start.sh`)
- The generation model `${PARETO_LLM_MODEL:-gemma4:e2b}` is available in the Compose-managed Ollama service. The start scripts pull it automatically if missing.
- `gemma4:12b` is pulled for LLM-as-a-Judge evaluation:
  ```bash
  docker compose exec ollama ollama pull gemma4:12b
  ```
- Ingestion pipeline has run at least once (chunks stored in pgvector)

## CLI Usage

Both modes run via `docker compose run` inside the Docker network.

### Retrieval Evaluation

```bash
docker compose run --rm pareto-api python -m evaluation.cli retrieval \
  --query "Deine Frage hier?" --top-k 5
```

**Metrics:**

| Metric | Description |
|--------|-------------|
| `avg_score` | Mean first-stage retrieval score of top-k chunks after filtering/reranking |
| `source_diversity` | Number of distinct source files in top-k |
| `score_falloff` | Gap between highest and lowest first-stage score in top-k |

When reranking is enabled, result order is determined by the cross-encoder score. The reported score remains the first-stage retrieval score, so these metrics should be interpreted as diagnostics for initial candidate quality, not as direct reranker quality.

**Interpretation:**

| avg_score | Meaning |
|-----------|---------|
| >= 0.60 | Good matches - context covers the question well |
| 0.40 - 0.59 | Partial relevance - some overlap, not exact |
| < 0.40 | Weak - little alignment, chunking or query may be off |

| source_diversity | Meaning |
|------------------|---------|
| 1 - 2 | Focused - single topic/document |
| 3 - 5 | Cross-cutting - multiple sources needed |
| > 5 | Too broad - query is likely too unspecific |

| score_falloff | Meaning |
|---------------|---------|
| < 0.10 | Flat - many similarly relevant chunks |
| 0.10 - 0.30 | Healthy ranking - clear order |
| > 0.30 | Steep - only 1-2 chunks truly relevant |

### Generation Evaluation

```bash
docker compose run --rm pareto-api python -m evaluation.cli generation \
  --query "Deine Frage hier?" --top-k 5
```

**Flow:**
1. Retriever fetches candidates, filters weak matches, and reranks them when enabled
2. Generator (`gemma4:e2b`) inserts the returned chunks into the prompt and produces an answer with source citations
3. Evaluator (`gemma4:12b`) scores the result on three axes

**Metrics (0.0 - 1.0):**

| Metric | Description |
|--------|-------------|
| `context_relevance` | How well does the retrieved context help answer the question? |
| `faithfulness` | Is the answer strictly based on the context (no hallucination)? |
| `answer_relevance` | Does the answer directly address the question? |
| `total_score` | Average of the three scores above |
| `feedback` | Textual explanation of the scores |

**Interpretation:**

| Score Range | Meaning |
|-------------|---------|
| 0.00 - 0.33 | Poor - pipeline produces unusable results |
| 0.34 - 0.66 | Fair - results are partially useful |
| 0.67 - 0.90 | Good - pipeline works reliably |
| 0.91 - 1.00 | Excellent - little room for improvement |

### Batch Evaluation

```bash
# Default app-config top-k and 2 workers
docker compose run --rm pareto-api python -m evaluation.question_eval

# Custom top-k and worker count
docker compose run --rm pareto-api python -m evaluation.question_eval 20 2
```

**Flow:**
1. Parses all questions from `pareto_docs/Fragenliste KI Tool.csv`
2. Starts 2 separate worker processes and loads the embedding model, reranker, generator, and evaluator once per worker
3. Runs the full generation pipeline + LLM-as-a-Judge for each question
4. Writes results (query, answer, scores, feedback, duration) to `pareto_docs/eval_logs/eval_<timestamp>.log`
5. Continues on error - a single failing question does not abort the batch

## Examples

```bash
# Retrieval only
docker compose run --rm pareto-api python -m evaluation.cli retrieval \
  --query "Wann muss die Lohnsteuerbescheinigung ausgestellt werden?" --top-k 5

# Full pipeline
docker compose run --rm pareto-api python -m evaluation.cli generation \
  --query "Wann muss die Lohnsteuerbescheinigung ausgestellt werden?" --top-k 5
```

## File Structure

```
src/evaluation/
|-- __init__.py           # Exports Evaluator
|-- README.md             # This file
|-- cli.py                # CLI entry point (argparse: retrieval / generation)
|-- evaluator.py          # LLM-as-a-Judge core logic
|-- generation_eval.py    # Generation pipeline evaluation
|-- retrieval_eval.py     # Retrieval evaluation
`-- question_eval.py      # Batch evaluation from CSV
```

# Evaluation

Getrennte Bewertung der Retrieval- und Generation-Pipeline mittels `evaluation.cli`.

Kurz gesagt prüft die Evaluation zwei Dinge:

1. Findet das System die richtigen Textstellen in den Dokumenten?
2. Erstellt das Sprachmodell daraus eine passende und belegbare Antwort?

Die folgenden Abschnitte enthalten die technischen Aufrufe und Metriken für die weitere Entwicklung.

## Voraussetzungen

- Stack läuft (`./start.sh`)
- Das Generierungsmodell `${PARETO_LLM_MODEL:-gemma4:e2b}` ist im Compose-managed Ollama-Service verfügbar. Die Startskripte ziehen es automatisch, falls es fehlt.
- Das Evaluierungsmodell `gemma4:12b` wurde vor der Generation-Evaluation in den Compose-managed Ollama-Service geladen:
  ```bash
  docker compose exec ollama ollama pull gemma4:12b
  ```
- Pipeline einmal durchgelaufen (Chunks in der DB)

## Aufruf

Beide Modi laufen via `docker compose run` im gleichen Netzwerk wie `vectordb` und der Compose-managed Ollama-Service.

### Retrieval Evaluation (intrinsische Metriken)

```bash
docker compose run --rm pareto-api python -m evaluation.cli retrieval \
  --query "Deine Frage hier?" --top-k 5
```

**Metriken:**

- `avg_score` - Mittelwert der Cosine-Similarities der Top-k Chunks
- `source_diversity` - Anzahl unterschiedlicher Quelldateien in den Top-k
- `score_falloff` - Abstand zwischen höchstem und niedrigstem Score

**Interpretation:**

| avg_score   | Bedeutung                                                            |
|-------------|----------------------------------------------------------------------|
| >= 0.60     | Passende Chunks gefunden - Kontext deckt die Frage gut ab            |
| 0.40 - 0.59 | Teilweise relevant - Chunks haben Überschneidungen, aber nicht exakt |
| < 0.40      | Schwach - kaum Übereinstimmung, Chunking oder Query passt nicht      |

| source_diversity | Bedeutung                                                    |
|------------------|--------------------------------------------------------------|
| 1 - 2            | Fokussiert - Frage betrifft ein einzelnes Thema/ein Dokument |
| 3 - 5            | Übergreifend - mehrere Quellen nötig, Risiko Fragmentierung  |
| > 5              | Zu breit gestreut - Query ist vermutlich zu unspezifisch     |

| score_falloff | Bedeutung                                                       |
|---------------|-----------------------------------------------------------------|
| < 0.10        | Flach - viele Chunks fast gleich relevant, gut gefüllter Pool   |
| 0.10 - 0.30   | Gesunder Abfall - klare Rangordnung                             |
| > 0.30        | Steiler Abfall - nur 1-2 Chunks wirklich passend, Rest Rauschen |

### Generation Evaluation (LLM-as-a-Judge)

```bash
docker compose run --rm pareto-api python -m evaluation.cli generation \
  --query "Deine Frage hier?" --top-k 5
```

**Ablauf:**

1. Retriever holt die Top-k Chunks aus pgvector
2. Generator (`gemma4:e2b`) erstellt Antwort mit Quellenangabe
3. Evaluator (`gemma4:12b`) bewertet die Qualität

**Metriken (0.0 - 1.0):**

- `context_relevance` - Hilft der Kontext bei der Beantwortung?
- `faithfulness` - Bleibt die Antwort am Kontext, ohne zu halluzinieren?
- `answer_relevance` - Adressiert die Antwort direkt die Frage?
- `total_score` - Durchschnitt der drei Scores
- `feedback` - Textuelle Erklärung der Bewertung

## Interpretationshilfe

| Score       | Bedeutung                                           |
|-------------|-----------------------------------------------------|
| 0.00 - 0.33 | Schlecht - Pipeline liefert unbrauchbare Ergebnisse |
| 0.34 - 0.66 | Mittel - Ergebnisse sind teilweise brauchbar        |
| 0.67 - 0.90 | Gut - Pipeline arbeitet zuverlässig                 |
| 0.91 - 1.00 | Sehr gut - kaum Verbesserungspotenzial              |

### Batch-Evaluation aller Fragen aus der CSV

```bash
docker compose run --rm pareto-api python -m evaluation.question_eval
```

Optional mit eigenem `top_k` und Worker-Anzahl. Ohne Argumente nutzt die Batch-Evaluation
`retrieval.chunks_to_retrieve` aus `app_config.json` und 2 Worker:

```bash
docker compose run --rm pareto-api python -m evaluation.question_eval 20 2
```

**Ablauf:**

1. Parst alle Fragen aus `pareto_docs/Fragenliste KI Tool.csv`
2. Startet 2 separate Worker-Prozesse und lädt pro Worker Embedding-Modell, Reranker, Generator und Evaluator einmal
3. Ruft für jede Frage die komplette Generation-Pipeline inkl. LLM-as-a-Judge-Bewertung auf
4. Schreibt Ergebnisse (Query, Answer, Scores, Feedback, Dauer) in `pareto_docs/eval_logs/eval_<timestamp>.log`
5. Läuft bei Fehlern weiter - eine fehlschlagende Frage bricht den Rest nicht ab

## Beispiele

```bash
# Nur Retrieval testen
docker compose run --rm pareto-api python -m evaluation.cli retrieval \
  --query "Wann muss die Lohnsteuerbescheinigung ausgestellt werden?" --top-k 5

# Komplette Pipeline testen
docker compose run --rm pareto-api python -m evaluation.cli generation \
  --query "Wann muss die Lohnsteuerbescheinigung ausgestellt werden?" --top-k 5
```

## Dateistruktur

```
src/evaluation/
|-- __init__.py          # Exportiert Evaluator
|-- README.md            # Diese Datei
|-- cli.py               # CLI-Einstieg (argparse)
|-- evaluator.py         # LLM-as-a-Judge Kernlogik
|-- generation_eval.py   # Generation-Evaluation
|-- question_eval.py     # Batch-Evaluation aller CSV-Fragen
`-- retrieval_eval.py    # Retrieval-Evaluation
```

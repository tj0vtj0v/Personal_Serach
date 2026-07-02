// @master: ../main.typ

= State-of-the-Art-Analyse

== Einordnung der Retrieval-Komponente

Für das Projekt ist vor allem wichtig, wie zuverlässig relevante Informationen aus den Handbüchern gefunden werden. Das Sprachmodell kann nur dann eine gute Antwort formulieren, wenn vorher passende Textstellen bereitgestellt werden.

Retrieval-Augmented Generation (RAG) hat sich als zentrale Architektur zur Verbesserung der Faktentreue und Aktualität von Sprachmodellen etabliert. Während frühe Arbeiten den Fokus stark auf die Leistungsfähigkeit des zugrunde liegenden Large Language Models (LLM) legten, zeigt aktuelle Forschung zunehmend, dass die Retrieval-Komponente einen großen Einfluss auf die Gesamtqualität eines RAG-Systems besitzt. @lewis_rag_2020 @gao_rag_survey_2023

Neuere Studien zur Robustheit von RAG-Systemen zeigen, dass Unterschiede zwischen verschiedenen LLMs deutlich reduziert werden, wenn qualitativ hochwertiges Retrieval gewährleistet ist. Daraus ergibt sich ein wichtiger Schluss für lokale Systeme mit begrenzten Ressourcen: Kleinere Modelle können teilweise durch besseres Retrieval kompensiert werden. @rag_robustness_2024

== Architektur moderner Retrieval-Pipelines

Der Stand der Technik hat sich von einfachen Vektor-Suchen hin zu mehrstufigen Retrieval-Pipelines entwickelt. Eine typische moderne Pipeline umfasst:

- Transformation der Anfrage in einen Embedding-Vektor
- initiales Retrieval, zum Beispiel dichte oder hybride Suche
- Reranking der Kandidaten
- Übergabe der Top-K-Dokumente an das LLM

Diese mehrstufige Architektur ermöglicht es, zunächst effizient eine große Kandidatenmenge zu durchsuchen und anschließend die Relevanz durch rechenintensivere Verfahren zu verfeinern. Besonders der Einsatz von Reranking-Modellen stellt dabei einen Fortschritt gegenüber klassischen RAG-Systemen dar. @gao_rag_survey_2023 @self_rag_2024

== Embedding-Modelle als Qualitätsfaktor

Embedding-Modelle wandeln Text in Vektoren um. Diese Vektoren sollen die Bedeutung eines Textes so darstellen, dass ähnliche Inhalte auch bei unterschiedlicher Wortwahl gefunden werden können. Die Wahl des Embedding-Modells beeinflusst deshalb direkt, welche Kandidaten später an das Sprachmodell übergeben werden.

Zu den aktuell leistungsfähigen Modellen zählen:

- BAAI bge-large-en-v1.5 @bge_embeddings_2023
- E5 (multilingual embeddings) @wang_e5_2022
- INSTRUCTOR Embeddings @instructor_embeddings_2023

Diese Modelle wurden speziell für semantisches Retrieval optimiert und zeigen in Benchmarks wie dem Massive Text Embedding Benchmark (MTEB) eine gute Performance. @mteb_benchmark_2023 Aktuelle Arbeiten zeigen konsistent, dass die Qualität der Embeddings die Qualität der initialen Kandidatenmenge direkt beeinflusst und damit eine zentrale Obergrenze für die nachgelagerte Generationsqualität setzt. @karpukhin_dense_retrieval_2020 @mteb_benchmark_2023

== Dense Retrieval, Sparse Retrieval und Hybridansätze

Moderne Retrieval-Systeme kombinieren unterschiedliche Suchparadigmen.

=== Dense Retrieval

Beim dichten Retrieval werden semantische Ähnlichkeiten im Vektorraum genutzt. Diese Methode ist besonders effektiv bei: @karpukhin_dense_retrieval_2020

- paraphrasierten Anfragen
- semantisch ähnlichen, aber lexikalisch unterschiedlichen Texten

=== Sparse Retrieval

Klassische Verfahren wie BM25 basieren auf lexikalischen Übereinstimmungen und sind weiterhin relevant, insbesondere bei: @robertson_bm25

- exakten Begriffen
- Fachterminologie
- seltenen Keywords

=== Hybrid Retrieval

Der aktuelle Stand der Technik ist die Kombination beider Ansätze. Systeme wie Weaviate integrieren sowohl dichte als auch lexikalische Suche. @weaviate_hybrid_search

Hybridverfahren kombinieren semantische und lexikalische Signale und werden in der Praxis als robuster Ansatz für unterschiedliche Suchanfragen eingesetzt. Die tatsächliche Qualitätssteigerung ist jedoch daten- und parameterabhängig, zum Beispiel von Gewichtung und Fusion-Strategie. @weaviate_hybrid_search

== Reranking als Schlüsseltechnologie

Ein wesentlicher Fortschritt moderner RAG-Systeme ist der Einsatz von Cross-Encoder-Rerankern.

Beispiele hierfür sind:

- bge-reranker-large @bge_reranker_2023
- jina-reranker-v2-base-multilingual @jina_reranker_2024
- monoT5 @nogueira_monot5_2020

Im Gegensatz zu Embedding-basierten Verfahren bewerten Cross-Encoder die Relevanz eines Dokuments im direkten Kontext der Anfrage. Dadurch entsteht eine präzisere Rangfolge der Ergebnisse.

Empirische Arbeiten zeigen, dass ein zusätzlicher Reranking-Schritt die Qualität der finalen Top-K-Rangfolge gegenüber rein bi-encoderbasierten Stufen verbessern kann. Für mehrsprachige Dokumentbestände sind multilingual trainierte Reranker besonders relevant. Eine pauschale Überlegenheit gegenüber der Wahl eines leistungsfähigeren LLM lässt sich daraus jedoch nicht direkt ableiten. @nogueira_monot5_2020 @bge_reranker_2023 @jina_reranker_2024

== Chunking-Strategien und Kontextrepräsentation

Die Aufteilung von Dokumenten in kleinere Einheiten, sogenannte Chunks, ist ein kritischer Faktor. @gao_rag_survey_2023 Wenn ein Chunk zu groß ist, enthält er oft zu viele irrelevante Informationen. Wenn er zu klein ist, kann wichtiger Kontext verloren gehen.

Klassische Verfahren:

- feste Chunk-Größen
- einfacher umzusetzen, aber oft nicht optimal

Moderne Ansätze:

- semantisches Chunking, satz- oder abschnittsbasiert
- adaptive Chunk-Größen abhängig vom Inhalt @gao_rag_survey_2023

Eine ungeeignete Chunking-Strategie kann dazu führen, dass relevante Informationen fragmentiert oder aus dem Kontext gerissen werden. Dies wirkt sich direkt negativ auf die Retrieval-Qualität aus. @gao_rag_survey_2023

== Einfluss von Hyperparametern

Neben Modellentscheidungen spielen auch Konfigurationsparameter eine entscheidende Rolle:

- Anzahl der zurückgegebenen Dokumente (Top-K)
- Chunk-Größe und Overlap
- Ähnlichkeitsmetriken, zum Beispiel Cosine Similarity

Diese Parameter beeinflussen sowohl die Präzision als auch die Vollständigkeit der Retrieval-Ergebnisse und müssen daher sorgfältig abgestimmt werden. @gao_rag_survey_2023

== Generation mit Open-Weight-KI-Modellen

Für Open-Weight-Modelle zeigen aktuelle Studien vor allem einen klaren Trade-off zwischen Genauigkeit, Latenz und Speicherbedarf. Je nach Aufgabenprofil und Prompting-Strategie entstehen unterschiedliche Pareto-Optima; ein universell bestes Modell lässt sich daraus nicht ableiten. @efficiency_vs_accuracy_2026

Insbesondere für lokale Deployments mit begrenzten Ressourcen können kleinere Modelle eine praktikable Option sein, wenn Kosten und Antwortzeit priorisiert werden. Gleichzeitig berichten aktuelle Benchmarks weiterhin messbare Genauigkeitslücken in anspruchsvollen Szenarien, wodurch eine belastbare Modellwahl immer auf den Ziel-Use-Case abgestimmt werden muss. @small_model_benchmark_2026

== Evaluierung von Retrieval-Systemen

Für eine wissenschaftlich fundierte Analyse ist die Evaluation der Retrieval-Komponente essenziell. Übliche Metriken sind: @gao_rag_survey_2023

- Recall
- Precision
- Mean Reciprocal Rank (MRR)
- Normalized Discounted Cumulative Gain (nDCG)

Die isolierte Bewertung des Retrievals ermöglicht eine klare Identifikation von Engpässen im System. @gao_rag_survey_2023

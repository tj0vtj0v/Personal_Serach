// @master: ../main.typ

#let methodik(student, student2, student3, student4, student5) = [
= Methodik

== KI Nutzung
Im Rahmen der Erstellung dieser Arbeit wurden KI-gestützte Werkzeuge (insbesondere ChatGPT von OpenAI) unterstützend eingesetzt. Die Nutzung beschränkte sich auf sprachliche Überarbeitungen, Strukturierungshilfen sowie stilistische Formulierungsvorschläge. Die inhaltliche Ausarbeitung, Analyse, Bewertung der Ergebnisse sowie die Auswahl und Interpretation der wissenschaftlichen Quellen erfolgten vollständig eigenständig. Für sämtliche Inhalte dieser Arbeit tragen die Verfasser die alleinige Verantwortung.

== Arbeitspakete und Verantwortlichkeiten

Die Projektarbeit wurde in mehrere Arbeitspakete gegliedert, um Architektur, Implementierung, Evaluation und Dokumentation klar voneinander abzugrenzen. Dabei ist zu beachten, dass sich der zeitliche Aufwand der einzelnen Module teilweise deutlich unterschied, sodass einzelne Gruppenmitglieder nahezu ausschließlich in bestimmten Bereichen tätig waren. Die folgende Übersicht zeigt die hauptsächlichen Verantwortlichkeiten innerhalb des Teams.
#figure(
  table(
    columns: (0.65fr, 2.4fr, 1.45fr),
    inset: 4pt,
    align: (left, left, left),
    [*Bereich*], [*Arbeitspaket*], [*Verantwortlich*],
    [PM], [Allgemeines Projektmanagement], [#student],
    [WP-01], [Shared Architecture, Repository Baseline, and Common Contracts], [#student],
    [WP-02], [Document Ingestion and Normalization Pipeline], [#student4],
    [WP-03], [Chunking, Embeddings, and Vector Database Indexing], [#student2],
    [WP-04], [Retrieval Pipeline with Exact Search, Semantic Search, and Reranking], [#student2],
    [WP-05], [Grounded Answer Generation and Citation Handling], [#student2, #student],
    [WP-06], [Local User Interface and Direct Interaction Flow], [#student3],
    [WP-07], [Evaluation Dataset, Retrieval Checks, and Quality Review], [#student5],
    [WP-08], [README, Documentation, and Reproducible Project Setup], [#student3],
    [WP-09], [Demo Readiness and Final Technical Review], [#student],
  ),
  caption: [Arbeitspakete und Verantwortlichkeiten im Projekt],
)
]

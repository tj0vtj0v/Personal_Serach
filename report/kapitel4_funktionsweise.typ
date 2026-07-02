// @master: ../main.typ

= Funktionsweise eines RAG-Systems

Retrieval-Augmented Generation (RAG) beschreibt ein System, bei dem ein Sprachmodell nicht nur aus seinem eigenen Trainingswissen antwortet. Vor der Antwort wird zuerst in einer externen Wissensbasis gesucht. Die gefundenen Textstellen werden dem Modell zusammen mit der Frage übergeben. Dadurch kann die Antwort stärker auf vorhandene und überprüfbare Quellen gestützt werden.

Für Nutzer bedeutet das: Sie stellen eine Frage, das System sucht passende Informationen in den Dokumenten und erstellt daraus eine Antwort mit Quellenangabe. Gerade bei internen Prozesshandbüchern ist das wichtig, weil Antworten nachvollziehbar bleiben müssen und nicht frei erfunden werden dürfen.

Technisch kombiniert RAG klassische Informationssuche mit generativer KI. Laut McKinsey & Company @mckinsey2024rag eignet sich dieser Ansatz besonders für wissensintensive Anwendungen, da aktuelle und domänenspezifische Inhalte zur Laufzeit eingebunden werden können. Auch IBM beschreibt RAG als Verbindung zwischen Informationsretrieval und generativer KI. @ibm2024rag

== Dokumente vorbereiten

Bevor Fragen beantwortet werden können, müssen die Dokumente für die Suche vorbereitet werden. Dazu werden die Inhalte aus den Dateien gelesen, bereinigt und in kleinere Abschnitte aufgeteilt. Diese Abschnitte werden als Chunks bezeichnet. Ein Chunk sollte groß genug sein, um eine Information verständlich zu enthalten, aber klein genug, damit die Suche gezielt arbeiten kann.

Zusätzlich werden Informationen zur Quelle gespeichert, zum Beispiel Dateiname, Seitenzahl oder Abschnittsname. Diese Metadaten sind wichtig, damit eine spätere Antwort wieder auf das Originaldokument zurückgeführt werden kann.

Für die semantische Suche werden die Textabschnitte in Embeddings umgewandelt. Ein Embedding ist eine numerische Darstellung der Bedeutung eines Textes. Texte mit ähnlichem Inhalt liegen dadurch näher beieinander und können auch dann gefunden werden, wenn nicht exakt dieselben Wörter verwendet werden. @mckinsey2024rag Die Qualität dieser Vorbereitung beeinflusst direkt, wie gut später die richtigen Textstellen gefunden werden. @nvidia2024rag

== Fragen beantworten

Wenn ein Nutzer eine Frage stellt, sucht das System zuerst passende Abschnitte in der vorbereiteten Wissensbasis. Diese Suche wird Retrieval genannt. Die gefundenen Abschnitte bilden den Kontext für die Antwort.

Erst danach wird das Sprachmodell verwendet. Es bekommt die ursprüngliche Frage und die gefundenen Textstellen. Die Aufgabe des Modells ist es, daraus eine verständliche Antwort zu formulieren und die genutzten Quellen anzugeben. Im Gegensatz zu einer normalen Dokumentensuche erhält der Nutzer dadurch nicht nur eine Trefferliste, sondern eine direkt nutzbare Antwort.

Technisch besteht dieser Ablauf aus Anfrageverarbeitung, Retrieval, Kontextauswahl und Generierung. Moderne Systeme können zusätzliche Schritte wie Reranking, hybride Suche oder Kontextfusion ergänzen, um die Qualität der gefundenen Abschnitte zu verbessern. @nvidia2024rag @mdpi2025rag Die Trennung dieser Schritte ist wichtig, weil Suche und Antwortgenerierung getrennt bewertet und verbessert werden können.

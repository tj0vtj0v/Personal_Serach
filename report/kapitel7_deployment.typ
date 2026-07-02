// @master: ../main.typ

= Deployment

Das Gesamtsystem ist als containerisierte Anwendung konzipiert und wird über Docker Compose bereitgestellt. Für Anwender bedeutet das, dass die benötigten Dienste gemeinsam gestartet und gestoppt werden können. Für die Entwicklung erleichtert diese Struktur eine reproduzierbare Ausführungsumgebung. Die Konfiguration wurde erfolgreich unter Windows, Ubuntu und Fedora getestet.

== Systemvoraussetzungen und Konfiguration

Voraussetzung für die Inbetriebnahme ist eine funktionsfähige Docker-Installation einschließlich Docker Compose. Darüber hinaus benötigt LibreChat eine lokale `.env`-Datei im Verzeichnis `LibreChat/`. Die Startskripte erstellen diese Datei aus `LibreChat/.env.example`, falls sie lokal noch nicht vorhanden ist.

Für Evaluierungs- und Testzwecke kann diese automatisch erzeugte Demo-Konfiguration verwendet werden. Von einer produktiven Nutzung dieser Beispielwerte wird jedoch ausdrücklich abgeraten, da sie vordefinierte Standardwerte für sicherheitskritische Parameter wie Datenbankzugangsdaten und API-Schlüssel enthält. Die damit verbundenen Sicherheitsrisiken werden in @sec-security gesondert behandelt. Für einen produktionsnahen Betrieb wird empfohlen, die Umgebungsvariablen eigenständig zu definieren, die lokale `.env`-Datei ungetrackt zu halten und Geheimnisse sorgfältig zu verwalten.

== Dienste des Systems

Der Docker-Compose-Stack umfasst die folgenden Dienste. Zusammen stellen sie Chat-Oberfläche, Dokumentensuche, Antwortgenerierung und die dafür nötige Datenhaltung bereit:

- *pareto-api*: Die projektspezifische Backend-API. Sie übernimmt die Suche nach passenden Textstellen und die Antwortgenerierung.
- *librechat*: Das webbasierte Chat-Frontend, über das Nutzer mit dem System interagieren.
- *mongodb*: Persistenzdatenbank für LibreChat-Nutzerdaten und Konversationsverläufe.
- *meilisearch*: Volltextsuchmaschine für die interne Indexierung von LibreChat.
- *vectordb*: Eine PostgreSQL-Instanz mit der pgvector-Erweiterung, die als Vektordatenbank für das Retrieval dient.
- *ollama*: Lokaler LLM-Dienst für Antwortgenerierung und Evaluation.
- *pareto-indexer*: Ein separater Worker auf Basis desselben Images wie die Pareto-API, der die Ingestion- und Indexing-Pipeline regelmäßig ausführt.
- *rag_api*: Die LibreChat-eigene RAG-API. Sie ist Teil des LibreChat-Stacks, wird aber nicht als primärer Pfad für die Pareto-Antworten verwendet.

== Start und Beenden des Systems

Für das geordnete Starten und Beenden des Systems werden plattformspezifische Skripte bereitgestellt. Unter Windows wird das System über das PowerShell-Skript gestartet. Unter Linux und macOS erfolgt der Start über das Shell-Skript:

#figure(
  caption: [Start Skripte],
)[
  #align(left)[
    #box(
      inset: 10pt,
      stroke: luma(180),
      radius: 4pt,
      fill: luma(245),
    )[
```
.\start.ps1     # Für Windows

bash start.sh   # Für Linux
```
]]]

Zum geordneten Herunterfahren des Stacks stehen analoge Stopp-Skripte zur Verfügung:

#figure(
  caption: [Stop Skripte],
)[
  #align(left)[
    #box(
      inset: 10pt,
      stroke: luma(180),
      radius: 4pt,
      fill: luma(245),
    )[
```
.\stop.ps1     # Für Windows

bash stop.sh   # Für Linux
```
]]]

Das direkte Beenden über `Ctrl+C` oder `docker compose down` ist ebenfalls möglich, wird jedoch nicht empfohlen, da die Stopp-Skripte sicherstellen, dass alle Container sauber terminiert und persistente Volumes konsistent hinterlassen werden.

== Initialisierung der Wissensbasis

Bei jedem Systemstart wird die Chunking- und Ingestion-Pipeline automatisch ausgeführt. Dokumente werden aus dem konfigurierten Quellverzeichnis eingelesen, verarbeitet und als Vektorrepräsentationen in der pgvector-Datenbank gespeichert. Zusätzlich führt der Dienst `pareto-indexer` die Pipeline in einem festen Intervall erneut aus.

Bei einem Pipeline-Lauf werden die Abschnitte vorhandener Dateien ersetzt und Abschnitte gelöschter Dateien entfernt. Dadurch bleibt die Wissensbasis nach dem Start auf dem Stand der konfigurierten Dokumente. Eine Optimierung, die unveränderte Dateien überspringt und nur tatsächlich geänderte Dokumente neu verarbeitet, ist derzeit noch offen.

Die zentrale RAG-Konfiguration liegt in `app_config.json`. Dort werden unter anderem Dokumentquellen, Chunking-Parameter, Retrieval-Grenzwerte, Reranking-Modell und System-Prompt festgelegt. Die Relevanzschwelle `min_relevance_score` gehört zur Retrieval-Konfiguration. Die Antwortgenerierung übernimmt die vom Retrieval gelieferten Chunks direkt in den Kontext und filtert sie nicht erneut.

== Erstmalige Einrichtung und Nutzung

Nach erfolgreichem Start ist das LibreChat-Frontend unter `http://localhost:3080` erreichbar. Bei der erstmaligen Inbetriebnahme muss zunächst ein Nutzerkonto über die Registrierungsseite des Frontends angelegt werden. Anschließend ist eine Anmeldung mit diesem Konto erforderlich.

Um das RAG-System zu nutzen, muss im LibreChat-Interface zur Anbieterauswahl navigiert werden. Dort steht unter dem Eintrag *Pareto4Proc2* das entsprechende Modell zur Auswahl bereit. Nach der Auswahl dieses Modells ist das System vollständig einsatzbereit und beantwortet Anfragen auf Basis der indexierten Prozesshandbücher.

== Hardwareanforderungen

Das System wurde bewusst mit einem kompakten Sprachmodell konzipiert und getestet. Als Standard-LLM für die Generation der Antwort kommt Gemma 4 (2B Parameter) zum Einsatz, das über Ollama lokal bereitgestellt wird. Das Embedding-Modell `all-MiniLM-L6-v2` ist ebenfalls sehr ressourcenschonend. Durch diese Entscheidung sind die Mindesthardwareanforderungen bewusst niedrig gehalten, sodass der Prototyp grundsätzlich auch auf einem handelsüblichen Laptop lauffähig ist. Die Antwortzeiten sind in diesem Fall jedoch deutlich erhöht, da die Inferenz rein CPU-basiert erfolgt.

Für das Reranking wird zusätzlich ein lokaler Cross-Encoder eingesetzt. Standardmäßig wird `jinaai/jina-reranker-v2-base-multilingual` verwendet. Das Dockerfile lädt sowohl das Embedding-Modell als auch den Reranker bereits während des Image-Builds in den lokalen Hugging-Face-Cache. Dadurch kann der Offline-Compose-Stack mit `HF_HUB_OFFLINE=1` und `TRANSFORMERS_OFFLINE=1` starten, sofern das Image zuvor einmal mit Netzwerkzugriff gebaut wurde. Wird das Reranking-Modell in der Konfiguration geändert, muss das Image mit demselben Modell erneut gebaut werden.

Das Pareto-Image installiert standardmäßig eine CPU-only-Version von PyTorch. Dadurch werden große CUDA-Pakete im normalen Build vermieden und der Offline-Export des Images bleibt kleiner. Falls GPU-Unterstützung innerhalb des Pareto-Containers benötigt wird, kann der Build über das Argument `ENABLE_CUDA=true` auf eine CUDA-fähige PyTorch-Installation umgestellt werden.

Für den produktionsnahen Betrieb mit akzeptablen Antwortzeiten wird eine dedizierte GPU mit mindestens 12 GB VRAM empfohlen. Dies ermöglicht die GPU-beschleunigte Inferenz über Ollama und erlaubt bei Bedarf den Wechsel auf leistungsfähigere Modelle mit mehr Parametern. Bei höherem Nutzungsaufkommen oder dem parallelen Betrieb mehrerer Anfragen kann entsprechend leistungsstärkere Hardware erforderlich sein.

#figure(
  table(
    columns: (auto, auto, auto),
    align: (left, center, center),
    table.header([*Komponente*], [*Minimum (Test)*], [*Empfohlen (Produktion)*]),
    [CPU], [6 Kerne], [8+ Kerne],
    [RAM], [16 GB], [32 GB+],
    [GPU / VRAM], [— (CPU-Inferenz)], [NVIDIA GPU, ≥ 12 GB VRAM],
    [Festplattenplatz], [20 GB], [40 GB+],
  ),
  caption: [Hardwareanforderungen für Test- und Produktionsbetrieb],
)

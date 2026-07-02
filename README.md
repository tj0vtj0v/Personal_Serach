# Pareto4Proc2

Pareto4Proc2 ist ein lokaler Frage-Antwort-Prototyp für die Pareto Kanzlei GmbH.
Das System liest interne Prozesshandbücher aus `pareto_docs/` ein und beantwortet Fragen auf Basis dieser Dokumente.

Die Idee ist einfach: Mitarbeitende stellen eine Frage in einer Chat-Oberfläche. Das System sucht passende Stellen in den vorhandenen Handbüchern, formuliert daraus eine Antwort und zeigt die genutzten Quellen an.

Für die technische Umsetzung wird Retrieval-Augmented Generation (RAG) genutzt. Dadurch antwortet das Sprachmodell nicht nur aus seinem eigenen Trainingswissen, sondern bekommt vorher passende Textstellen aus den Handbüchern als Grundlage.

---

## Nutzung

Um das Projekt zu starten liegen Start- und Stop-Skripte bei.

### Linux

Das System starten:

```bash
bash start.sh
```

Ohne Modell-Download starten, wenn Docker-Images und das Ollama-Modell bereits lokal vorhanden sind:

```bash
bash start_offline.sh
```

Das System stoppen:

```bash
bash stop.sh
```

### Windows

Das System starten:

```powershell
.\start.ps1
```

Ohne Modell-Download starten, wenn Docker-Images und das Ollama-Modell bereits lokal vorhanden sind:

```powershell
.\start_offline.ps1
```

Das System stoppen:

```powershell
.\stop.ps1
```

---

## Architektur

### Allgemeine Erklärung

Das System besteht aus drei Hauptteilen:

1. **Chat-Oberfläche:** Hier stellt der Nutzer seine Frage.
2. **Such- und Antwortlogik:** Hier werden passende Textstellen aus den Handbüchern gesucht und für die Antwort vorbereitet.
3. **Lokales Sprachmodell:** Hier wird die Antwort aus den gefundenen Textstellen formuliert.

Die Dokumente bleiben lokal. Es wird kein externer Cloud-Dienst benötigt, um die Fragen zu beantworten.

### Technische Details

- **LibreChat** - Chat-Frontend unter `localhost:3080`
- **pareto-api** - eigenes RAG-Backend für Suche, Kontextaufbau und Antwortgenerierung
- **vectordb / pgvector** - lokale Vektordatenbank für die durchsuchbaren Textabschnitte
- **Ollama** - lokaler LLM-Dienst für die Antwortgenerierung mit `gemma4:e2b`
- **mongodb / meilisearch** - Hilfsdienste, die LibreChat für Nutzer-, Sitzungs- und Suchdaten benötigt
- **rag_api** - LibreChats eigene RAG-API, aktuell nicht der primäre Pfad für die Pareto-Antworten

### Datenfluss

Allgemein:

1. PDF- und Word-Dokumente werden eingelesen.
2. Die Inhalte werden in kleinere, thematisch passende Abschnitte aufgeteilt.
3. Diese Abschnitte werden suchbar in der lokalen Datenbank abgelegt.
4. Eine Nutzerfrage wird mit den gespeicherten Abschnitten verglichen.
5. Die besten Treffer werden an das lokale Sprachmodell übergeben.
6. Das Modell formuliert eine Antwort mit Quellenangaben.

Technisch:

1. PDF/DOCX -> `src/ingestion/run_pipeline.py` -> Text extrahieren -> tokenbasiertes semantisches Chunken -> Embeddings (`all-MiniLM-L6-v2`) -> pgvector
2. Frage in LibreChat -> LibreChat ruft `pareto-api:8000/v1/chat/completions` auf (Custom-Endpoint "Pareto4Proc2")
3. `pareto-api` -> Chunks aus pgvector holen -> Relevanzfilter -> lokales Reranking -> Prompt bauen -> Ollama (`gemma4:e2b`) -> Antwort mit Quellen

---

## Quickstart

### Voraussetzungen

- Docker & Docker Compose v2.40+
- Netzwerkzugriff beim ersten Start, damit Docker-Images und das Ollama-Modell geladen werden können
- LibreChat als Git-Submodule initialisiert:

```bash
git submodule update --init --recursive
```

### Starten

```bash
./start.sh
```

Das Skript:

1. Entfernt alte LibreChat-Container
2. Erstellt `LibreChat/.env` aus `LibreChat/.env.example`, falls lokal noch keine Datei vorhanden ist
3. Prüft die benötigten Datenverzeichnisse
4. Baut die Images für `pareto-api` und `pareto-indexer`
5. Startet alle Dienste inklusive Compose-managed Ollama
6. Wartet auf Ollama und lädt `${PARETO_LLM_MODEL:-gemma4:e2b}`, falls das Modell fehlt
7. Wartet auf die Vektordatenbank
8. Führt die Ingestion-Pipeline aus und indexiert PDFs/DOCX aus `pareto_docs/`
9. Stellt LibreChat unter **http://localhost:3080** bereit

Für Offline-Starts nutzen `start_offline.sh` und `start_offline.ps1` die Datei `docker-compose.offline.yml`. Diese Variante enthält keinen `ollama-pull`-Service und zieht keine Docker-Images für vorkonfigurierte Dienste nach. Das konfigurierte Modell `${PARETO_LLM_MODEL:-gemma4:e2b}` muss bereits in der Compose-verwalteten Ollama-Volume vorhanden sein. Das Pareto-Image lädt beim Build außerdem das Embedding-Modell `all-MiniLM-L6-v2` und den Reranker `jinaai/jina-reranker-v2-base-multilingual` in den lokalen Hugging-Face-Cache; für Offline-Betrieb muss das Image deshalb einmal mit Netzwerkzugriff gebaut worden sein.

Das Pareto-Image nutzt standardmäßig CPU-only PyTorch, um große CUDA-Downloads zu vermeiden. Für CUDA-Unterstützung kann der Build explizit mit `ENABLE_CUDA=true` gestartet werden:

```bash
ENABLE_CUDA=true docker compose build pareto-api pareto-indexer
```

### Custom-Endpoint in LibreChat

Der Endpoint **Pareto4Proc2** wird automatisch über `librechat.yaml` registriert.
Nach dem Start erscheint das Modell in der Modell-Auswahl von LibreChat.

### Stoppen

```bash
./stop.sh
```

### Neu bauen nach Code-Änderung

```bash
./start.sh --rebuild
```

Oder selektiv:

```bash
docker compose build pareto-api
docker compose up -d pareto-api
```

---

## Komponenten

| Service | Image | Port | Beschreibung |
|---------|-------|------|--------------|
| `pareto-api` | eigenes Dockerfile | 8000 (intern) | RAG-Backend für Suche, Kontext und Antwort |
| `librechat` | `registry.librechat.ai/...` | 3080 | Chat-Frontend |
| `mongodb` | `mongo:8.0` | 27017 | LibreChat-Datenbank |
| `meilisearch` | `getmeili/meilisearch:v1.35` | 7700 | LibreChat-Volltextsuche |
| `vectordb` | `pgvector/pgvector:0.8` | 5432 | Vektordatenbank |
| `ollama` | `ollama/ollama:latest` | 11434 (intern) | Lokaler LLM-Dienst |
| `pareto-indexer` | eigenes Dockerfile | - | Wiederholt die Dokumentenindexierung nach Zeitplan |
| `rag_api` | `registry.librechat.ai/...` | - | LibreChat-eigene RAG-API, nicht primärer Pareto-Pfad |

### Ports

- `librechat` exponiert **3080** nach außen
- `pareto-api` läuft **nur im Docker-Netzwerk**, nicht vom Host aus erreichbar

---

## Projektstruktur

```text
pareto4proc2/
|-- docker-compose.yml       # Orchestrierung aller Dienste
|-- docker-compose.offline.yml # Offline-Orchestrierung ohne ollama-pull
|-- app_config.json           # Zentrale RAG-Konfiguration
|-- start.sh                 # Start-Skript für Linux
|-- start_offline.sh         # Offline-Start-Skript für Linux
|-- stop.sh                  # Stop-Skript für Linux
|-- start.ps1                # Start-Skript für Windows
|-- start_offline.ps1        # Offline-Start-Skript für Windows
|-- stop.ps1                 # Stop-Skript für Windows
|-- librechat.yaml           # Custom-Endpoint-Definition für LibreChat
|-- LibreChat/               # Git-Submodule: LibreChat Fork
|-- pareto_docs/             # Zu indizierende PDFs/DOCX
|-- src/
|   |-- api/                 # HTTP-API für LibreChat
|   |-- common/              # Gemeinsame Datentypen und Hilfslogik
|   |-- database/            # Datenbankzugriff
|   |-- generation/          # Antwortgenerierung
|   |-- ingestion/           # PDF/DOCX-Text-Extraktion
|   |-- indexing/            # Chunken, Embedding und Speichern
|   `-- retrieval/           # Suche nach passenden Textabschnitten
`-- docs/                    # Architektur- und Projektdokumentation
```

---

## Wichtige Dateien

- **`docker-compose.yml`** - alle Dienste und ihre Konfiguration
- **`docker-compose.offline.yml`** - Dienste ohne `ollama-pull` für Offline-Starts
- **`app_config.json`** - zentrale Konfiguration für Dokumente, tokenbasiertes Chunking, Retrieval, Reranking und System Prompt
- **`start.sh` / `start.ps1`** - Start des lokalen Systems
- **`start_offline.sh` / `start_offline.ps1`** - Start ohne Modell-Download
- **`librechat.yaml`** - Custom-Endpoint **Pareto4Proc2**
- **`src/api/service.py`** - Einstiegspunkt für Chat-Anfragen
- **`src/retrieval/data_retriever.py`** - Suche, Relevanzfilterung und Reranking passender Textabschnitte
- **`src/generation/answer_generator.py`** - Antwortgenerierung aus den gelieferten Kontext-Chunks mit Quellen
- **`src/ingestion/run_pipeline.py`** - Einlesen und Indexieren der Dokumente

---

## Fehlersuche

```bash
# Status aller Container
docker compose ps

# Logs eines Dienstes
docker compose logs -f librechat
docker compose logs -f pareto-api

# Pipeline manuell neu starten
docker compose run --rm pareto-api python -m ingestion.run_pipeline

# API direkt testen (innerhalb des Docker-Netzwerks)
docker compose exec pareto-api python3 -c "
import urllib.request, json
body = json.dumps({'messages': [{'role': 'user', 'content': 'Deine Frage'}]}).encode()
req = urllib.request.Request('http://localhost:8000/v1/chat/completions', data=body, headers={'Content-Type': 'application/json'})
resp = urllib.request.urlopen(req, timeout=60)
print(json.loads(resp.read())['choices'][0]['message']['content'])
"
```

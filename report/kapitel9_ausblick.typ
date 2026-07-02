// @master: ../main.typ

= Ausblick

Der vorliegende Prototyp demonstriert die grundsätzliche Eignung eines RAG-basierten Ansatzes für die Erschließung interner Prozesshandbücher in einer steuerberatenden Kanzlei. Gleichwohl bestehen zahlreiche Ansatzpunkte für eine Weiterentwicklung des Systems, die im Folgenden nach funktionalen, nicht-funktionalen und langfristigen Gesichtspunkten gegliedert werden.

Allgemein liegen die nächsten Schritte in drei Bereichen: bessere Antwortqualität, sicherer Betrieb und einfachere Wartung der Dokumentenbasis. Die folgenden Punkte beschreiben diese Bereiche genauer.

== Funktionale Erweiterungen

Ein unmittelbarer Mehrwert für den Praxiseinsatz wäre durch die Anbindung an Microsoft-Login erreichbar, da die Kanzlei bereits über eine entsprechende Azure-Infrastruktur verfügt. Dies würde die Nutzerverwaltung vereinheitlichen und die Sicherheit der Authentifizierung erhöhen.

Die Qualität der generierten Antworten ließe sich durch den Einsatz spezialisierter Sprachmodelle mit juristischem oder steuerrechtlichem Fokus weiter steigern. Aktuelle allgemeine Modelle können domänenspezifische Nuancen im Steuerrecht möglicherweise nicht vollständig erfassen.

Auf der Ebene der verarbeiteten Inhalte bieten sich mehrere Erweiterungen an: Die Unterstützung weiterer Dateiformate wie HTML oder TXT würde den Anwendungsbereich der Ingestion-Pipeline verbreitern. Ebenso wäre die Fähigkeit zur Verarbeitung und Anzeige von Bildinhalten — etwa gescannten Formularen oder Grafiken aus Handbüchern — eine sinnvolle Ergänzung. Darüber hinaus sollte die Dokumentenaktualisierung inkrementell ausgebaut werden, sodass unveränderte Dateien erkannt und beim erneuten Indexieren übersprungen werden können.

Für eine verbesserte Nachvollziehbarkeit wäre die direkte Verlinkung der Quellenangaben in die Originaldokumente wünschenswert. PDF-Quellen enthalten bereits Seitenangaben; diese könnten in der Benutzeroberfläche jedoch noch als klickbare Verweise nutzbar gemacht werden. Die Nutzererfahrung ließe sich zudem durch echtes tokenweises Streaming verbessern. Die API kann zwar SSE-kompatible Antworten ausgeben, wartet intern aber noch auf die vollständige LLM-Antwort. Ergänzend könnte ein Caching-Mechanismus für häufig gestellte Fragen die Antwortzeiten wesentlich reduzieren.

Auf der Ebene der Retrieval-Qualität bietet sich als nächster Schritt vor allem die Einführung einer hybriden Suche an — also einer Kombination aus semantischer Vektorsuche und schlüsselwortbasierter Volltextsuche, etwa über Meilisearch oder eine PostgreSQL-Volltextkomponente. Das Cross-Encoder-Reranking ist bereits als lokale zweite Stufe umgesetzt; künftig sollte es systematisch gegen Varianten mit BM25, Reciprocal Rank Fusion und unterschiedlichen Reranker-Modellen evaluiert werden. Zusätzlich wäre die Unterstützung von Multi-Turn-Dialogen für kontextuelle Folgefragen sinnvoll. Dies setzt die Einführung eines Kurzzeitgedächtnisses voraus, das den bisherigen Gesprächsverlauf in die Anfrageverarbeitung einbezieht.

== Nicht-funktionale Erweiterungen

Im Bereich der Betriebssicherheit und Wartbarkeit besteht ebenfalls Erweiterungsbedarf. Eine Monitoring-Lösung auf Basis von Prometheus und Grafana würde eine kontinuierliche Überwachung aller Docker-Container ermöglichen und Ausfälle frühzeitig melden. Der `pareto-api`-Dienst stellt bereits einen einfachen HTTP-Endpunkt unter `/health` bereit; dieser sollte in Docker Compose noch als Healthcheck eingebunden werden, damit Fehlzustände automatisch erkannt werden können.

Aus sicherheitstechnischer Sicht sollten API-Schlüssel serverseitig validiert und interne Dienste wie Ollama, PostgreSQL, MongoDB und Meilisearch über restriktive Docker-Netzwerke und Zugangskontrollen voneinander getrennt werden. Ein zentrales Logging-System, etwa auf Basis des ELK-Stacks (Elasticsearch, Logstash, Kibana), würde die Fehlersuche über Servicegrenzen hinweg wesentlich erleichtern. Abschließend sollte eine definierte Backup-Strategie für die pgvector-Datenbank etabliert werden, um Datenverluste bei Systemausfällen oder fehlerhaften Aktualisierungen zu verhindern.

== Langfristige Perspektiven

Auf längere Sicht erscheint ein produktionsreifes Deployment über Kubernetes oder einen Reverse-Proxy wie Traefik oder Nginx erstrebenswert. Dies würde die Skalierbarkeit des Systems erhöhen und einen Betrieb mit definierten Verfügbarkeitsgarantien ermöglichen.

Im Bereich der Modell- und Systemoptimierung bietet sich eine automatisierte Evaluations- und A/B-Testing-Infrastruktur an, mit der unterschiedliche Sprachmodelle, Chunking-Strategien und Retrieval-Konfigurationen systematisch verglichen werden können. Darüber hinaus wäre ein domänenspezifisches Fine-Tuning des eingesetzten Sprachmodells auf steuerrechtliche Fachtexte ein vielversprechender Ansatz zur Steigerung der Antwortqualität.

Die Einführung einer rollenbasierten Nutzerverwaltung würde eine granulare Zugriffskontrolle ermöglichen, bei der beispielsweise bestimmte Dokumentensammlungen nur für berechtigte Mitarbeitende zugänglich sind. Schließlich würde die Etablierung einer CI/CD-Pipeline für automatisierte Tests und Deployments sowie ein Rollback-Mechanismus für Dokumentenänderungen die langfristige Wartbarkeit und Zuverlässigkeit des Systems wesentlich verbessern.

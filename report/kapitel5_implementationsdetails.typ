// @master: ../main.typ

= Systemkonzept und Module

Dieses Kapitel beschreibt die Module des Prototyps auf Konzeptebene. Der Fokus liegt darauf, welche Aufgabe ein Modul im Gesamtsystem erfüllt und warum es benötigt wird. Konkrete Bibliotheks- oder Codeentscheidungen werden nur genannt, wenn sie für Verständnis, Betrieb oder spätere Weiterentwicklung relevant sind.

== Dokumente erfassen und aufbereiten (Ingestion)

Das System kann PDF- und Word-Dokumente einlesen, zum Beispiel Prozesshandbücher oder Arbeitsanweisungen aus der Pareto-Kanzlei. Dabei wird der reine Text extrahiert, nicht aber Bilder, Diagramme oder Tabellen. Der Text wird bereinigt, damit später keine unnötigen Formatierungsreste die Suche stören. Zu jedem Dokument werden Metadaten gespeichert, darunter Dateiname, Seitennummer bei PDFs, Abschnittsüberschrift bei Word-Dokumenten und das Datum der letzten Änderung.

Das Ergebnis: Jedes Dokument liegt als strukturierter, sauberer Text vor, bereit für die weitere Verarbeitung. Die Metadaten ermöglichen später die Rückverfolgung jeder Information zur Originalquelle.

== Inhalte in durchsuchbare Abschnitte zerteilen (Chunking)

Längere Dokumente werden automatisch in kleinere, inhaltlich zusammenhängende Abschnitte aufgeteilt. Wo ein neuer Abschnitt beginnt, entscheidet nicht nur eine feste Zeichenzahl, sondern vor allem der Inhalt. Ändert sich das Thema, wird ein neuer Abschnitt begonnen. Überschriften bleiben bei ihrem zugehörigen Text. Zusätzlich kann ein kurzer Teil des vorherigen Abschnitts wiederholt werden, damit kein Zusammenhang verloren geht.

Ergänzend besitzt das Chunking eine tokenbasierte Obergrenze. Wenn ein semantisch gebildeter Abschnitt zu groß wird, wird er nicht stumpf nach Zeichenlänge getrennt. Stattdessen nutzt das System die bereits berechneten Satz-Embeddings weiter und sucht innerhalb des Abschnitts die schwächste semantische Verbindung zwischen zwei benachbarten Sätzen. An dieser Stelle wird der Abschnitt geteilt. Dieser Vorgang wird rekursiv für beide Teilstücke wiederholt, bis alle Chunks unterhalb der konfigurierten Token-Grenze liegen. Einzelne überlange Sätze werden als letzter Fallback anhand des Tokenizers geteilt.

Das Ergebnis: Das System „versteht" die grobe Gliederung eines Dokuments, ähnlich wie ein Mensch Kapitel und Absätze erkennen würde. Die Abschnitte sind thematisch rein und enthalten keine Bruchstücke verschiedener Themen.

== Abschnitte in Suchcodes umwandeln (Embedding)

Jeder Abschnitt wird in eine Liste von 384 Zahlen umgewandelt – einen sogenannten Vektor. Dieser Vektor ist eine Art Fingerabdruck der Bedeutung: Zwei Abschnitte mit ähnlichem Thema (z. B. beide über „Reisekosten") erhalten ähnliche Zahlenlisten. Die Umwandlung erfolgt lokal auf dem Server mithilfe eines kompakten KI-Modells (all-MiniLM-L6-v2), das speziell für diese Aufgabe trainiert wurde. Es werden keine externen Cloud-Dienste genutzt, sämtliche Daten verlassen nicht das lokale Netzwerk.

Das Ergebnis: Das System kann später nicht nur nach exakten Worttreffern suchen, sondern nach Inhalten, die ähnliche Themen behandeln. So wird auch gefunden, was mit anderen Worten beschrieben wurde – etwa „Dienstreise" statt „Geschäftsreise".

== Abschnitte in einer Datenbank ablegen (Indexing)

Die Abschnitte, ihre Suchcodes und die zugehörigen Metadaten werden in einer PostgreSQL-Datenbank mit der Erweiterung pgvector gespeichert. Diese Datenbank ist dafür ausgelegt, Textabschnitte zusammen mit Vektorrepräsentationen zu verwalten und nach ähnlichen Suchcodes zu suchen. Bei einem Pipeline-Lauf ersetzt das System die gespeicherten Abschnitte jeder aktuell gefundenen Datei. Abschnitte von Dateien, die nicht mehr im konfigurierten Dokumentbestand vorhanden sind, werden entfernt.

Das Ergebnis: Der gesamte Wissensbestand steht strukturiert und abrufbar zur Verfügung. Änderungen an Dokumenten werden beim nächsten Pipeline-Lauf übernommen. Ein echtes inkrementelles Update, bei dem unveränderte Dateien anhand ihres Änderungsdatums übersprungen werden, ist derzeit noch nicht umgesetzt.

== Antworten finden und formulieren (Retrieval + Generation)

Stellt ein Benutzer eine Frage, durchläuft das System zwei Schritte:

1. *Finden:* Die Frage wird in denselben Suchcode (Vektor) umgewandelt wie die Dokumente. Das Retrieval-Modul nutzt pgvector, um die ähnlichsten gespeicherten Abschnitte direkt in der Datenbank zu bestimmen. Erwähnt der Benutzer einen Dateinamen in der Frage, z. B. „Was steht im Fibu-Handbuch?“, erhalten Abschnitte aus dieser Datei einen Bonus und werden dadurch bevorzugt. Anschließend entfernt das Retrieval alle Treffer unterhalb der konfigurierten Mindest-Relevanz (`min_relevance_score`). Die verbleibenden Kandidaten werden mit einem lokal ausgeführten Cross-Encoder-Reranker erneut bewertet. Standardmäßig wird hierfür `jinaai/jina-reranker-v2-base-multilingual` verwendet. Die Anzahl der an den Reranker übergebenen Kandidaten entspricht `chunks_to_retrieve`.

2. *Formulieren:* Die von Retrieval bereits gefilterten und sortierten Abschnitte werden zusammen mit der Frage an ein KI-Sprachmodell (Large Language Model, LLM) übergeben. Das Generation-Modul führt keine weitere Relevanzfilterung durch, sondern fügt die gelieferten Chunks bis zur konfigurierten Kontextanzahl in den Prompt ein. Das Modell läuft lokal auf dem Server, sodass auch hier keine Daten das lokale Netzwerk verlassen. Das Modell erhält die strikte Anweisung, eine Antwort *nur* auf Basis der bereitgestellten Abschnitte zu formulieren und nichts zu erfinden. Es gibt die benutzten Quellen mit an.

Das Ergebnis: Der Benutzer erhält eine präzise Antwort mit Quellenangabe, die nachvollziehbar auf die zugrunde liegenden Handbuchinhalte verweist. Die Antwort ist auf Deutsch, falls die Frage auf Deutsch gestellt wurde.

== Benutzeroberfläche (User Interface)

Als Benutzeroberfläche wird LibreChat verwendet, eine angepasste Version eines bekannten Open-Source-Chat-Clients. Der Benutzer öffnet die Adresse `localhost:3080` im Browser und sieht ein Chat-Fenster. Die Bedienung ist ähnlich wie bei gängigen Messengern: Frage eingeben, absenden, Antwort erhalten.
LibreChat ist unter der MIT-Lizenz als Open-Source-Software verfügbar und konnte deshalb in den Prototyp integriert werden.

Das System ist als eigener Assistent namens „Pareto4Proc2" in der Modellauswahl hinterlegt. Der Benutzer wählt diesen Assistenten aus, stellt seine Frage und erhält die Antwort inklusive der aufgelisteten Quellen. Die Oberfläche zeigt dabei an, aus welchem Dokument die Information stammt (Dateiname, bei PDFs zusätzlich die Seitennummer).

== Qualitätskontrolle (Evaluation)

Es wurde ein Katalog mit Testfragen erstellt, der typische Benutzeranfragen abdeckt – präzise Prozessfragen, rollenbasierte Fragen (z. B. „Was muss ein Sachbearbeiter tun?"), Schritt-für-Schritt-Anleitungen und dokumentspezifische Fragen. Mit diesen Testfragen wird regelmäßig überprüft:

- *Retrieval-Qualität:* Werden die richtigen Dokumente und Abschnitte gefunden? Enthalten die Top-5-Ergebnisse die gesuchte Information?
- *Generierungs-Qualität:* Ist die Antwort korrekt und ausschließlich auf die gefundenen Quellen gestützt? Werden Quellen korrekt zitiert? Gibt es Halluzinationen (erfundene Informationen)?
- *Verweigerungsfähigkeit:* Erkennt das System, wenn es eine Frage nicht beantworten kann, anstatt zu raten?

Die implementierte Bewertung erfolgt automatisiert mit einem zweiten KI-Modell als LLM-as-a-Judge. Dieser Prüfer liefert eine schnelle technische Einschätzung zu Kontextrelevanz, Faktentreue und Antwortrelevanz. Eine fachliche Endbewertung durch Domänenexperten bleibt für den produktionsnahen Einsatz notwendig, da steuerliche und organisatorische Korrektheit nicht allein durch die automatische Bewertung abgesichert werden kann.

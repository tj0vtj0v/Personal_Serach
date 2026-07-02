// @master: ../main.typ

= Evaluation

Zur Bewertung der Systemqualität wurde ein automatisierter Evaluationsdurchlauf mit 61 Fragen aus dem Unternehmenskontext durchgeführt. Jede Frage wurde durch das RAG-System beantwortet und anschließend mit einem LLM-as-a-Judge-Ansatz anhand der Metriken *context_relevance*, *faithfulness* und *answer_relevance* bewertet. Der *total_score* ergibt sich als gleichgewichteter Mittelwert dieser drei Teilmetriken. Die folgende Tabelle fasst die Ergebnisse zusammen.

Allgemein lässt sich die Bewertung so lesen: *context_relevance* zeigt, ob die Suche passende Textstellen gefunden hat. *faithfulness* zeigt, ob die Antwort bei diesen Textstellen bleibt und nichts erfindet. *answer_relevance* zeigt, ob die Antwort die gestellte Frage tatsächlich beantwortet.

== Zusammenfassung

#table(
  columns: (auto, auto, auto, auto),
  [Metrik], [Mittelwert], [Median], [Interpretation],
  [context_relevance], [0.38], [0.20], [Retrieval findet oft nur schwach passende Chunks],
  [faithfulness], [0.82], [1.00], [Kaum Halluzinationen -- Antworten bleiben am Kontext],
  [answer_relevance], [0.51], [0.50], [Mittelmäßig -- Antworten sind oft korrekt aber unvollständig],
  [*total_score*], [*0.53*], [*0.60*], [Leicht über der Mitte -- Luft nach oben],
  [Dauer pro Frage], [357 s (∅)], [--], [Ca. 6 Min. pro Frage (Batch: ~6 h gesamt)],
)

Der mittlere *total_score* von 0.53 liegt knapp über der Skalenmitte und zeigt, dass das System grundsätzlich funktionsfähig ist, jedoch deutliches Optimierungspotenzial besteht. Besonders auffällig ist die Diskrepanz zwischen der hohen *faithfulness* (Mittelwert 0.82) und der niedrigen *context_relevance* (Mittelwert 0.38): Das Modell bleibt zwar zuverlässig am gelieferten Kontext, dieser Kontext ist jedoch in vielen Fällen unzureichend. Die durchschnittliche Antwortzeit von rund sechs Minuten pro Frage ist für den interaktiven Einsatz zu hoch und bedarf einer Optimierung der Inferenz-Pipeline.

== Score-Verteilung

Die Verteilung des *total_score* über alle 61 Fragen zeigt eine heterogene Leistungscharakteristik:

=== total_score

#table(
  columns: (auto, auto, auto),
  [Bereich], [Anzahl], [Anteil],
  [0.00 -- 0.33 (schlecht)], [15], [25 \%],
  [0.34 -- 0.66 (mittel)], [22], [36 \%],
  [0.67 -- 0.90 (gut)], [13], [21 \%],
  [0.91 -- 1.00 (sehr gut)], [11], [18 \%],
)

=== context_relevance

#table(
  columns: (auto, auto, auto),
  [Bereich], [Anzahl], [Anteil],
  [0.00 -- 0.33], [33], [54 \%],
  [0.34 -- 0.66], [10], [16 \%],
  [0.67 -- 0.90], [6], [10 \%],
  [0.91 -- 1.00], [12], [20 \%],
)

=== faithfulness

#table(
  columns: (auto, auto, auto),
  [Bereich], [Anzahl], [Anteil],
  [0.00 -- 0.33], [11], [18 \%],
  [0.34 -- 0.66], [0], [0 \%],
  [0.67 -- 0.90], [0], [0 \%],
  [0.91 -- 1.00], [50], [82 \%],
)

=== answer_relevance

#table(
  columns: (auto, auto, auto),
  [Bereich], [Anzahl], [Anteil],
  [0.00 -- 0.33], [21], [34 \%],
  [0.34 -- 0.66], [21], [34 \%],
  [0.67 -- 0.90], [2], [3 \%],
  [0.91 -- 1.00], [17], [28 \%],
)

Während 39 \% der Fragen einen guten bis sehr guten *total_score* erreichen (≥ 0.67), fallen 25 \% in den schlechtesten Bereich (≤ 0.33). Die *faithfulness* ist mit 82 \% der Fragen im höchsten Bereich die mit Abstand stärkste Metrik, während *context_relevance* mit 54 \% im untersten Bereich den größten Schwachpunkt darstellt. Die *answer_relevance* zeigt eine polarisierte Verteilung: Jeweils ein Drittel der Fragen erzielt sehr niedrige bzw. sehr hohe Werte, während der mittlere Bereich nur schwach besetzt ist.

== Stärken

=== Hohe Faithfulness

82 \% der Fragen erreichen faithfulness ≥ 0.91. Das Modell halluziniert kaum und bleibt fast immer am gelieferten Kontext.

=== Perfekte Antworten (total_score = 1.00)

7 Fragen wurden fehlerfrei beantwortet -- immer aus dem Firmenhandbuch:

#table(
  columns: (auto, auto),
  [Nummer], [Frage],
  [2], [Welche Schritte muss ich ausführen, wenn ich Daten für einen Mandanten exportieren will für dessen neuen Steuerberater?],
  [12], [Was muss man beim Mandantenempfang beachten?],
  [23], [Wie gehe ich bei einer Krankmeldung vor?],
  [29], [Wie funktioniert die Stempeluhr?],
  [39], [Wo finde ich den Feuerlöscher?],
  [49], [Gibt es eine Bedienungsanleitung für das Addison-Programm?],
  [53], [Wer ist in der Kanzlei für Personalangelegenheiten zuständig?],
)

Gemeinsamkeit: Konkrete, klar im Handbuch beschriebene Prozesse mit eindeutigen Schlüsselbegriffen.

=== Gute Ergebnisse bei prozeduralen Fragen

Fragen zur Zeiterfassung (Q11: 0.98), Stempeluhr (Q29: 1.00), Krankmeldung (Q23: 1.00) und Urlaubsantrag (Q21: 0.98) liefern konsistent hohe Scores.

== Schwächen

=== Retrieval ist das Bottleneck

Nur 30 \% der Fragen erreichen context_relevance ≥ 0.67. In 54 \% der Fälle ist der gelieferte Kontext irrelevant (≤ 0.33). Das ist die Hauptursache für niedrige total_scores -- selbst bei perfekter faithfulness kann ohne passenden Kontext keine gute Antwort entstehen.

=== Null-Punkte-Fragen (total_score = 0.00)

8 Fragen mit total_score 0.00 (kein passender Kontext gefunden):

#table(
  columns: (auto, auto),
  [Nummer], [Frage],
  [5], [Auf welchen Auftrag werden die Zeiten für die VZ-Hochrechnung geschrieben?],
  [8], [Wie lege ich einen Mitarbeiter an, der im Vormonat eingetreten ist?],
  [26], [Wie kann ich Fahrtkosten geltend machen?],
  [44], [Bei wem bekomme ich einen roten Stift?],
  [47], [Es wird immer von Portal gesprochen. Was ist damit gemeint?],
  [50], [Was haben die Azubis für Aufgaben?],
  [54], [Wo finde ich das Organigramm?],
  [61], [Wo finde ich eine Stellenbeschreibung?],
)

Ursache: Diese Informationen sind vermutlich nicht in den indexierten Dokumenten enthalten (Alltagswissen, Büroorganisation, nicht dokumentierte Prozesse).

=== LLM-as-a-Judge-Parsing-Fehler

6 Fragen konnten durch den Judge nicht bewertet werden (total_score = 0.00, keine echte Auswertung):

#table(
  columns: (auto, auto),
  [Nummer], [Frage],
  [4], [Wie verhalte ich mich, wenn der Zoll im Haus aufschlägt?],
  [7], [Wie erstelle ich eine Meldung für meine Krankmeldung?],
  [28], [Darf ich während der Arbeitszeit privat telefonieren?],
  [35], [Wie bekomme ich die elektronischen Daten in die Steuererklärung?],
  [42], [Wo können Addison-Programm-Schulungen gebucht werden?],
  [55], [Was muss ich für die Dispo- und Umsatzplanung machen?],
)

=== Niedrigste nicht-Null-Scores

Die folgenden Fragen erzielten die niedrigsten *total_scores* unter den erfolgreich bewerteten Fällen:

#table(
  columns: (auto, auto, auto, auto),
  [Nummer], [Frage], [total_score], [Problem],
  [41], [Bankverbindung des Mandanten geändert -- was tun?], [0.27], [Retrieval irrelevant + faithfulness 0],
  [40], [Wie bediene ich das Telefon?], [0.40], [Kontext nur zu Anwesenheitsstatus],
  [20], [Müssen gearbeitete Zeiten erfasst werden?], [0.43], [Retrieval komplett daneben],
  [32], [Wie prüfe ich einen Steuerbescheid?], [0.43], [Retrieval irrelevant],
  [10], [Outlook-Termin für Besprechungszimmer?], [0.50], [Kontext enthielt nur Raum-Regeln],
)

Auch hier zeigt sich das wiederkehrende Muster: In allen Fällen liegt das Problem im Retrieval, nicht in der Generierung. Der gelieferte Kontext deckt die gestellte Frage nicht oder nur unzureichend ab, sodass selbst ein faithfulness-starkes Modell keine korrekte Antwort produzieren kann.

== Dokumentenabdeckung

#table(
  columns: (auto, auto),
  [Quelle], [Erwähnungen],
  [Firmenhandbuch Stand 28.05.2026.pdf], [~50 (82 \%)],
  [Lohn-Handbuch Stand 13.04.2026.pdf], [~15 (25 \%)],
  [Fibu-Handbuch Stand 21.10.2025 Word Neu.pdf], [~6 (10 \%)],
)

Das Firmenhandbuch dominiert -- Fragen, die nur im Lohn- oder Fibu-Handbuch abgedeckt sind, schneiden tendenziell schlechter ab.

Die Auswertung der Dokumentenabdeckung bestätigt den Retrieval-Engpass: Das Firmenhandbuch wird in 82 \% der Fälle als Quelle herangezogen und dominiert die Ergebnisse. Fachbereichsspezifische Dokumente wie das Lohn- oder Fibu-Handbuch werden hingegen deutlich seltener adressiert. Dies deutet darauf hin, dass die Chunking-Strategie oder die Embedding-Ähnlichkeit für diese spezialisierten Dokumente nicht optimal eingestellt ist.

== Rohdaten

Die vollständigen Ergebnisse mit allen Queries, Answers, Scores und Feedback je Frage liegen in:
`src/evaluation/eval_logs/eval_20260624_085458.log`

Hinweis: Neue Batch-Evaluationsläufe schreiben ihre Logs in `pareto_docs/eval_logs/`, damit die Ergebnisse zusammen mit den ausgewerteten Eingabedokumenten liegen.

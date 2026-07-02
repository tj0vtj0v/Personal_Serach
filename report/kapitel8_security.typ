// @master: ../main.typ

= Sicherheitsbetrachtung und Datenschutz <sec-security>

Das System verarbeitet interne Prozesshandbücher und Nutzerfragen. Dadurch muss betrachtet werden, wer Zugriff auf das System hat, wo die Daten gespeichert werden und welche zusätzlichen Maßnahmen für einen produktionsnahen Betrieb notwendig wären.

Wichtig ist dabei der aktuelle Einsatzrahmen: Der Prototyp ist als lokales Entwicklungs- und Demonstrationssystem geplant. Er ist nicht als öffentlich erreichbarer Dienst, nicht als vollständig gehärtete Produktivplattform und nicht als Ersatz für ein Berechtigungssystem der Kanzlei ausgelegt. Unter diesem Scope sind viele Punkte keine akuten Schwachstellen im Testbetrieb, sondern bewusst offene TODOs für eine spätere Weiterentwicklung.

== Scope der Sicherheitsbewertung

Die Bewertung geht von folgendem Nutzungsszenario aus:

- Betrieb auf einem lokalen Rechner oder in einem kontrollierten internen Netzwerk
- Nutzung durch bekannte Projektbeteiligte oder ausgewählte Testnutzer
- keine direkte Veröffentlichung im Internet
- keine verbindliche rechtliche Beratung durch das System
- Dokumente werden aus einem definierten lokalen Quellverzeichnis eingelesen

Ändert sich dieser Scope, ändern sich auch die Anforderungen. Sobald das System dauerhaft von mehreren Mitarbeitenden genutzt oder über ein größeres Netzwerk erreichbar gemacht wird, müssen die unten genannten TODOs deutlich strenger bewertet und vorab umgesetzt werden.

== Datenschutz durch lokale Verarbeitung

Die wichtigste Schutzmaßnahme des Prototyps ist die lokale Verarbeitung. Vektordatenbank, Embedding-Modell, Sprachmodell und API-Server laufen lokal beziehungsweise in der eigenen Umgebung. Dadurch müssen die Inhalte der Handbücher und die gestellten Fragen nicht an externe KI-Dienste übertragen werden.

Dies ist ein wesentlicher Vorteil gegenüber öffentlichen KI-Diensten, bei denen Anfragen an externe Server gesendet und dort nach den jeweiligen Anbieterbedingungen verarbeitet werden. Durch den lokalen Ansatz bleiben Speicherort, Zugriff und technische Verarbeitung besser nachvollziehbar.

Trotzdem bedeutet lokale Verarbeitung nicht automatisch vollständige Sicherheit. Das System muss weiterhin gegen unberechtigten Zugriff, falsche Konfigurationen und unkontrollierte Datenhaltung abgesichert werden, wenn es produktionsnah eingesetzt werden soll.

== Offene Punkte für die Weiterentwicklung

Die folgenden Punkte beschreiben die wichtigsten Sicherheits- und Datenschutzaufgaben, die vor einem produktionsnahen Einsatz weiter ausgearbeitet werden sollten. Sie sind als Entwicklungs-TODOs zu verstehen und nicht als vollständige Sicherheitsprüfung.

=== Zugriff und Authentifizierung

- *API-Key-Validierung:* Die Pareto-API erwartet konzeptionell einen Schlüssel, validiert diesen aber derzeit nicht serverseitig. Für einen produktionsnahen Betrieb sollte jede Anfrage an die Pareto-API geprüft werden.
- *MongoDB-Authentifizierung:* MongoDB läuft im Entwicklungssetup ohne eigene Authentifizierung. Für einen dauerhaften Betrieb sollte ein eigener Nutzer mit Passwort eingerichtet und die Verbindungszeichenfolge entsprechend angepasst werden.
- *Rollen und Nutzergruppen:* Aktuell gibt es keine fachliche Trennung der Wissensbasis nach Rollen oder Abteilungen. Für sensible Dokumente wäre eine rollenbasierte Zugriffskontrolle notwendig.
- *Rate Limiting:* Für ein internes Testsystem ist eine fehlende Begrenzung der Anfragen akzeptabel. Bei mehreren Nutzern sollte aber verhindert werden, dass Logins oder API-Endpunkte automatisiert missbraucht werden.

=== Konfiguration und Passwörter

- *Secrets auslagern:* Schlüssel, Passwörter und Tokens sollten nicht dauerhaft im Repository liegen. Für den produktionsnahen Betrieb sollten sie in nicht getrackte `.env`-Dateien oder ein Secret-Management ausgelagert und regelmäßig erneuert werden.
- *Standardwerte ersetzen:* Standardnamen und Beispielpasswörter sind für die Entwicklung praktisch, sollten aber vor realer Nutzung durch projektspezifische Werte ersetzt werden.
- *Image-Pinning:* Docker-Images sollten für einen stabilen Betrieb auf feste Versionen oder Digests gepinnt werden. Dadurch wird verhindert, dass sich das Verhalten durch ein automatisch aktualisiertes Image unerwartet ändert.

=== Netzwerk und Transport

- *HTTPS einführen:* Im lokalen Testbetrieb reicht HTTP aus. Sobald das System über ein Netzwerk genutzt wird, sollte die Kommunikation über HTTPS abgesichert werden.
- *Interne Dienste begrenzen:* Dienste wie Pareto-API, Ollama, PostgreSQL, MongoDB und Meilisearch sollten nur für die Komponenten erreichbar sein, die sie wirklich benötigen.

=== Datenhaltung und DSGVO

- *Löschkonzept:* Eingelesene Dokumente und daraus erzeugte Vektoreinträge sollten gelöscht werden können, wenn Quelldokumente entfernt werden oder Aufbewahrungsfristen ablaufen.
- *Datenminimierung:* Vor dem Einlesen sollte geprüft werden, ob die Dokumente personenbezogene oder besonders sensible Daten enthalten und ob diese Daten für den Zweck des Systems erforderlich sind.
- *Nutzerinformation:* Mitarbeitende sollten informiert werden, dass ihre Fragen durch ein lokales KI-System verarbeitet werden und welche Daten dabei gespeichert werden.
- *Protokollierung:* Für einen produktionsnahen Betrieb sollte nachvollziehbar sein, wer das System genutzt hat und welche Dokumentbereiche abgefragt wurden. Gleichzeitig dürfen Logs selbst keine unnötigen sensiblen Inhalte speichern.
- *Verantwortlichkeit:* Das System kann Antworten aus Dokumenten ableiten, übernimmt aber keine Verantwortung für deren rechtliche oder fachliche Richtigkeit. Die Verantwortung bleibt beim Unternehmen beziehungsweise bei den zuständigen Fachpersonen.

=== Betrieb und Wartbarkeit

- *Healthchecks:* Für zentrale Dienste sollten Healthchecks ergänzt werden, damit Startprobleme oder Ausfälle schneller erkannt werden.
- *Logging prüfen:* Fehlerausgaben sollten bei der Entwicklung helfen, aber keine API-Schlüssel, personenbezogenen Daten oder internen Dokumentinhalte offenlegen.
- *Backups:* Für die Vektordatenbank und wichtige Konfigurationsdaten sollte eine Backup-Strategie definiert werden.
- *Update-Prozess:* Änderungen an Modellen, Docker-Images oder Konfigurationen sollten nachvollziehbar dokumentiert und testbar ausgerollt werden.

== Einordnung

Für den aktuellen Prototyp ist die lokale Architektur ein sinnvoller erster Schutz, da keine externen KI-Dienste eingebunden werden müssen. Die genannten Punkte zeigen vor allem, welche Schritte notwendig sind, wenn aus dem Entwicklungs- und Demo-System ein dauerhaft betriebenes internes Werkzeug werden soll.

Die Sicherheitsbetrachtung ist daher nicht als Liste akuter Produktionsmängel zu verstehen, sondern als Abgrenzung des aktuellen Scopes und als Arbeitsliste für die nächste Ausbaustufe.

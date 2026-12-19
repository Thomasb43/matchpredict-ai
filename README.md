# MatchPredict AI

Fußball-Analyse-App mit Poisson-Prognosen, Liga-Auswahl und OpenLigaDB-Bundesliga-Datenabruf.

## Veröffentlichung

GitHub Pages: **Settings → Pages → Source: GitHub Actions**. Der Workflow `.github/workflows/pages.yml` veröffentlicht automatisch nach Änderungen an `main`.

Website: https://thomasb43.github.io/matchpredict-ai/

Version: 1.9.1. Prognosen sind statistische Schätzungen und keine sicheren Ergebnisse.

## Nexxus – Wartung 18.12.2026

- Problem: Die durch Actions aktualisierten JSON-Feeds auf main wurden nicht neu auf Pages veröffentlicht. Die letzte erfolgreiche Pages-Bereitstellung lag zeitlich vor den Recherchedaten.
- Version 1.9.1 liest die drei öffentlichen JSON-Dateien vom bestehenden GitHub-Repository; bei HTTP-/Timeout-/Formatfehlern wird die bereitgestellte Kopie oder zuletzt geladene gültige Daten verwendet. Ältere Daten überschreiben keinen neueren Stand innerhalb einer Sitzung. Nachrichten und offizielle Bundesliga-Vorschau werden unabhängig geladen und ihre Abrufstände separat angezeigt.
- Korrigierte Team-Aliase für Bremen, Union, Paderborn, Elversberg und Schalke. Keine Änderungen an der Prognoseformel oder dem Umgang mit verifizierten Angaben. Keine zusätzlichen API-Schlüssel, Dienste oder Workflow-Läufe.
- Regressionstest: `node tests/feed-refresh.test.mjs` (offline, inklusive Feed-Fallbacks, offizieller Vorschau bei RSS-Ausfall, Team-Aliase, Quellenlinks).
- Nächster Schritt: Die RSS-Abdeckung anhand des tatsächlichen Ligakaders prüfen; nicht zugeordnete oder fehlgeschlagene Teams explizit als fehlende Daten kennzeichnen. Separat den offiziellen Parser auf unvollständig erfasste Mehrwortnamen und Datum des tatsächlichen Matchday-Updates testen.

## Nexxus – Wartung 19.12.2026 (Testbranch)

- Reparatur des offiziellen Ausfall-Parsers: Vorher konnte ein generischer Regex für Feldgrenzen den letzten Spielernamen abschneiden oder Daten aus dem nächsten Vereinsabschnitt übernehmen. Beispiel im bisherigen JSON: der unvollständige Eintrag `Van` bei Cologne.
- Die offizielle Vorschau für Spieltag 14 wurde im Browser geprüft. Der Parser nutzt nun Absatz-/Zeilenumbrüche statt einzelner HTML-Textknoten, explizite Feldnamen und exakte Vereinsnamen. Mehrwortnamen und Gründe mit Kommas bleiben erhalten. Bei bereits gespielten Begegnungen darf das Feld `Doubtful` fehlen.
- Vorsichtige Aktualisierung: fehlerhafte Listen, widersprüchliche Abschnitte und eine nicht vollständige Übersicht (18 Vereine) führen nicht zum Überschreiben des bisherigen Feeds. Ausgabeformat und Prognoseformel bleiben unverändert. Kein Eingriff in Workflows oder veröffentlichte JSON-Dateien.
- Lokal geprüft: `python -m unittest discover -s tests -p 'test_*.py' -v` (13 Tests mit synthetischen HTML-Fixtures), `node tests/feed-refresh.test.mjs` (12 bestehende Tests). Der vollständige HTTP-Abruf und das Erzeugen eines Feeds aus dem unbearbeiteten Original-HTML sind in dieser Umgebung noch nicht verifiziert; deshalb noch keine Freigabe für main.
- Nächste Schritte: tatsächlichen HTTP-Abruf im vorhandenen autorisierten Umfeld prüfen; danach das Quell-/Spieltagdatum getrennt vom Abrufdatum darstellen und RSS-Abdeckung prüfen. Offizielle Quelle: https://www.bundesliga.com/en/bundesliga/news/team-news-line-ups-2026-27-bayern-dortmund-fantasy-20707

## Nexxus – v1.9.2 (Testbranch), 19.12.2026

- Problem: Ein erneut abgerufener alter Bundesliga-Artikel konnte mit einem aktuellen Abrufdatum angezeigt werden, ohne das Datum der Quelle selbst zu nennen. Abruf ist kein Nachweis aktueller Ausfälle.
- Die offizielle Vorschau zeigte im öffentlich lesbaren Artikel am 19.12.2026 den Titel für Spieltag 14 und das Artikeldatum 18.12.2026. Der Testparser liest die explizite Spieltagnummer aus der Artikelüberschrift bzw. dem Titel sowie ein klar zuordenbares Quellkalenderdatum (Änderungsdatum, sichtbares Artikeldatum beim Lesezeit-Hinweis oder Veröffentlichungsdatum). Optionale JSON-Felder: `matchday`, `sourceDate`, `sourceDateKind`. Unbekannte oder ungültige Werte werden nicht aus Abrufzeit, Spielterminen oder anderen Quellen geraten.
- Anzeige: Spieltag, Quellart/-datum und Abrufdatum getrennt, auch bei Legacy-Feeds. Bei nicht belegbarem Quellstand erscheint ein Warnhinweis, bei mindestens zwei vergangenen Berliner Kalendertagen „Quelle möglicherweise veraltet“. Vorschau ist keine bestätigte Live-Aufstellung. Bestehende Prognoseberechnung, Feeds, Workflows und Layout-Stile unverändert.
- Tests: `python3 -m unittest discover -s tests -p 'test_*.py' -v` (19/19, davon 6 neue Fixtures), `python3 -m py_compile scripts/official_availability.py`, `node tests/feed-refresh.test.mjs` (18/18, davon 6 neue Regressionen inkl. Berliner Tageswechsel, Legacy-/Fehlerfällen und DOM-Stub). Der Stand bleibt Draft: unverändertes Server-HTML wurde nicht im Parser verarbeitet, und echte iPhone-/Browserprüfung fehlt. Kein Live-Merge.
- Nächster Schritt: tatsächliche HTTP-Antwort der vorhandenen offiziellen Quelle prüfen, dann Quellen-/Spieltagmetadaten und vollständige Ausfalllisten mit dem sichtbaren Artikel abgleichen und die Darstellung im mobilen Browser prüfen. Danach RSS-Abdeckung je Liga/Verein prüfen. Keine neuen Dienste, Kosten oder Anmeldungen.
- Quelle: https://www.bundesliga.com/en/bundesliga/news/team-news-line-ups-2026-27-bayern-dortmund-fantasy-20707

## Nexxus – v1.9.3 (Testbranch), 19.12.2026

- Die aktuelle Bundesliga-Clubübersicht der Saison 2026/27 und die offizielle Spieltagsvorschau wurden abgeglichen. Der RSS-Collector fragte bisher noch Wolfsburg, Heidenheim und St. Pauli statt Schalke, Elversberg und Paderborn ab. Jetzt exakt 18 aktuelle Bundesliga-Clubs plus dieselben acht internationalen Teams; weiterhin 26 Abfragen bei unveränderter Quelle, keine neue API oder Workflow-Änderung.
- Der aktuelle main-Nachrichtenfeed (b93b0c9, 19.12.) enthielt beispielsweise eine Schalke-Schlagzeile unter Gladbach und HSV-Schlagzeilen unter fremden Vereinen. Suchergebnisse werden jetzt nur mit explizitem Vereinsbezug in der Schlagzeile übernommen (bekannte Namensformen, ganze Wörter, Unicode-Normalisierung; der Herausgeberzusatz zählt nicht). Das ist konservativ: relevanter Inhalt ohne erkennbaren Vereinsnamen kann entfallen. Kein automatischer Beleg für Verletzung, Sperre oder Einfluss auf die Prognose.
- Fehlende oder nicht lesbare RSS-Kanäle gelten nicht als erfolgreiche Suche. In der Anzeige wird fehlende Team-Abdeckung klar von einem vorhandenen Feed ohne passende Meldungen unterschieden. Bei komplettem Ausfall bleibt der bisherige Feed erhalten.
- Reale Quellenprüfung in isoliertem temporärem Verzeichnis: Vollständiges unverändertes HTTP-HTML der offiziellen Bundesliga-Vorschau verarbeitet, 18 Vereine, Spieltag 14, Artikeldatum 18.12.2026. Abgleich mit sichtbarer Quelle: vollständiger Mehrwortname bei Köln und sechs Ausfall-Einträge bei Dortmund. Der v1.9.2-Parser bestand die bisher offene Prüfung. Die drei neu berücksichtigten RSS-Clubabfragen lieferten jeweils HTTP 200 und gültige RSS-Kanäle; zum Prüfzeitpunkt wurden für Schalke eine explizit zuordenbare Schlagzeile und für Elversberg/Paderborn keine akzeptiert. Das ist keine Aussage über Spieler-Verfügbarkeit. Keine veröffentlichten JSON-Dateien geschrieben.
- Tests: `python3 -m unittest discover -s tests -p 'test_*.py'` 25/25 (19 bestehende, 6 neue RSS-Fixtures; 4 der ersten 5 am alten Stand rot/fehlgeschlagen, zusätzlicher Nicht-RSS-Test vor Korrektur rot); `node tests/feed-refresh.test.mjs` 19/19 (18 bestehende, eine neue DOM-Stub-Regression vor Korrektur rot). Beide Python-Dateien kompilieren, Inline-JS syntaktisch geprüft. Die 19 Node-Tests bestanden zusätzlich mit den drei per Blob-SHA abgeglichenen JSON-Dateien vom aktuellen main b93b0c9 in einer isolierten Kopie. Keine Prognose-, Regel-, Workflow- oder Live-Feed-Änderungen.
- Quellen geprüft 19.12.2026: https://www.bundesliga.com/en/bundesliga/clubs ; https://www.bundesliga.com/en/bundesliga/news/team-news-line-ups-2026-27-bayern-dortmund-fantasy-20707 ; https://docs.python.org/3/library/unicodedata.html.
- Nächster Schritt: aktuelles Test-UI noch in echtem Browser/iPhone prüfen und anschließend die vollständige RSS-Recherche einschließlich internationaler Team-Aliase in isoliertem Test beurteilen. Chromium-Binärdatei fehlt in der lokalen Umgebung. Draft bleibt unveröffentlicht; main aktualisiert die bestehenden Feeds weiter unabhängig vom Testbranch. Keine neue Anmeldung, Ausgabe oder Dienst.

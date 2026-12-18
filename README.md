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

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

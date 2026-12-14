# Migrationsplan, Datenbank und Qualitätssicherung

**Status:** Implementierungsplan v7. GitHub bleibt führende Datenquelle; SQLite ist ein abgeleitetes Artefakt. Keine destruktive Migration und kein ungeprüfter Merge.

## 1. Vorgeschlagene Struktur

```text
 data/
   reference/             # Metriken, Einheiten, Währungen, Gebiete, Klassifikationen
   reference/series/      # Preis-, Kurs-, Kaufkraft- und Lohnreihen
   observations/          # kanonische Beobachtungen und Revisionen
   normalizations/        # optional versionierte, abgeleitete Ergebnisse
   schemas/               # erweiterte JSON-Schemas
   models/                # bestehende BMC- und Unit-Economics-Spezifikationen
   families/ transitions/ industries/ economies/ orientation/
   evidence/ sources/    # konsolidierte IDs und Belege
 database/
   schema.sql
   migrations/
   views/
 scripts/
   migrate_v6.py
   build_database.py
   normalize_values.py
   import_price_indices.py
   export_web_data.py
 tests/
 docs/architecture/
```

Pfade sind Zielvorschläge; vorhandene Funktionen wiederverwenden. Beispielsweise `impact_data.py` und `evolution_data.py` nicht ohne Grund duplizieren. Generierte Binärdateien und temporäre Daten nicht in main einchecken; SQLite optional als CI-Artefakt oder lizenzkonformer Forschungsdownload.

## 2. Stufen und Gates

### A – Inventur (vor der Migration)

- Aktuellen main-Commit festhalten. Bestands-Build und Tests ausführen; Anzahl Modelle, Familien, Quellen, Evidenz, Zeitreihen und Jahreswerte protokollieren.
- Alle Datenpfade, Formate, lokalen IDs, Statuswerte, Einheiten, Preisbasen und Verknüpfungen inventarisieren. Duplikate, verwaiste Referenzen und methodische Mehrdeutigkeiten melden.
- Bestehende öffentliche Datenverträge und UI-Funktionen erfassen. Vorhandene Befunde nicht ungeprüft als verifiziert klassifizieren.

### B – Referenzregister und IDs

- Metrik-, Einheiten-, Gebiets-, Währungs- und Klassifikationsregister einführen. Vorhandenes `impact-metrics.json` als Ausgangspunkt nutzen.
- Globale IDs für Quellen, Quellenausgaben, Evidenz und Beobachtungen vergeben. Lokale IDs z. B. `e3` über `ev:kleinbauer-1900:e3` abbilden; bestehende `impact/<reihe>:<jahr>`-Referenzen als Aliase erhalten.
- Quellendubletten nur nach Prüfung von Dokument, Ausgabe und Fundstelle zusammenführen. Gleiche URL allein ist kein ausreichender Nachweis gleicher Ausgabe.

### C – Verlustfreie Extraktion und kanonisches Modell

| v6-Eingabe | Zielabbildung |
|---|---|
| `models/*.json` | Modell/Organisation, BMC-Blöcke, Beobachtungs- und Evidenzlinks; Unit-Economics-Formeln erhalten |
| `models[].highlights`, BMC-Metriken | Beobachtungen oder Referenzen auf bereits identische Beobachtungen; kein zweites kanonisches Faktum |
| `evidence/`, eingebettete Quellen | Globale Evidenz, Quellen und Releases; alte IDs in Mapping |
| `timeseries/*.json` | Serienmetadaten und eine Beobachtung je Jahreszelle, inklusive Zell-Overrides |
| `families/`, `transitions/` | Mitgliedschaft, Übergang, Lebenszyklus und Quellenbezüge |
| `industries/`, `economies/` | Fachliche Profile mit Gebiet und Statistikdefinition |
| `orientation/` | Quantitative Beobachtungs-/Ableitungslinks und qualitative Bewertungen |
| `impact-metrics.json` | Registrierte Kennzahlen und Aggregationsregeln |

Migration zunächst als Dry-Run. Ausgabe: Mapping jeder Alt-ID, Zuordnungsentscheidung, Ausgangs-/Zielwert, ungeklärte Fälle, Deduplikationsbegründung. Uneindeutige Währung, Preisbasis, Scope oder Quellenzuordnung nicht raten. Betroffene Altwerte unverändert erhalten und im Bericht kennzeichnen; keine Normalisierung freigeben. Alle publizierten Daten bleiben erreichbar. Idempotenter Import, deterministische IDs, kein Datenverlust.

### D – Normalisierung

- Rechenengine gemäß NORMALIZATION.md implementieren; klare Fehlermeldungen für nicht verfügbare oder nicht passende Faktoren.
- Verifizierbare Referenzreihen mit Release, konkreter Fundstelle und Abrufdatum importieren. V7-Mindestumfang: geeignete Bundesbank-Kaufkraftfaktoren für vorhandene historische deutsche Geldwerte und CPI für moderne deutsche Werte; USD-FX/PPP nur bei verfügbaren und geeigneten Referenzdaten. Nicht bestätigte Umrechnungen bleiben offen.
- Keine realen amtlichen Zeitreihen erneut deflationieren. Synthetische Testdaten von produktiven Quellen strikt trennen.

### E – SQLite und Web-Adapter

- `database/schema.sql` und ggf. nummerierte Migrationen; Foreign Keys, Eindeutigkeit, Indizes nach subject/metric/period/geography und source.
- `build_database.py`: validierte Daten in eine neue temporäre DB importieren, Transaktion, FK-Check und Integritätsprüfung, bei Erfolg atomar ersetzen. Deterministische fachliche Ergebnisse; Build-Zeit separat im Manifest.
- Beispielviews: `v_current_observations`, `v_observation_provenance`, `v_normalized_values`, `v_family_evolution`, `v_industry_annual_metrics`, `v_missing_data`, `v_comparison_eligible`. Exakte monetäre Berechnung via Decimal oder nachgewiesen exakte Speicherung; approximative SQL-Analysen kennzeichnen.
- `export_web_data.py`: bestehende Frontend-Verträge aus dem kanonischen Modell reproduzieren. Während Übergang klar genau eine Schreibautorität pro Datendomäne; Altdateien sind entweder kanonische Eingabe oder generierte Kompatibilitätssicht, nie zwei unabhängig editierbare Quellen derselben Beobachtung.
- Nach vollständigem Abgleich kanonischen Bestand als einzige Schreibquelle erklären. Alte Rohdateien und IDs im Git-Verlauf bzw. Migrationsmanifest erhalten.

### F – UI und Agenten

- In Kennzahlen- und Vergleichsansichten dezenten Umschalter für Originalwert, passende Kaufkraft-/Realwertmethode und ggf. Arbeitszeit ergänzen. Status, Bezugsjahr, Preisbasis und Fundstelle anzeigen. Keine zusätzliche Startseitenebene nötig.
- Research-Anweisungen aktualisieren: registrierte Metriken, globale IDs, originale Einheit/Währung, Evidenz und Quellenrelease, Zeitraum/Gebiet/Scope, Review-Status. Neue Referenzmethoden oder Metriken nur als begründete Vorschläge.
- Recherche weiterhin manuell/zeitgesteuert opt-in, begrenzte Kosten, PR statt Auto-Merge. Kein Schreibzugriff auf Produktionsdatenbank oder Geheimnisse.

## 3. Beispielabfragen als Abnahmekriterien

1. Alle Beobachtungen des Kleinbauern: Originalpreis 140,70 Mark/t 1901, Quellenfundstelle und ggf. belegte Kaufkraftnormalisierung; kein Umrechnen mit Faktor 1900.
2. Landwirtschaft 1900 vs. 2010: geeignete physische Erträge, Gebiet, Methode und Vergleichswarnung; fehlende Arbeitszeitwerte bleiben offen.
3. Deutsche Automobilindustrie 2010–2019: Jahreswerte, durchschnittliche Beschäftigung, nominale und reale BWS getrennt, keine erneute Deflation.
4. Exportorientierung: Zähler und Nenner aus gleichem Scope; ausländischer Konzernumsatz und Export nicht gleichsetzen.
5. Suche nach allen Beobachtungen, die auf einer bestimmten Quellenausgabe basieren; nach einer Revision bleibt die frühere Berechnung reproduzierbar.
6. Auswertung aller fehlenden Referenzfaktoren und offenen Datenlücken nach Familie/Branche/Zeit.

## 4. Automatisierte Tests

- JSON-Schemas, Fremdschlüssel, eindeutige IDs, gültige Typen und Status; keine verwaisten Links und keine zyklischen Ableitungen.
- Vollständigkeits-/Roundtrip-Test: Altwerte, Quellen, Modelle, Familien, Zeitreihen, Übergänge und Unit-Economics-Formeln bleiben erhalten. Prüfsummen bzw. kanonische fachliche Vergleiche statt bloßer Dateianzahl.
- Decimal, Einheiten, Wechselkursrichtung, Indexfaktoren, reale vs. nominale Werte, fehlende Faktoren, ungültige Kombinationen, negative zulässige Werte und Nullnenner.
- Zeitaggregation, Gebietsstand, Datenabdeckung, nicht vergleichbare Reihen, wissenschaftliche Revisionen und Quellenherkunft.
- SQLite-Tests: FK-Verletzung scheitert, Integrity Check, wiederholbarer Import, keine Datenbank aus teilweise fehlgeschlagenem Build publizieren.
- Bestehende Python-/JS- und Playwright-Suiten inklusive Desktop, Mobilgerät, Unterpfad `/business_model_atlas/`, Navigation, Szenarien und historische Vergleiche. Kompatible Runner-Version beibehalten; Browser-Tests vor produktivem Upload.
- Kein API-Key in JSON/SQLite/Web-Bundle; nur veröffentlichungsfähige Quelleninhalte exportieren. Keine unbekannten IDs oder Pfade aus Modellantworten ungeprüft als Dateizugriff nutzen.

## 5. Deployment und Akzeptanz

GitHub Actions: checkout → validate → migrate/build DB → tests → web export → browser tests → upload → deploy. PR-Workflow ohne Produktionsdeployment; main nur bei erfolgreichen Checks. Versionsnummer (v7) und Commit-ID eindeutig sichtbar; Frontend-Assets und JSON-Manifest konsistent. Nach Merge öffentlichen Pages-Endpunkt und Build-Manifest prüfen; bei nicht möglichem Live-Abruf transparent kennzeichnen.

V7 ist abnahmefähig, wenn:

- Ein dokumentiertes kanonisches Beobachtungsmodell, globale IDs und Referenzregister vorhanden sind.
- Der v6-Bestand vollständig übernommen oder jede ungeklärte Zuordnung explizit dokumentiert ist (keine stillen Verluste).
- Verifizierte Normalisierungen für erste geeignete deutsche Geldwerte existieren oder fehlende Faktoren nachvollziehbar angezeigt werden. Keine erfundenen Daten.
- SQLite aus einem freigegebenen Commit reproduzierbar erzeugt werden kann und die sechs Beispielabfragen möglich sind.
- Die bestehende Website funktioniert und zusätzliche Modi korrekt gekennzeichnet sind.
- Alle Tests bestehen und der PR eine Migrationsbilanz, Einschränkungen, Referenzquellen und Folgeaufgaben enthält.

## 6. Späterer Wechsel zu PostgreSQL

Solange ein Build genügt, bleibt SQLite abgeleitet. PostgreSQL erst bei Bedarf an zentralen Schreibzugriffen, transaktionaler API oder großen Abfragen. Vor Wechsel: DDL-Migrationen, `NUMERIC`, Datenbankrollen, Backup/Restore, Audit, Konfliktlösung, Freigabeworkflow und API-Vertrag testen. Eindeutige Entscheidung, ob Datenbank oder GitHub künftig führend ist; kein bidirektionales Dual-Write ohne Konsistenzkonzept. GitHub Pages kann weiterhin statische freigegebene Snapshots ausliefern.

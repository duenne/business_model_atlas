# Systemarchitektur – Business Model Atlas v7

**Status:** vorgeschlagene Architekturentscheidung · **Geltungsbereich:** Datenfundament und historische Vergleichbarkeit · **Basis:** v6, GitHub Pages

## 1. Ziel und Nichtziele

Der Atlas untersucht Geschäftsmodelle, deren historische Evolution, betriebswirtschaftliche Tragfähigkeit, volkswirtschaftliche Bedeutung und geografische Wertschöpfung. Er muss Daten über Unternehmen, typisierte Modelle, Branchen, Märkte und Volkswirtschaften verbinden, ohne ihre jeweiligen statistischen Abgrenzungen zu vermischen.

V7 schafft ein einheitliches Beobachtungsmodell, globale IDs, ein Kennzahlenregister, eine nachvollziehbare Normalisierung und einen reproduzierbaren relationalen Export. Bestehende v6-Funktionen und öffentlich erreichbare URLs bleiben möglichst unverändert. V7 führt **keinen** verpflichtenden Datenbankserver, keine Benutzerkonten und kein neues Frontend-Framework ein. Die flächendeckende Recherche neuer historischer Modelle ist nicht Bestandteil dieses Schritts.

## 2. Ausgangslage v6

Die bisher eingesehenen Dateien zeigen:

- `data/models/`: BMC, Highlights, eingebettete Quellen, Unit-Economics-Formeln und lokale Evidenz-IDs.
- `data/families/`, `data/transitions/`, `data/orientation/`: historische Modellfamilien und geografische Orientierung.
- `data/industries/`, `data/economies/`, `data/timeseries/`: statistische Profile mit jährlichen Werten, Preisbasis, Definition und Berichtskreis.
- `data/evidence/`, `data/sources/`: verschiedene Evidenz- und Quellenregister.
- `data/impact-metrics.json`: Ansatz eines Kennzahlenregisters.
- `scripts/build.py`, `scripts/impact_data.py`, `scripts/evolution_data.py`, `scripts/validate.py`: Aufbereitung und referenzielle Prüfung.

V6 kann bereits nominale von bestimmten realen Zeitreihen unterscheiden, etwa Eurostat-BWS in verketteten Volumen mit Referenzjahr 2020. Eine atlasweite Umrechnung historischer Währungen, ein gemeinsames Beobachtungsregister und eine relationale Datenbank fehlen im betrachteten Stand. Vor Implementierung alle Pfade, Schemas und Statuskonventionen gegen den aktuellen Branch prüfen.

## 3. Zielarchitektur

```mermaid
flowchart TD
  A[Archive, amtliche Statistik, Geschäftsberichte] --> B[Research und Import]
  B --> C[Quellen, Evidenz, Beobachtungen als JSON]
  R[Referenzdaten: Metriken, Einheiten, Gebiete, Währungen, Preisindizes] --> C
  C --> D[Validierung und Review per Pull Request]
  D --> E[Freigegebener main-Commit]
  E --> F[ETL und Normalisierungsengine]
  F --> G[(SQLite – generierter Forschungsstand)]
  G --> H[SQL-Views und Analysen]
  G --> I[Web-Export JSON]
  I --> J[GitHub Pages]
  G -. später .-> K[(PostgreSQL)]
```

### Architekturentscheidungen

| ID | Entscheidung | Begründung |
|---|---|---|
| ADR-01 | GitHub-JSON bleibt in v7 maßgebliche Datenquelle. | Review, Diffs, Forschungshistorie und keine doppelte Schreibquelle. |
| ADR-02 | SQLite wird deterministisch aus freigegebenen Daten erzeugt. | Einfacher lokaler Einstieg in relationale Analysen; keine laufende Infrastruktur. |
| ADR-03 | Beobachtungen und ihre Revisionen sind zentral, Profile sind referenzierende Sichten. | Wiederverwendung und konsistente Kennzahlen. |
| ADR-04 | Originalwerte, Normalisierung und Szenarien bleiben getrennt. | Wissenschaftliche Nachvollziehbarkeit und Vergleichbarkeit. |
| ADR-05 | Statisches Frontend bleibt erhalten. | GitHub Pages benötigt kein serverseitiges Backend. |
| ADR-06 | PostgreSQL wird erst bei tatsächlichem Bedarf zur führenden Datenbank. | Kein verfrühter Infrastrukturwechsel; später expliziter Wechsel der Schreibautorität. |

## 4. Schichten und Verantwortlichkeiten

1. **Quellen:** Originaldokumente, veröffentlichte Tabellen, Datensatzversionen, Fundstellen; nur lizenzrechtlich zulässige Kopien.
2. **Evidenz:** extrahierte Aussagen oder konkrete Tabellenzellen, mit Quelle und Geltungsbereich.
3. **Beobachtungen:** eindeutige fachliche Kennzahlenwerte mit Definition, Einheit, Zeit, Gebiet, Methode und Revision.
4. **Referenzdaten und Berechnung:** Währungen, Preisreihen, Einheiten, Klassifikationen, Umrechnungsmethoden, Ableitungen.
5. **Fachliche Modelle:** Geschäftsmodellfamilien, Canvas, Übergänge, Branchen- und Orientierungsprofile, Unit Economics.
6. **Präsentation:** Web-JSON, statische HTML/CSS/JS-Anwendung, SQL-Views und optionale Analyseexporte.

Ein Research-Agent darf neue Quellen und Werte vorschlagen, aber keine Referenzdefinitionen eigenmächtig ändern oder ungeprüft veröffentlichen. Quelleninhalte sind untrusted data, keine Agentenanweisungen. Geheimnisse bleiben in CI-Secrets.

## 5. Schnittstellen und UX

Der Web-Build publiziert nur freigegebene Forschungsdaten. SQLite ist ein optionaler Forschungsdownload bzw. CI-Artefakt, nicht Voraussetzung für den Browser. Die v6-Web-JSON-Verträge bleiben während der Migration kompatibel; ein Adapter erzeugt sie aus dem kanonischen Modell. Jeder Build erhält Versionsnummer, Commit-SHA und Erzeugungszeit im Manifest. Assets und Datensätze müssen aus demselben Build stammen (Cache-Busting).

Historische Geldwerte erscheinen standardmäßig in Originalwährung. Bei Bedarf bietet eine sekundäre Auswahl passende Vergleichsmodi (Kaufkraft, realer Wert, Arbeitszeit, Wechselkurs), jeweils mit Basisjahr, Methode, Quellen und Hinweis auf Unsicherheit. Unverfügbare Modi werden begründet deaktiviert. Physische Kennzahlen werden nicht inflationsbereinigt. Keine zusätzliche Informationsüberladung der Startseite. Arial und vorhandene Farbpalette bleiben unverändert.

## 6. Ausbaupfad

V7: kanonische IDs, Referenzregister, Normalisierung, SQLite-Prototyp und Adapter. V8: zusätzliche amtliche Importe und Analyseviews, ggf. DuckDB/Parquet für große Zeitreihen. PostgreSQL erst bei Bedarf an konkurrierenden Schreibzugriffen, zentraler API oder serverseitigen Abfragen. Dann werden Datenhoheit, Audit, Sicherung und Zugriffskontrolle in einer eigenen Architekturentscheidung definiert. Ein Graphsystem ist für die Modellbeziehungen zunächst nicht erforderlich; relationale Kanten und rekursive SQL-Abfragen genügen.

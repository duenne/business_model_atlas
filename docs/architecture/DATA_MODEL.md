# Fachliches und relationales Datenmodell

**Status:** Zielmodell v7; Tabellenbezeichnungen sind verbindlicher Entwurf, Implementierungsdetails dürfen begründet angepasst werden.

## 1. Identitäten und Zeitdimensionen

Jede fachliche Entität erhält eine dauerhaft stabile ID (Slug mit Namensraum oder UUID). Anzeigenamen, Pfade, Jahreslabels und technische Revisionsnummern sind keine Primärschlüssel. Bestehende v6-IDs bleiben als Aliase erhalten. Historische Gültigkeit (`valid_from`, `valid_to`, Zeitgranularität) ist getrennt von Wissensstand (`recorded_at`, `superseded_at`, Revision). Intervalle werden intern als halboffen `[from,to)` geführt; bestehende inklusive Jahresgrenzen werden beim Import explizit übersetzt. Unscharfe Datierungen erhalten Präzisionsangaben, keine fingierten exakten Tagesdaten.

Ein Geschäftsmodell 1900 und dasselbe Muster 1950 sind historische Ausprägungen. Eine spätere Korrektur der Zahl von 1900 ist dagegen eine wissenschaftliche Revision derselben Beobachtung. Die Schema-Version ist eine dritte, technische Dimension.

## 2. Kernrelationen

```mermaid
erDiagram
    SUBJECT ||--o{ OBSERVATION : has
    SUBJECT ||--o| MODEL_VERSION : subtype
    SUBJECT ||--o| INDUSTRY_PROFILE : subtype
    SUBJECT ||--o| ECONOMY_PROFILE : subtype
    SUBJECT ||--o| MARKET : subtype
    SUBJECT ||--o| ORGANIZATION : subtype
    FAMILY ||--o{ FAMILY_MEMBER : contains
    MODEL_VERSION ||--o{ FAMILY_MEMBER : belongs_to
    MODEL_VERSION ||--o{ BMC_BLOCK : has
    MODEL_VERSION ||--o{ TRANSITION : source
    MODEL_VERSION ||--o{ TRANSITION : target
    MODEL_VERSION ||--o{ MODEL_INDUSTRY_LINK : contextualized_by
    INDUSTRY_PROFILE ||--o{ MODEL_INDUSTRY_LINK : links
    ECONOMY_PROFILE ||--o{ INDUSTRY_PROFILE : contextualizes
    METRIC ||--o{ OBSERVATION : defines
    OBSERVATION ||--o{ OBSERVATION_REVISION : revisions
    OBSERVATION_REVISION ||--o{ OBSERVATION_EVIDENCE : supported_by
    EVIDENCE ||--o{ OBSERVATION_EVIDENCE : supports
    SOURCE_RELEASE ||--o{ EVIDENCE : contains
    SOURCE ||--o{ SOURCE_RELEASE : versions
    OBSERVATION_REVISION ||--o{ NORMALIZATION : converted_to
    METHOD ||--o{ NORMALIZATION : computes
    OBSERVATION_REVISION ||--o{ DERIVATION_INPUT : input
    OBSERVATION_REVISION ||--o{ DERIVATION_INPUT : output
    NORMALIZATION ||--o{ NORMALIZATION_INPUT : uses
    REFERENCE_VALUE ||--o{ NORMALIZATION_INPUT : factor
```

`SUBJECT` ist eine gemeinsame referenzierbare Entität für unterschiedliche Beobachtungsgegenstände, keine ungesicherte polymorphe Zeichenkette. Jede Subjekt-ID hat genau einen zulässigen Typ; Untertabellen nutzen die ID als PK/FK. Ergänzend sind z. B. Produkt, Betrieb oder Haushalt zulässig. Zugehörigkeit zu einer Branche bedeutet nicht, dass Unternehmenswerte mit Branchenwerten addierbar sind.

## 3. Tabellen und Schlüssel

### Fachliche Entitäten

| Tabelle | Primärschlüssel und wesentliche Felder |
|---|---|
| `subjects` | `id`, `kind`, `label` |
| `organizations` | `subject_id` FK, Rechtsform, Sitz, Gültigkeit |
| `business_model_families` | `id`, Titel, Beschreibung |
| `business_model_versions` | `subject_id` FK, Modelltyp (case/typology), Gültigkeit, Referenzjahr, Gebiet, Organisationsbezug optional |
| `family_members` | PK (`family_id`,`model_id`), Rolle, Forschungsstand |
| `industry_classifications` | `id`, System, Version, Code, Titel, übergeordneter Code |
| `industry_profiles` | `subject_id` FK, Klassifikations-ID, Gebiets-ID, Zeitraum, optionale `economy_id` |
| `economy_profiles` | `subject_id` FK, Gebiets-ID, Zeitraum, statistisches System |
| `markets` | `subject_id` FK, Produkt/Leistung, Gebiets-ID, Marktdefinition |
| `model_industry_links` | `id`, Modell-ID, Branchenprofil-ID, Beziehung (case/context), Begründung, Gültigkeit |
| `bmc_blocks` | `id`, Modell-ID, Blocktyp, Text, Revision; neun standardisierte Typen |
| `transitions` | `id`, source_model_id, target_model_id, Beziehung, Gültigkeit, Gebiet, Treiber, Status |
| `lifecycle_assessments` | `id`, Modell-ID, Zeitraum, Gebiet, Status, Begründung |

Canvas-Blöcke, Übergänge und Lebenszyklusbewertungen erhalten eigene Evidenz-Zuordnungstabellen mit echten Fremdschlüsseln. Orientierung ist eine Sicht aus quantitativen Beobachtungen plus separaten qualitativen Bewertungen mit Evidenzbezug. Unit-Economics-Spezifikationen referenzieren Beobachtungen für belegte Inputs; Szenarioparameter bleiben separat.

### Beobachtungen und Herkunft

| Tabelle | Primärschlüssel und wesentliche Felder |
|---|---|
| `metrics` | `id`, Definition, Dimension, Messart, Aggregationsregel, erlaubte Einheiten, Normalisierungspolitik |
| `observations` | `id`, subject_id, metric_id, period_id, geography_id, scope_id; stabile Identität einer Erhebung/Aussage |
| `observation_revisions` | `id`, observation_id, revision_no, value_decimal, unit_id, currency_id, price_basis, reference_year, status, range_low/high, method_note, review_status, recorded_at, superseded_at |
| `sources` | `id`, Titel, Urheber, Quellentyp, kanonische URL |
| `source_releases` | `id`, source_id, Ausgabe/Release, Publikations-/Abrufdatum, URL, Lizenz, optional Hash |
| `evidence` | `id`, source_release_id, locator, claim, Kontext, Extraktionsmethode, Prüfstatus |
| `observation_evidence` | PK (`revision_id`,`evidence_id`,`role`), Rolle (supports/contradicts/context), Kommentar |
| `derivation_inputs` | PK (`output_revision_id`,`input_revision_id`,`role`), Eingabebedeutung; Formel und Methodenrevision am Output |
| `profile_observation_links` | PK (`profile_subject_id`,`observation_id`,`role`), Verwendung (highlight/context/series) |
| `research_runs` | `id`, Auftrag, Agent/Modellversion, Ausführungszeit, Commit/PR, Ergebnisstatus |
| `legacy_id_map` | PK (`namespace`,`legacy_id`), Ziel-ID und Zieltyp, eindeutige Zuordnung |

Ein Fakt kann von mehreren Fundstellen gestützt oder bestritten werden. Widersprüchliche Messungen werden nicht blind dedupliziert: eigene Beobachtungen, Verknüpfung als alternative Messung, nachvollziehbare Auswahl für eine Sicht. Genau eine aktive Revision je Beobachtung; Korrekturen erzeugen neue Revisionen. Abgeleitete Werte referenzieren konkrete Input-Revisionen, nicht nur den jeweils aktuellen Wert. Keine zirkulären Ableitungsketten. Review-Status ist unabhängig vom Erkenntnisstatus.

### Referenzdaten und Normalisierung

| Tabelle | Wesentliche Felder |
|---|---|
| `geographies` | ID, Name, Gebietstyp, historischer Gültigkeitsbereich, übergeordnete Zuordnung falls eindeutig |
| `periods` | ID, Start, Ende exklusiv, Granularität, Datierungspräzision |
| `scopes` | ID, Berichtskreis, Erhebungseinheit, Definition, Klassifikationsversion, ggf. Schwellenwert und Konsolidierung |
| `currencies` | ID, Name, ISO-Code soweit vorhanden, Währungsraum, Gültigkeit, Währungsregime |
| `units` | ID, Dimension, Skalierungsfaktor, Nenner, ggf. kanonische Einheit |
| `reference_series` | ID, Typ (CPI/Deflator/FX/PPP/Kaufkraft/Lohn/Umstellung), Gebiet, Definition, Basisjahr, Währungspaar falls zutreffend, Quelle/Release, Frequenz |
| `reference_values` | ID, series_id, period_id, Dezimalwert, Richtung/Einheit, Fundstelle, Qualitätsstatus, Release/Revision |
| `methods` | ID, Versionsnummer, Formel, Voraussetzungen, Ergebnisdimension |
| `normalizations` | ID, input_revision_id, method_id, Zielwährung, Zielpreisjahr, Zielgebiet, Ausgabeeinheit, Wert, Status, Präzision, berechnet_am |
| `normalization_inputs` | PK (`normalization_id`,`reference_value_id`,`role`), konkrete Faktoren und Indizes |

Normalisierungen sind abgeleitete Ergebnisse, keine zweite Quelle für Originalbeobachtungen. Werden normalisierte Werte für weitere Berechnungen verwendet, muss ihre Ableitungs-ID ebenfalls explizit gespeichert werden (separate typisierte Eingaberelation mit FK). Keine willkürliche Zusammenführung von Berechnungsvarianten.

## 4. Konkretes Beispiel

Aus `kleinbauer-1900` stammt der historische Berliner Roggen-Großhandelspreis 1901; die Evidenz-ID `e3` ist lokal. Zielabbildung (exemplarisch, nicht bereits vorhandene v7-Datei):

```json
{
  "id": "obs-rye-wholesale-berlin-1901",
  "subject_id": "market-rye-berlin",
  "metric_id": "commodity_wholesale_price",
  "period_id": "year-1901",
  "geography_id": "berlin-1901",
  "scope_id": "rye-wholesale-berlin",
  "revision": {
    "id": "obs-rye-wholesale-berlin-1901-r1",
    "value_decimal": "140.70",
    "currency_id": "DE_MARK_1873",
    "unit_id": "money_per_tonne",
    "price_basis": "nominal",
    "status": "documented",
    "review_status": "pending",
    "evidence_ids": ["ev:kleinbauer-1900:e3"]
  }
}
```

Der angeführte Marktpreis ist kein beobachteter Hofpreis. Die 1900er Ertragsbeobachtung (1,44 t/ha) bleibt separat. Ein daraus modellierter Hofumsatz mit angenommenem Verkaufsanteil und Preisabschlag ist ein Szenario, kein Originalwert. Eine Kaufkraftumrechnung referenziert den verifizierten Faktor für **1901**, nicht das Modellreferenzjahr 1900.

## 5. Technische Konventionen

- Geldbeträge und Faktoren als Dezimalwerte ohne binäre Rundungsfehler; JSON decimal strings für kanonische numerische Werte, Python `Decimal`. SQLite speichert sie als kanonischen Dezimaltext (oder nachgewiesen verlustfreie skalierte Integer); keine exakten Summen über implizite REAL-Konvertierung. SQL-Analyseviews mit REAL sind ausdrücklich approximativ. PostgreSQL später `NUMERIC`.
- SQLite `PRAGMA foreign_keys=ON` je Verbindung; UNIQUE für IDs und Revisionsnummern, CHECK für Status, Wertebereiche und Intervallregeln. Komplexe Invarianten zusätzlich im Validator.
- `unknown` ist NULL, nicht 0. Bei unklarer Zuordnung Quarantäne/Migrationsbericht statt stiller Annahmen.
- Einheit, Währung, Preisbasis und Maßstab (z. B. Mio.) sind getrennt. Keine Ableitung der Semantik allein aus Freitext.
- `schema_version` für jedes Dateiformat; Schemaänderungen über dokumentierte Migrationen. Datenrevisionen bleiben davon unabhängig.

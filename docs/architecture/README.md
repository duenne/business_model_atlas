# Business Model Atlas – Architektur v7

Status: Architekturvorschlag zur Implementierung, aufbauend auf v6. Die Dokumente beschreiben ein Zielmodell, nicht den bereits implementierten Zustand. Bei Abweichungen ist der aktuelle Repository-Stand zunächst zu prüfen.

## Lesereihenfolge

1. [ARCHITECTURE.md](ARCHITECTURE.md) – Ziele, Systemgrenzen und Architekturentscheidungen.
2. [DATA_MODEL.md](DATA_MODEL.md) – Entitäten, Schlüssel, Kardinalitäten, Provenienz und Versionierung.
3. [DATA_DICTIONARY.md](DATA_DICTIONARY.md) – verbindliche Kennzahlen, Einheiten, Vergleichs- und Aggregationsregeln.
4. [NORMALIZATION.md](NORMALIZATION.md) – historische Währungen, Preise, Kaufkraft, Wechselkurse und Arbeitszeit.
5. [MIGRATION_AND_QUALITY.md](MIGRATION_AND_QUALITY.md) – Migration, SQLite, Tests, Research-Workflow und Akzeptanzkriterien.

## Leitprinzip

Ein Sachverhalt wird einmal als eindeutig identifizierbare Beobachtung mit Quellenbezug erfasst. Canvas, Zeitreihen, Economic Impact Profiles und Orientierungsprofile referenzieren dieselbe Beobachtung, wenn sie wirklich denselben Sachverhalt beschreiben. Abweichende Definitionen oder konkurrierende Quellen bleiben als eigene Beobachtungen erhalten. Originaldaten werden nicht durch Berechnungen ersetzt.

## Einführung

Den Ordner `docs/architecture/` in das bestehende Repository kopieren. Der separate Implementierungsauftrag `PROMPT-V7.md` kann anschließend an Codex übergeben werden. Bestehende Dokumentation und v6-Daten bleiben erhalten; die neuen Dokumente ergänzen sie.

Der [Umsetzungsbericht für Version 7](../data-foundation-v7.md) dokumentiert den tatsächlichen Migrations- und Referenzstand sowie die SQL-Abfragen.

# Implementierungsauftrag für Codex – Business Model Atlas v7

Arbeite im bestehenden Repository `duenne/business_model_atlas` auf Basis des aktuellen `main`. Lies zunächst `docs/architecture/README.md` und alle darin verlinkten Architekturunterlagen vollständig. Diese Dokumente sind der fachliche und technische Zielrahmen. Vergleiche sie mit dem tatsächlich vorhandenen Quellcode, notiere Abweichungen und verwende vorhandene Komponenten weiter. Behandle die Architektur als Entwurf, nicht als bereits implementierte Funktionalität.

Erstelle einen Feature-Branch `feature/data-foundation-v7`. Implementiere Version 7 in nachvollziehbaren Schritten entsprechend `MIGRATION_AND_QUALITY.md`:

1. Bestandsinventur und Ausgangstests; Migrationsplan samt Alt-ID-Mapping und Datenlücken.
2. Kanonisches Beobachtungsmodell, Referenzregister, globale IDs, Quellen-/Evidenz-Provenienz und Revisionen; bestehende historische Modellversionen, Familien, Profile und Übergänge erhalten.
3. Normalisierungsengine nach `NORMALIZATION.md`, geprüfte Referenzdaten importieren, Originalwerte behalten, fehlende Faktoren explizit kennzeichnen. Keine erneute Deflation realer VGR-Reihen; keine universelle Währungs- oder Inflationsmethode.
4. Reproduzierbaren SQLite-Export mit Fremdschlüsseln, Testabfragen und Analyseviews implementieren. GitHub-JSON bleibt führend. Web-Adapter erzeugt kompatible statische Daten; keine laufende Datenbank für GitHub Pages voraussetzen.
5. Dezente Auswahl geeigneter Bewertungsmethoden in bestehenden Kennzahlen- und Vergleichsansichten; Quellen, Preisbasis und Unsicherheit sichtbar. Design (Arial, bestehende Farbpalette), progressive Offenlegung und sämtliche v6-Funktionen bewahren.
6. Agentenanweisungen, JSON-Schemas, Tests, README, Versions-/Buildmanifest und CI aktualisieren. Referenzdaten und Agentenvorschläge nicht ungeprüft veröffentlichen.

Arbeite phasenweise; führe vor größeren Änderungen einen Dry-Run durch. Bewahre alte Daten und Aliase, keine stille Deduplikation oder erfundene Daten. Verwende keine kostenpflichtige Research-API ohne vorhandene Freigabe. Wenn Referenzdaten nicht abrufbar sind, implementiere die Methode und markiere den tatsächlichen Wert als unbekannt. Dokumentiere alle Abweichungen von der Zielarchitektur und offene Aufgaben, statt die Erfüllung vorzutäuschen.

Erfülle die Abnahmekriterien aus den Architekturdokumenten. Führe die vorhandenen und neuen Python-, JavaScript-, SQLite- und Playwright-Tests aus. Prüfe Desktop, Smartphone und GitHub-Pages-Unterpfad. Veröffentliche erst nach grünen Checks. Erstelle einen Commit und einen Pull Request gegen main mit Migrationsbilanz, Testprotokoll, Quellen, Datenlücken und Entscheidungen. Kein ungeprüfter Merge. Falls der Connector den PR nicht erstellen darf, gib den tatsächlichen Branch, Commit und Compare-Link aus. Behaupte kein erfolgtes Deployment, solange es nicht belegt ist.

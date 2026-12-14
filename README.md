# Business Model Atlas · v7

Interaktive, quellenorientierte Geschäftsmodell-Bibliothek. GitHub Pages hostet ausschließlich die statisch generierte Seite; GitHub Actions führt die Recherche aus. Die vorhandenen Ford- und VW-Modelle sind vorläufige Rekonstruktionen mit übernommenen, noch auf genaue Fundstellen zu prüfenden Belegen. VW-Stückkosten sind ein Szenario, keine Istkosten.

## Version 7 · Relationales Datenfundament

Die Kennzahlen der bestehenden Fachprofile stammen aus einem gemeinsamen Beobachtungsregister. Originalwerte, Revisionen und Quellenfundstellen bleiben nachvollziehbar. Ausgewählte deutsche Geldwerte haben in den Kennzahlen und Vergleichen eine aufklappbare Kaufkraftansicht. Die Startansicht und die statische GitHub-Pages-Auslieferung bleiben erhalten.

```sh
python3 scripts/validate.py
python3 scripts/build_database.py /tmp/atlas.sqlite
python3 scripts/build.py
```

Der Workflow stellt den SQLite-Forschungsstand und das Buildmanifest als CI-Artefakt bereit. Browserzugriff funktioniert über die statischen JSON-Daten. [Migrationsbilanz, Referenzquellen und Abfragen](docs/data-foundation-v7.md) · [Architektur](docs/architecture/README.md)

## Version 6 · Evolution und Marktorientierung

**Evolution** öffnet die Familien Automobilherstellung, Landwirtschaft, Lebensmitteleinzelhandel und Fotografie. Familienzeitstrahl und Atlas-Zeitstrahl verwenden dasselbe Referenzjahr. Jede Phase öffnet ihre eigene Canvas und Unit Economics. Die Register **Evolution** und **Marktorientierung** verbinden das Geschäftsmodell mit Erhebungen, Übergängen und gegebenenfalls einem Economic Impact Profile. Die bestehende Startansicht öffnet weiterhin die Volkswagen-Canvas.

Der Canvas-Vergleich hebt Unterschiede in erschlossenen Bausteinbeschreibungen hervor. Die Economic Orientation Map zeigt nur kombinierbare Beobachtungen zu Exportquote und importierten Vorleistungen. Qualitative Einordnungen und beobachtete Kennzahlen mit anderen Bezugsgrößen lassen sich separat öffnen. [Methodik, Startbestand und Roadmap](docs/business-model-evolution.md)

```sh
python3 scripts/evolution_research.py --plan --track evolution
python3 scripts/evolution_research.py --plan --track orientation
```

Der Workflow `evolution-research.yml` kann auf `main` manuell gestartet werden. `EVOLUTION_RESEARCH_ENABLED=true` aktiviert den wöchentlichen Zeitplan. Pro Lauf sind eine Aufgabe, ein Responses-API-Aufruf, höchstens vier Web-Tool-Aufrufe und 5.200 Ausgabetokens vorgesehen. Ein offener Evolution-Recherche-PR pausiert weitere geplante Läufe. Der Workflow schreibt geprüfte Entwürfe in einen PR.

Der Pages-Build läuft auf Ubuntu 24.04 mit Node 22. Die Chromium-Tests für v5, v6 und v7 sind Voraussetzung für den Pages-Artefakt-Upload.

## Version 5 · Economic Impact Profile

Unter **Branchen & Volkswirtschaft** sind die vier Branchenprofile, die Volkswirtschaftsprofile für Deutschland und das Kaiserreich sowie der Branchenvergleich verfügbar. Der Zeitstrahl bestimmt das Referenzjahr in allen Ansichten. **Dekaden entdecken** verlinkt auf die Makro- und Branchenprofile. Branchenprofile und passende Geschäftsmodelle sind in beide Richtungen verknüpft.

Die Übersichtsseite zeigt bis zu vier Kennzahlen. Jahresreihen, Belegstellen, Dekadenverdichtung, Datenlücken und der fiskalische Szenariorechner sind in aufklappbaren Bereichen und Registern erreichbar. Geldwerte, Gebietsstände, Erhebungskonzepte und Jahresabdeckung sind dokumentiert. Die [Daten- und Methodendokumentation](docs/economic-impact.md) enthält den Quellen- und Forschungsbericht.

## Lokal ausführen

```sh
python3 scripts/build.py
python3 -m http.server 8000 --directory dist
# http://localhost:8000
```

## Deployment

Das Repository ist für GitHub Actions vorbereitet. Einmalig Settings → Pages → Build and deployment → Source: GitHub Actions einstellen. Alternativ mit `gh` (Repository-Admin, Pages-Schreibrechte):

```sh
gh api --method POST repos/duenne/business_model_atlas/pages -f build_type=workflow
# wenn Pages bereits existiert, stattdessen:
# gh api --method PUT repos/duenne/business_model_atlas/pages -f build_type=workflow
gh workflow run deploy.yml --ref main
gh run list --workflow deploy.yml --limit 5
gh run watch --exit-status
```

Voraussichtliche Standardadresse: https://duenne.github.io/business_model_atlas/ (erst nach erfolgreichem Deployment). Bei jedem Push auf main wird der Datenbestand geprüft und der öffentliche Ordner `dist/` veröffentlicht. Nur explizit freigegebene Webdateien und JSON-Daten sind im Pages-Artefakt; ein öffentliches GitHub-Repository bleibt dennoch vollständig öffentlich einsehbar.

## Research-Agent

1. In GitHub Settings → Secrets and variables → Actions den Repository-Secret `OPENAI_API_KEY` hinzufügen (separat abgerechneter API-Zugang; nie committen). Alternativ lokal `gh secret set OPENAI_API_KEY` ausführen und Schlüssel verdeckt eingeben.
2. In Settings → Actions → General ggf. „Allow GitHub Actions to create and approve pull requests“ erlauben. Agent fordert keine Freigabe an und merged nie selbst.
3. `python3 scripts/research.py --plan` zeigt nächsten Task ohne API-Aufruf. Start: `gh workflow run research.yml --ref main -f task=opel-1920-1930`. Ohne task wird der erste noch nicht vorhandene Backlog-Eintrag gewählt.
4. Workflow sammelt Quellen und Evidenzen über die OpenAI Responses API mit Websuche, erstellt danach aus diesen Evidenzen eine BMC in einem separaten API-Aufruf, prüft Referenzen und legt einen Review-Vorschlag in einem Pull Request an. Menschliche Prüfung nach `agents/review.md`, dann Merge. Agent schreibt nie auf main und verändert keine bestehenden Modelle. Ein fehlgeschlagener Lauf veröffentlicht nichts. Agenten-PRs mit GITHUB_TOKEN lösen andere Workflows ggf. nicht aus; der Research-Workflow validiert selbst vor PR-Erstellung.
5. Zeitplan Montag 06:17 UTC; standardmäßig inaktiv. Aktivierung mit `gh variable set RESEARCH_ENABLED --body true`; Deaktivierung mit `gh variable set RESEARCH_ENABLED --body false`. Ein Modell pro Lauf, max. 8 Web-Tool-Aufrufe, zwei begrenzte API-Antworten. `OPENAI_MODEL` optional (Standard `gpt-5-mini`; Verfügbarkeit im API-Konto prüfen). API-Budget im OpenAI-Projekt separat setzen; Limits pro Lauf sind keine harte Kostengarantie.

## Datenstruktur

- `data/index.json`: Modellkatalog (from/to inklusiv), Pfade relativ zur Website.
- `data/models/*.json`: BMC mit Referenzen auf Quellen, Evidenzen und Kennzahlen, Forschungsfragen und Unit Economics.
- `data/observations/`, `data/reference/`, `data/sources/register.json` und `data/evidence/canonical/`: globale Originalbeobachtungen und Referenzregister. `data/evidence/*.json` projiziert die Modellbelege mit den bisherigen lokalen IDs.
- `data/sources/archives.json`: Recherche-Einstiegspunkte (keine Belege). `dist/data/sources/source-registry.json` wird aus allen Modellen dedupliziert generiert.
- `data/schemas/`: Dokumentationsschemata. `scripts/validate.py` ist die ausführbare Prüfung inkl. referenzieller Integrität; prüft nicht die historische Wahrheit.
- `research/backlog.json`: geordnete Forschungsaufträge, manuell erweiterbar. `agents/`: Prompts und Review-Regeln.

## Economic Impact Research

```sh
python3 scripts/economic_research.py --plan
python3 scripts/economic_research.py --plan --task de-pharma-profile
python3 scripts/import_statistics.py --profile de-auto-2010 --dry-run
python3 -m pip install -r requirements-validation.txt
python3 -m unittest discover -s tests -p 'test_*.py'
node tests/unit.test.js
node tests/impact.test.js
```

Der Workflow `economic-research.yml` ist manuell auf `main` startbar. Die Option `import_only` erzeugt Review-Vorschläge zu freigegebenen Eurostat-Reihen ohne OpenAI-Aufruf. Für Quellenrecherche ist das bestehende Repository-Secret `OPENAI_API_KEY` erforderlich. Der Zeitplan wird mit `ECONOMIC_RESEARCH_ENABLED=true` bewusst aktiviert. Pro Lauf wird höchstens eine Aufgabe mit einem API-Aufruf, maximal vier Web-Tool-Aufrufen und 4.800 Ausgabetokens bearbeitet. Der Workflow bereitet einen Pull Request zur fachlichen Prüfung vor. Bei einem offenen Economic-Impact-Research-PR pausiert der Zeitplan.

## Grenzen

Der Research-Workflow unterstützt neue Geschäftsmodelle, aber noch keine automatisierte Revision bestehender Modelle, OCR-Pipeline oder eigenständige KI-Quellenprüfung. Die Recherche-API muss live eingerichtet und getestet werden. Weder URL-Treffer noch strukturelle Validierung garantieren, dass die Quelle eine Aussage stützt. Alle Agenten-PRs vor Merge fachlich prüfen; bei gleichzeitigen PRs können Konflikte im Index entstehen. Der öffentliche Bestand darf keine personenbezogenen/vertraulichen Daten oder unzulässigen Archivkopien enthalten.

## Version 3: Historische Breite und Dekaden

Sechs Modelle: Kodak, typisierter Kleinbauernhof, Ford, Google, VW, OpenAI. Die vier neuen Modelle sind quellenbasierte Entwürfe, keine abschließend fachlich geprüften Datensätze. `data/decades.json` enthält 13 kuratierte Dekadenprofile mit Quellen zu Sektoranteilen und KI-Investitionen. Die Kandidaten sind keine statistische Rangliste. Die vorhandenen Ford/VW-Daten sind ungeprüfter Altbestand.

Der Roggenrechner (in v4 unter Unit Economics) verwendet einen dokumentierten Reichsertrag 1900 und einen Berliner Großhandelspreis 1901; Fläche, Verkaufsanteil und Preisabschlag sind explizite Szenarioannahmen. Er berechnet keinen Hofgewinn. Google enthält eine berechnete Werbequote. Die Finanzierung von OpenAI ist als zugesagtes Kapital zum 31.03.2026 gekennzeichnet, nicht als Umsatz.

### Forschungsstandard
- Dokumentiert: konkrete Fundstelle, Datum, Region, Einheit, Bezugsgröße; Unternehmensselbstauskunft kenntlich machen.
- Berechnet: Formel und dokumentierte Eingaben.
- Rekonstruktion: BMC-Interpretation; einzelne nicht belegte Hypothesen explizit markieren.
- Schätzung: erst nach Quellenkalibrierung, mit Intervall, Annahmen und Unsicherheit.
- Szenario: frei wählbare Annahmen, getrennt von beobachteten Daten.
- Unbekannt: keine Zahlen erfinden.

Für Dominanz in einer Dekade sind vergleichbare Beschäftigung, Bruttowertschöpfung, Anzahl Betriebe, Verbreitung des Geschäftsmodellmechanismus und Kapitalfluss getrennt zu erheben; keine Summen oder Rankings heterogener Größen. Sektoranteile sind nur Kontext; Gebiet und statistische Klassifikationen ändern sich. Forschungsagent erweitert derzeit nur neue Canvas, nicht die Dekadenprofile automatisch.


## Version 4: Navigation, Design und Unit Economics

Die Benutzeroberfläche verwendet ausschließlich die zehn vorgegebenen CSS-Farbvariablen und Arial (sans-serif als System-Fallback). Die Canvas startet ohne Detailspalte; per Klick öffnet sich die Detailansicht. Kennzahlen, Quellen, Forschung und Unit Economics sind getrennte Register. Dekaden sind eine eigene Ansicht; Detailbelege, Methodik und Modellannahmen sind aufklappbar. Die Standardansicht bleibt VW 2019. Eingaben gelten nur für die aktuelle Browser-Sitzung und werden nicht in die Forschungsdateien geschrieben.

### IDE / Entwicklung

Die ZIP in einen Projektordner entpacken und diesen in der IDE öffnen. Voraussetzungen: Python 3 (Standardbibliothek) und Node.js für die JS-Tests; kein npm-Install, kein Frontend-Framework.

```sh
python3 scripts/build.py
node tests/unit.test.js
python3 -m http.server 8000 --directory dist
```

Dann http://localhost:8000 im Browser öffnen. Bei Änderungen an Quellcode oder Daten erneut `python3 scripts/build.py` ausführen und die Seite aktualisieren. Eine portable Offline-Vorschau erstellen: `python3 scripts/preview.py preview.html`. Diese Datei enthält alle öffentlichen Datensätze eingebettet und benötigt keinen Server. `dist/` und `preview.html` sind generierte Dateien und gehören nicht in Git.

### Einheitliche ökonomische Methodik

| Modell | Bezugseinheit | Stand |
|---|---|---|
| Kodak | Kamerakunde im ersten Jahr | Dokumentierte Endkundenpreise; Szenario zum Filmverbrauch; Herstelleranteil/Kosten offen |
| Kleinbauer | Hektar Roggenfläche pro Jahr | Reichsertrag und Großhandelspreis als Proxy; Absatzanteil/Ab-Hof-Preis als Szenario; Kosten offen |
| Ford | Fahrzeug | Historischer Listenpreis aus ungeprüftem Altbestand; Herstellererlös und Stückkosten unbekannt |
| Google | 1.000 Suchanfragen | Historische Werbequote auf Konzernebene; Suchvolumen, Klickerlös und Kosten unbekannt |
| Volkswagen | Fahrzeug | Fiktive jährliche Fix- und variable Stückkosten; Nettoerlös unbekannt |
| OpenAI | 1 Mio. abrechenbare API-Tokens | Reines Szenario mit Input-/Output-Mix; Istpreise und Istkosten nicht belegt |

- Erlös je Einheit − variable Kosten je Einheit = Deckungsbeitrag je Einheit.
- Variable Kosten je Einheit + Fixkosten der Periode / Menge = Vollkosten je Einheit.
- Erlös je Einheit − Vollkosten je Einheit = rechnerisches Ergebnis je Einheit.
- Break-even-Menge = Fixkosten / Deckungsbeitrag, nur bei positivem Deckungsbeitrag und konstanten Parametern.
- `null` bedeutet unbekannt, nie Null. Ein tatsächlicher Wert 0 bleibt 0. Division durch 0 liefert unbekannt. Kein Vergleich zwischen unterschiedlichen Währungen und Bezugseinheiten ohne zusätzliche Normalisierung.
- Festkosten und Mengen müssen dieselbe Periode und denselben Scope abbilden. VW setzt im Szenario Produktion und Absatz gleich. Ergebnisse sind keine geprüften Istkosten, kein vollständiger Unternehmensgewinn und keine historischen Schätzungen.

### Datenformat

`unit_economics` ist ein optionaler Block in `data/models/*.json`. `unit`, `currency`, `period`, `description` beschreiben die Bezugseinheit. `inputs` enthält IDs, Einheiten, Status, Werte und optional Evidenz-ID oder Obergrenze. `evidence`-Eingaben sind in der UI schreibgeschützt und müssen mit der referenzierten Evidenz übereinstimmen; `scenario` ist eine frei gewählte Annahme, `unknown` muss `null` sein. `formulas` definiert vier Eingangsgrößen (revenue, variable, quantity, fixed) mit IDs, Zahlen oder Ausdrücken wie `["mul", "price", "quantity"]`. Zulässige Operatoren: add, sub, mul, div. `unit.js` wertet sie ohne eval aus. `extra` definiert zusätzliche Kontextrechnungen; Evidenz, Altbestände und Szenarien bleiben unterscheidbar. Schemadokumentation: `data/schemas/unit-economics.schema.json`; ausführbare Struktur-/Referenzprüfung: `scripts/validate.py`.

Der Agent recherchiert künftig auch Mengen, Preisbasis, Kostenarten und geeignete Bezugseinheiten. Er erstellt weiterhin nur dokumentierte Evidenz und BMC-Vorschläge, nicht automatisch die Unit-Economics-Formeln oder kalibrierte Schätzungen. Bei neuen Datensätzen ohne `unit_economics` zeigt die UI eine entsprechende Forschungslücke. Fachlich geprüfte Schätzungen mit Intervall, Herleitung und Quellenkalibrierung sind ein nächster Ausbauschritt; im v4-Rechner bleiben solche fehlenden Daten unbekannt oder werden ausdrücklich als Szenario eingegeben.

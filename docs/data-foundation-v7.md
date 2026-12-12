# Business Model Atlas v7 · Datenfundament

## Migrationsbilanz

Die Inventur basiert auf dem öffentlichen v6-Merge `225980d53930e86ebfcbca3cbff375f2b7c3ec0b` und dem in GitHub bestätigten identischen Dateidiff des lokalen v6-Inhalts `1191d16725f8a3a7367663f2e3282c0129426120`. Der Ausgangsbuild enthielt 22 Geschäftsmodelle, vier Familien, 17 Übergänge, 47 Branchen- und Makroreihen, zehn Orientierungsprofile und 13 Dekadenprofile. Die 15 vorhandenen Python-Tests und die drei vorhandenen JavaScript-Suiten bestanden vor der Migration.

| Bestand | Migration |
| --- | ---: |
| Verglichene v6-Datendokumente | 123 von 123 semantisch identisch nach Rückprojektion |
| Übernommene v6-Beobachtungen | 586, darunter alle 454 Jahreszellen |
| Kanonische Beobachtungen insgesamt | 637, einschließlich 51 aus den bestehenden Fundstellen extrahierter Eingangsgrößen |
| Quellen und Quellenausgaben aus v6 | 118 jeweils |
| Konkrete Evidenzen | 623 |
| Globale Kennzahlendefinitionen im Startregister | 125 |
| ID-Zuordnungen | 2.069, davon 2.018 aus v6 |
| Modellbeobachtungen mit offener Zuordnung oder Preisbasis | 20 |
| Neue amtliche Referenzreihen bzw. Faktoren | 4 Reihen mit 21 geprüften Faktoren |

Die Bilanz zählt alle kanonischen Beobachtungen einschließlich mitgelieferter analytischer Rekonstruktionen. Szenarioparameter sind als Bestandteile der Unit-Economics-Spezifikationen erhalten. SQL ergänzt reproduzierbar weitere Ableitungen und die Gründe, weshalb einzelne Ergebnisse fehlen. Die Bestandsprüfsummen stehen in [v6-baseline.json](../data/reference/v6-baseline.json). Das [Alt-ID-Mapping](../data/reference/legacy-map.json) dokumentiert jede Projektionszuordnung und die Deduplikationsentscheidungen. Die Quellenverweise auf die identische Volkswagen-Preistabelle teilen eine Quellenausgabe und eine Beobachtung des Listenpreises von 1954. Die ursprünglichen Aussagen, Evidenz-IDs und Quellendarstellungen bleiben verfügbar.

Die Metrikbezeichnungen aus v6 reichen vielfach für eine Einordnung innerhalb des jeweiligen Berichtskreises. Bei unsicherer Gleichheit bleibt die Kennzahl separat. Währungs- oder Preisbasiszuordnungen aus unklaren Konzern- und historischen Altbelegen bleiben offen. `legacy_unreviewed` erhält den Review-Status `pending` und eine Normalisierungssperre. Quellen ohne in v6 erfassten Ausgabestand werden ohne bestätigtes Releasedatum geführt. Die optische Gruppierung von Webquellen nach URL ändert die getrennten Quellenausgaben im Datenfundament nicht.

## Schreibquelle und statische Website

`data/observations/`, `data/reference/`, `data/sources/register.json` und `data/evidence/canonical/register.json` halten kanonische Fakten. Ein Berichtskreis, eine Methode oder eine andere Quellenerhebung kann eine eigene Beobachtungs-ID benötigen. Eine Korrektur desselben Sachverhalts hängt eine wissenschaftliche Revision an. Revisionen tragen Originaleinheit, Währung, Preisbasis, Erkenntnis- und Prüfstatus sowie die Herkunft. Studierte Jahresintervalle sind intern halboffen.

Die Dateien unter `data/models/`, `data/timeseries/`, `data/families/`, `data/orientation/` und den anderen Profilordnern enthalten die fachlichen Strukturen. Die Pfade und lokalen IDs bleiben als Projektionselemente erhalten. `$value` und `$series_cell` referenzieren Originalbeobachtungen. `$source`, `$evidence` und `$metric` referenzieren die Register. Die öffentlichen Dateien verwenden weiter die v6-Struktur. Bewertungsmetadaten sind additive Felder. Für die portable HTML-Vorschau arbeitet derselbe Adapter. Das Buildmanifest nennt Version, Commit, Erzeugungszeit und den Fingerabdruck der gemeinsam versionierten Ressourcen.

Migrations-Dry-Run für einen ausgecheckten v6-Stand:

```sh
python3 scripts/migrate_v6.py --source /pfad/zum/v6-checkout --report /tmp/atlas-v7-dry-run.json
```

Der Dry-Run zeigt die Bilanz und dokumentiert Zuordnungen. `--write-to` schreibt in eine Arbeitskopie des gleichen v6-Stands. Der Import prüft anschließend alle Werte, Formeln, Quellen und Beziehungen über den Rückvergleich. Die eingefrorenen Prüfsummen gehören zur v6-Abnahme und sind bei zukünftigen fachlichen Revisionen aus einem v6-Checkout zu reproduzieren.

## Historische und moderne Referenzdaten

- **Kaiserreich und frühere Bundesrepublik** · Die Bundesbank-Ausgabe vom Januar 2026 liefert das Kaufkraftäquivalent in Euro zum Jahresdurchschnitt 2025. Für 1901 sind es 8,3 EUR pro historischer Mark. Der Berliner Roggen-Großhandelspreis von 140,70 Mark/t entspricht rechnerisch 1.167,81 EUR/t. Die Website rundet angesichts der historischen Unsicherheit. Die Einordnung nutzt einen reichsweiten historischen Warenkorb für einen Berliner Marktpreis. Für den Käfer liegen die Faktoren für 1954 und 1957 vor. [Bundesbank, Tabelle und Fußnoten](https://www.bundesbank.de/resource/blob/615162/9bc61627b2eaf3491c5064f4bab7f0e2/472B63F073F071307366337C94F8C870/kaufkraftaequivalente-historischer-betraege-in-deutschen-waehrungen-data.pdf)
- **Deutschland seit 1990** · Der Destatis-Gesamtindex aus GENESIS 61111-0001 liegt für die verwendeten Jahresmittel mit Basis 2020 vor. Bruttolöhne und Arbeitnehmerentgelte erhalten bei passender Abgrenzung eine Konsumkaufkraftansicht zum Preisstand 2025. Amtliche verkettete Volumen behalten ihr Referenzjahr. [GENESIS 61111-0001](https://genesis.destatis.de/datenbank/online/table/61111-0001/search/s/NjExMTEtMDAwMQ) · [Destatis Jahreswerte](https://www.destatis.de/DE/Themen/Wirtschaft/Konjunkturindikatoren/Basisdaten/vpi101a.html)
- **Euro-Umstellung** · Die Referenz 1 EUR = 1,95583 DEM ist für den rechtlichen Umstellungskontext registriert. Historische Käferpreise verwenden die zeitgenössischen DM-Kaufkraftfaktoren. [Verordnung (EG) 2866/98, Art. 1](https://eur-lex.europa.eu/eli/reg/1998/2866/oj)

Normalisierte Beträge führen die Originalrevision und alle konkreten Indexzellen. Der Import erhält die Dezimalpräzision, und die Rechenengine prüft Richtung, Preisbasis, Gebiet, Währung und Jahr. Quoten, physische Kennzahlen und Szenarien bleiben bei ihrer Originalbasis. Betriebswirtschaftliche Kosten, Umsatz und Exportvolumen benötigen zur Realwertanalyse geeignete Deflatoren. Geprüfte Produktionsreihen für sektorale Deflatoren, Wechselkurse, PPP und Stundenlöhne fehlen im Startumfang. Die Rechenpfade sind verfügbar, und die zugehörigen Forschungsdaten bleiben offen.

## SQLite und Review

```sh
python3 scripts/validate.py
python3 scripts/import_price_indices.py
python3 scripts/build_database.py /tmp/atlas.sqlite
python3 scripts/build.py
python3 scripts/preview.py /tmp/atlas.html
sqlite3 /tmp/atlas.sqlite < database/examples.sql
```

Die erzeugte Datenbank verwendet Fremdschlüssel, eindeutige aktive Revisionen, Indizes und Dezimaltext. Der Export baut sie transaktional neben dem Ziel, prüft Fremdschlüssel und Integrität und ersetzt das Ziel atomar. Gleiches JSON erzeugt im selben SQLite-Toolchain-Build dieselbe Datei. Zeitstempel der Veröffentlichung liegen im separaten Manifest. Die explizit approximative Beschäftigungsansicht sowie die illustrative Ertragsrechnung in den Beispielabfragen nutzen SQLite-REAL. Exakte Originalbeträge und Referenzfaktoren stehen in den Provenienzviews. Für weitere Vergleiche gelten Gebiet, Erhebungseinheit, Scope, Periode, Währung und Preisbasis.

Der Branchenexport enthält normalisierte Roh- und abgeleitete Beobachtungen und die Qualifikationen der Vergleichbarkeit. Für Roggen vergleichen die Beispiele bewusst getrennte Definitionen. Der Reichswert bezieht sich auf Roggen. Die moderne Reihe umfasst Roggen und Wintermenggetreide bei einer berichteten Standardfeuchte. Eine belastbare Änderungsrate ist hierfür offen.

Der Forschungs-Workflow legt Modellvorschläge in `research/model-proposals/` und amtliche Importänderungen in `research/statistics-proposals/` ab. Die beiden Evolution-Aufgaben und die Branchenrecherche behalten ihre vorhandenen Kostenlimits und PR-Ausgabe. Referenz-CSV können mit `scripts/import_price_indices.py --series … --csv … --edition … --retrieved YYYY-MM-DD` als Review-Kandidaten vorgelegt werden. Die CLI berechnet einen Hash des Quellauszugs. Fachlich bestätigte Vorschläge werden in einem geprüften Commit ins kanonische Register übernommen. Ein Live-Aufruf der Research-API ist kein Bestandteil der Tests.

## Verbleibende Aufgaben

- Stärker harmonisierte Gebiete, Klassifikationen, Währungsräume und statistische Scopes für weitere Querschnittsvergleiche erschließen.
- Arbeitszeitäquivalente und reale Agrar-, Produktions- und Investitionswerte mit geeigneten Preis- und Lohnreihen belegen.
- Bei einer neuen Ausgabe von Preisindizes die Referenzserie versionieren und ältere Faktoren für frühere Berechnungen verfügbar halten.
- Für historische Währungsreformen und sehr hohe Inflation sind feinere Perioden und eine geeignete rechtliche oder statistische Einordnung erforderlich.

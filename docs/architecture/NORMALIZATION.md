# Normalisierung historischer Geldwerte und wirtschaftlicher Vergleich

**Status:** vorgeschlagene Methodik v7. Default der Website ist der Originalwert. Eine Vergleichsdarstellung ist keine Korrektur des Originals. Geldwerte unterschiedlicher Zeiten lassen sich nur hinsichtlich einer klar definierten Fragestellung harmonisieren.

## 1. Währungsregister

Eine Währung ist durch Währungsraum, Regime und Gültigkeit identifiziert. ISO-Codes allein reichen historisch nicht aus. Initiale IDs z. B. `DE_MARK_1873` (Mark im Kaiserreich), `DE_PAPIERMARK` (historische analytische Bezeichnung; Abgrenzung quellenbezogen), `DE_REICHSMARK`, `DE_RENTENMARK`, `DE_DEUTSCHE_MARK`, `DE_DDR_MARK` (bei Bedarf nach historischen Regimen weiter unterteilen), `EUR`, `USD`. Gültigkeiten und Parallellauf sind aus Quellen zu belegen; keine implizite Zuordnung allein anhand des Jahres. Bei mehrdeutiger Bezeichnung „Mark“ bleibt die Währungszuordnung offen, bis Gebiet, Zeitraum und Quelle sie klären.

Rechtsverbindliche Umrechnung (z. B. Euro/DM) ist von Kaufkraft und Wechselkurs zu unterscheiden. Die feste Euro-Umstellung betrug 1 EUR = 1,95583 DM. Sie ist kein Inflationsfaktor und keine Methode zur Umrechnung von Reichsmark oder DDR-Mark. Währungsreformen können unterschiedliche Regeln je Forderungs-, Vermögens- und Einkommensart enthalten; diese brauchen eigene Methoden und Anwendungsgrenzen.

## 2. Unterstützte Vergleichsmethoden

| Methoden-ID | Zweck | Rechenweg / Voraussetzung |
|---|---|---|
| `original` | Historischer Originalbetrag | Keine Umrechnung; Währung, Preisbasis, Einheit und Datum anzeigen |
| `legal_conversion` | Rechtsgültige Währungsumstellung | Wert × belegter Umstellungsfaktor in expliziter Richtung; sachlicher Geltungsbereich |
| `market_fx` | Nominaler Gegenwert zum historischen Kurs | Wert × Zielwährung je Ursprungswährung; Datum/Frequenz/Markt, passende Art (Bestand/Strom) |
| `cpi_deflation` | Konsumkaufkraft innerhalb eines Währungs-/Gebietsregimes | Wert × Preisindex Basisjahr / Preisindex Ursprungsperiode; gleiche konsistente Indexreihe |
| `historical_purchasing_power` | Vergleich historischer deutscher Beträge mit einem Euro-Preisstand | Wert × belegter direkter Kaufkraftfaktor des betreffenden Jahres und Regimes |
| `sector_deflation` | Realer Produktions-/Investitionswert | Wert × geeigneter branchenspezifischer Deflator Basisjahr / Ursprungsjahr; fachliche Eignung dokumentieren |
| `official_volume` | Amtlich preisbereinigte VGR | Vorliegende reale Reihe direkt verwenden, nicht nochmals deflationieren |
| `ppp` | Internationaler Preisniveauvergleich | Division durch lokale Währung je PPP-Referenzeinheit bzw. explizit dokumentierte Richtung; Jahr und Aggregat müssen passen |
| `labor_time_equivalent` | Erschwinglichkeit in Arbeitszeit | Historischer Betrag / zeit- und ortsgleicher vergleichbarer Stundenlohn; Brutto/Netto, Personengruppe, tatsächlich geleistete Stunden angeben |

Zielpreisjahr für die erste Konsumkaufkraftansicht: 2025, **nur sofern eine geprüfte Referenzreihe mit diesem Basisjahr vorliegt**. Für amtliche verkettete Volumenreihen kann 2020 das vorgegebene Referenzjahr bleiben. Kein erzwungenes einheitliches Basisjahr für alle ökonomischen Größen. Methoden und Zieljahr sind konfigurierbar.

## 3. Auswahl nach ökonomischer Fragestellung

- Löhne/Haushaltseinkommen: Verbraucherpreisindex oder historisches Kaufkraftäquivalent; Arbeitszeitäquivalent bei passenden Lohndaten.
- Konsumgüterpreise: allgemeine Konsumkaufkraft für Erschwinglichkeit, produktspezifische Preise für relative Preisentwicklung. Qualitätsänderungen und Warenkorb beachten.
- Getreide, Maschinen, Kapitalgüter: geeignete Erzeuger-/Investitionsgüterpreisreihen für reale Entwicklung; CPI nur als gesonderte Kaufkraftinterpretation.
- Bruttowertschöpfung und BIP: amtliche reale VGR-Reihen bevorzugen. Verkettete Volumen sind außerhalb bestimmter Bezugsperioden im Allgemeinen nicht additiv; keine erneute CPI-Bereinigung.
- Umsatz, Kosten und Gewinne: nominale und real interpretierte Werte getrennt; ein einzelner CPI ist kein geeigneter Universaldeflator für alle betrieblichen Kostenarten.
- Export und Import: für nominale Handelswerte konsistente FX-Reihen bzw. offizielle Werte, für reale Entwicklung geeignete Handelsdeflatoren; Produktmarkt und Wirtschaftszweig trennen.
- Internationale Makrovergleiche: PPP passend zum Aggregat (z. B. BIP oder Konsum) und Berichtsjahr, nicht blind auf einzelne Unternehmen oder Produkte anwenden.

Grenzüberschreitende Mehrschrittverfahren explizit definieren: z. B. historischer USD-Betrag → nominale EUR zum historischen Kurs → Euro-Kaufkraft im Zieljahr. Das ist eine andere Frage als US-Konsumkaufkraft oder eine PPP-Umrechnung. Historische Durchschnittskurse für Stromgrößen, passende Stichtagskurse für Bestände; ggf. unterjährige Werte berücksichtigen. Keine heutige Wechselkursumrechnung historischer Beträge ohne ausdrückliche Szenario-Kennzeichnung.

## 4. Referenzdaten, Provenienz und Rechenprotokoll

Eine Referenzreihe besitzt ID, Definition, Gebiet, Einheit, Richtung des Faktors, Basisjahr, Frequenz, statistisches System, Quelle/Release, Lizenz und Abrufdatum. Jeder einzelne Faktor trägt Periode, Wert, Fundstelle und Qualitätsstatus. Originalquellen bei Import versionieren oder Hash/Datei-ID sichern, soweit zulässig. Keine Umrechnungsfaktoren aus KI-Gedächtnis übernehmen.

Eine Normalisierung speichert Input-Revisions-ID, Methoden-ID inkl. Version, alle konkreten Referenzwert-IDs, Zielwährung/-gebiet/-preisjahr, Ergebniswert, Einheit, Status, Unsicherheit und Berechnungszeitpunkt. Keine Überschreibung bei Indexrevision; neue Ausgabe erzeugen. Das Ergebnis muss anhand der gespeicherten Inputs reproduzierbar sein.

Synthetischer Rechentest: Ausgangsbetrag 100 EUR, Index Ursprung 80, Index Ziel 120 → 150 EUR in Zielpreisen. Diese Testwerte sind keine historischen Preisindizes. Für den tatsächlichen Berliner Roggenpreis 1901 (140,70 Mark/t) gilt erst nach geprüftem Import: `140.70 × Bundesbank-Faktor für 1901`, Ergebnis EUR/t zum veröffentlichten Zielpreisstand. Es wird hier bewusst kein nicht erneut geprüfter Zahlenfaktor als produktiver Referenzwert festgeschrieben.

## 5. Historische Sonderfälle

- Hyperinflation: Monats-/Tageswerte, Preis- und Kursregime; keine Jahresfaktoren ohne belastbare zeitliche Zuordnung.
- Krieg, Rationierung, administrierte Preise: amtliche Preise können tatsächliche Verfügbarkeit oder Marktpreise unzureichend abbilden.
- Währungsreform 1948, DDR und Wiedervereinigung: keine pauschalen Umstellungsketten; Rechtslage und Bewertungszweck separat dokumentieren.
- Historische Gebietsstände: Indexgebiet und Beobachtungsgebiet müssen passen oder Abweichung methodisch begründet sein.
- Fehlt ein Faktor, ist das Ergebnis NULL mit Grund; keine automatische Fortschreibung, Interpolation oder Gleichsetzung.
- Unsicherheit aus Input und Faktor berücksichtigen; Bandbreiten, Grenzen und Rundung nachvollziehbar anzeigen. Keine Scheingenauigkeit.

## 6. Referenzquellen (Recherche- und Importkandidaten)

- Deutsche Bundesbank: [Kaufkraftäquivalente historischer Beträge in deutschen Währungen](https://www.bundesbank.de/de/statistiken/konjunktur-und-preise/-/kaufkraftaequivalente-historischer-betraege-in-deutschen-waehrungen-615162).
- Destatis: [Verbraucherpreisindex](https://www.destatis.de/DE/Themen/Wirtschaft/Preise/Verbraucherpreisindex/_inhalt.html), Erzeugerpreis- und Investitionsgüterpreisstatistiken über GENESIS.
- Eurostat: [VGR nach Wirtschaftszweigen](https://ec.europa.eu/eurostat/databrowser/view/nama_10_a64/default/table?lang=de), Preisindizes und PPP.
- OECD: [Purchasing Power Parities](https://www.oecd.org/en/data/datasets/purchasing-power-parities.html).
- Bundesbank und EZB: historische bzw. moderne Wechselkurse, Währungsumstellung; konkrete Serien und Perioden im Import dokumentieren.
- Historische Statistische Jahrbücher, FES, Wirtschaftsdienst: Lohn- und Preisreihen, Arbeitszeiten. Historische Reihen auf Definition, Gebiet und OCR-Fehler prüfen.

Die Liste ist ein Quellenwegweiser, kein bereits importierter oder erneut geprüfter Referenzdatensatz. Vor Einsatz konkrete Tabellen, Releases und Werte verifizieren.

## 7. Darstellung und Tests

Originalwert bleibt immer erreichbar. Umschalter nur für verfügbare und fachlich geeignete Methoden; Methode, Zieljahr und Quellenhinweis direkt am Wert, Details aufklappbar. Keine automatische Neuberechnung von physischen Größen oder Quoten. Pflichtprüfungen: FX-Richtung, Indexquotient, Skalierung Mio./Einzelwert, fehlender Faktor, Nullnenner, falsches Währungsregime, unpassendes Gebiet, doppelte Deflation, verkettete Werte, negative zulässige Geldbeträge, Wiederholbarkeit nach Indexrevision, unsichere historische Perioden.

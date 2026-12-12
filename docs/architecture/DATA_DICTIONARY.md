# Kennzahlenregister und Vergleichsregeln

**Status:** Zielstandard v7. Das bestehende `data/impact-metrics.json` wird nach einer Bestandsaufnahme in das gemeinsame Register überführt. Bestehende IDs dürfen als Aliase erhalten bleiben; keine automatische Gleichsetzung ähnlich benannter Kennzahlen.

## 1. Pflichtfelder einer Kennzahlendefinition

`id`, `label_de`, optional `label_en`, `definition`, `dimension`, `allowed_units`, `measurement_kind`, `aggregation_rule`, `comparison_requirements`, `normalization_policy`, `aliases`, `definition_version`. Statistische Definitionen und Berichtskreise sind explizit getrennt; eine Definition kann mehrere kompatible Berichtsreihen besitzen. Ändert sich die fachliche Bedeutung, ist eine neue Definition bzw. ID erforderlich.

## 2. Initiales Register (Auszug)

| Metric-ID | Bedeutung / Abgrenzung | Einheit | Zeitaggregation |
|---|---|---|---|
| `employment_persons` | Erwerbstätige inkl. Selbstständiger, soweit Definition dies umfasst | Personen | Jahresdurchschnitt; über Jahre zeitgewichtet mitteln |
| `employees_persons` | Arbeitnehmer ohne Selbstständige | Personen | Mittel, nicht Summe |
| `employment_fte` | Vollzeitäquivalente | FTE | Mittel |
| `employment_person_years` | Beschäftigungsvolumen über einen Zeitraum | Personenjahre | Summe aus kompatiblen Jahresdurchschnitten × Dauer |
| `hours_worked` | Tatsächlich geleistete Arbeitsstunden | h | Summe |
| `gross_wages` | Bruttolöhne und -gehälter | Geld | Summe bei disjunkten Zeiträumen; Preisbasis angeben |
| `employee_compensation` | Arbeitnehmerentgelt inkl. AG-Sozialbeiträgen | Geld | Summe; keine Doppelzählung mit Bruttolohn |
| `revenue` | Umsatzerlöse nach definierter Rechnungslegung | Geld | Summe; Konsolidierung beachten |
| `gross_output` | Bruttoproduktionswert, nicht Umsatz | Geld | Summe bei kompatibler Preis- und Erhebungsbasis |
| `gross_value_added` | Produktionswert abzüglich Vorleistungen | Geld | Nominale additive Werte; reale Verkettung gesondert |
| `real_gva` | Preisbereinigte BWS, amtliche Volumenreihe | Geld / Index | Keine pauschale sektorübergreifende Addition verketteter Werte |
| `intermediate_consumption` | Vorleistungen | Geld | Summe bei kompatibler Basis |
| `fixed_costs` | Mengenunabhängige Kosten im definierten Zeitraum und relevanten Mengenbereich | Geld | Summe bei gleicher Kostendefinition |
| `variable_cost_per_unit` | Mengenabhängige Kosten pro definierter Einheit | Geld/Einheit | Gewichtung nach Menge |
| `unit_net_revenue` | Nettoerlös je verkaufter Einheit | Geld/Einheit | Gesamt-Nettoerlös / Gesamtmenge |
| `contribution_margin_per_unit` | Nettoerlös minus variable Kosten pro Einheit | Geld/Einheit | Aus Komponenten neu berechnen |
| `export_value` | Exporte aus definiertem Gebiet, nicht Auslandsumsatz | Geld | Summe |
| `import_value` | Importe in definiertes Gebiet | Geld | Summe |
| `export_quota` | Exporte / inländischer Produktionswert, gleiche Basis | % | Quotient aggregierter kompatibler Komponenten |
| `import_penetration` | Importe / inländische Güterverfügbarkeit (Produktion + Importe − Exporte; Definitionsanpassungen dokumentieren) | % | Quotient aggregierter Komponenten |
| `imported_intermediate_share` | Direkt importierte Vorleistungen / gesamte Vorleistungen | % | Quotient aggregierter Komponenten |
| `domestic_export_value_share` | Inländische Wertschöpfung in Exporten / Bruttoexporte | % | Quotient aggregierter Komponenten |
| `foreign_production_share` | Auslandsproduktion / weltweite Produktion eines Unternehmens | % | Mengen- oder wertgewichtete Quote; getrennte Definitionen |
| `social_contributions` | Sozialversicherungsbeiträge nach Zweig und AG/AN | Geld | Disjunkte Komponenten summieren |
| `tax_revenue_attributed` | Zurechenbares Steueraufkommen nach Steuerart | Geld | Disjunkte Komponenten summieren; Szenario separat |
| `subsidies` | Zurechenbare Subventionen nach Definition | Geld | Summe, getrennt von Steuern |
| `gross_fixed_capital_formation` | Bruttoanlageinvestitionen | Geld | Summe; real und nominal trennen |
| `capital_stock` | Anlagevermögen, Brutto-/Netto- und Bewertungsbasis explizit | Geld | Bestand zum Stichtag, nicht summieren |
| `rd_expenditure` | FuE-Aufwand im definierten Berichtskreis | Geld | Summe |
| `establishments_count` | Betriebsstätten, nicht Unternehmen | Anzahl | Stichtagsbestand oder definiertes Mittel |
| `enterprises_count` | Unternehmen nach Erhebungsdefinition | Anzahl | Bestand/Mittel |
| `farm_area` | Landwirtschaftliche Fläche bzw. spezifische Kulturfläche gemäß Scope | ha | Bestand; keine Zeitaddition |
| `crop_yield` | Erntemenge je Fläche einer definierten Kultur | t/ha | Gesamtmenge / Gesamtfläche |
| `commodity_wholesale_price` | Großhandelspreis eines Produkts am definierten Markt | Geld/t | Mengen- oder zeitgewichtetes Mittel laut Quelle |
| `labor_productivity` | Reale BWS je geleisteter Stunde; physische Produktivität separat | Geld/h | Quotient aggregierter Komponenten, kompatible Basis |

Zusätzliche Metriken nur nach Review aufnehmen. Einheiten und Definitionen für abgeleitete Kennzahlen explizit festlegen. Währungs- oder preisbereinigte Varianten erhalten eine eindeutige Methoden- und Ergebnis-ID; sie werden nicht als neue, unverbundene Rohbeobachtungen gespeichert.

## 3. Einheiten und Klassifikationen

Physische Einheiten: Person, FTE, Stunde, Stück, kg, t, ha, m², kWh, t CO₂e. Monetäre Einheiten: Geld, Geld/t, Geld/Stück, Geld/ha, Geld/h. Skalierung (Tsd., Mio., Mrd.) ist ein eigener, exakt definierter Faktor. Prozent wird eindeutig als 0–100 gespeichert; Bruchteile separat als 0–1. Negative Werte können bei Gewinnen, Nettoexporten, Veränderungen usw. zulässig sein. Keine generelle Nichtnegativitätsregel für alle Metriken.

Statistische Klassifikationen: System + Version + Code (z. B. WZ 2008 C29, NACE Rev. 2 C29, HS 8703). Zuordnungen zwischen Klassifikationen sind eigene, zeitabhängige Crosswalks mit Status und Quelle. Ein Produktmarkt (HS) ist nicht automatisch ein Wirtschaftszweig (NACE). Historische Gebietsstände, Erhebungsschwellen, Jahresdurchschnitt/Stichtag und Unternehmens-/Betriebsstättenbezug sind zwingende Vergleichsdimensionen.

## 4. Erkenntnisstatus und Review

| Kanonischer Status | Bedeutung |
|---|---|
| `documented` | Direkt dokumentierte Aussage/Messung mit Fundstelle |
| `calculated` | Reproduzierbar aus benannten Eingaben berechnet |
| `reconstructed` | Analytische, quellenbasierte Rekonstruktion |
| `estimated` | Empirisch begründete Schätzung mit Annahmen und Unsicherheit |
| `hypothetical` | Szenario oder frei gesetzter Parameter |
| `unknown` | Nicht verfügbar oder nicht bestimmbar; Wert NULL |

Review separat: `pending`, `verified`, `rejected`, `superseded` (fachliche Prüfung bzw. Ablösung). `legacy_unreviewed` aus v6 darf nicht als verifizierter Beleg gelten; Ursprung erhalten, Review pending. Legacy `evidence` bei Unit Economics beschreibt eine Referenz auf einen belegten Input, nicht automatisch den Erkenntnisstatus. Mapping aller v6-Enums dokumentieren; keine Hochstufung durch Migration. Berechnete Ergebnisse tragen zusätzlich die Unsicherheit bzw. den Szenariocharakter ihrer Inputs; ein mathematisch korrektes Szenario bleibt hypothetisch, nicht empirisch bestätigt.

## 5. Vergleichsgate und Aggregation

Vor jedem Vergleich: Metrikdefinition, Einheit/Skala, Währung und Preisbasis, Gebiet, Zeitbezug, Scope, Konsolidierung, Klassifikation, Messart und Datenqualität prüfen. Ergebnis `comparable`, `qualified` (nur mit sichtbarem Hinweis), `not_comparable` (keine Differenz/Quote berechnen). Jede Warnung nachvollziehbar ausgeben.

Dekaden als 1900–1909 usw.; 2010–2020 ist ein elfjähriges Profil, nicht eine Dekade. Aggregation der 2010er nutzt 2010–2019, 2020 gehört zur nächsten Dekade. Jahresabdeckung (n/erwartet) und Teiljahre kennzeichnen. Fehlende Werte nie mit Null füllen oder ohne ausgewiesene Methode interpolieren. Keine Quotenmittelung, wenn der sachgerechte Nenner fehlt. Kumulative nominale Zahlungsströme können als solche ausgewiesen werden, sind aber kein Maß konstanter Kaufkraft.

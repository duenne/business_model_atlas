#!/usr/bin/env python3
"""Compute auditable comparison values with explicit market, scope and method gates."""
from decimal import Decimal, localcontext
import argparse
import json

from foundation import DECIMAL, ROOT, current, decimal_text, foundation, raw, stable_id, unique

METHODS = {
    'original': ('Originalwert', 'x'),
    'legal_conversion': ('Gesetzlicher Umstellungskurs', 'x × Zielwährung je Ursprungswährung'),
    'market_fx': ('Historischer Wechselkurs', 'x × Zielwährung je Ursprungswährung'),
    'cpi_deflation': ('Konsumkaufkraft nach Verbraucherpreisindex', 'x × Index(Zieljahr) / Index(Ursprungsjahr)'),
    'historical_purchasing_power': ('Historisches Kaufkraftäquivalent', 'x × Kaufkraftfaktor des betreffenden Jahres und Währungsregimes'),
    'sector_deflation': ('Sektoral preisbereinigt', 'x × Deflator(Zieljahr) / Deflator(Ursprungsjahr)'),
    'official_volume': ('Amtlich preisbereinigt', 'x (amtliches verkettetes Volumen)'),
    'ppp': ('Kaufkraftparität', 'x / lokale Währung je PPP-Einheit'),
    'labor_time_equivalent': ('Arbeitszeitäquivalent', 'x / zeit- und ortsgleicher Stundenlohn'),
}
PRICE_INDEX = {'cpi_deflation', 'sector_deflation'}
NOMINAL = {'nominal', 'current-basic-prices', 'current-customs-cif-fob', 'current-replacement'}


def reference_data(atlas):
    registry = raw('data/reference/series/values.json', atlas.root)
    refs = unique(registry['series'])
    values = unique(v for series in refs.values() for v in series['values'])
    for series in refs.values():
        if series['method'] not in METHODS or series['release_id'] not in atlas.releases:
            raise ValueError(f'{series["id"]}: missing method or release')
        if series['geography_id'] not in atlas.register['geographies'] or set(series['geography_coverage']) - atlas.register['geographies'].keys():
            raise ValueError(f'{series["id"]}: unknown reference geography')
        if any(series[c] and series[c] not in atlas.register['currencies'] for c in ('source_currency_id', 'target_currency_id')):
            raise ValueError(f'{series["id"]}: invalid currency pair')
        years = [r['year'] for r in series['values']]
        if len(set(years)) != len(years):
            raise ValueError(f'{series["id"]}: duplicate period')
        for row in series['values']:
            if not DECIMAL.fullmatch(row['value_decimal']) or Decimal(row['value_decimal']) <= 0 or not row['locator']:
                raise ValueError(f'{row["id"]}: invalid reference factor or locator')
    return refs, values


def compute(method, value, references, direction):
    """Use decimal arithmetic. Reference units express the direction, never infer it."""
    x = Decimal(value)
    factors = [Decimal(r) for r in references]
    if not x.is_finite() or any(not r.is_finite() or r <= 0 for r in factors):
        raise ValueError('Non-finite or non-positive reference factor')
    with localcontext() as context:
        context.prec = max(50, len(x.as_tuple().digits) + sum(len(f.as_tuple().digits) for f in factors) + 10)
        if method in PRICE_INDEX and direction == 'index' and len(factors) == 2:
            return decimal_text(x * factors[1] / factors[0])
        if len(factors) == 1 and method in {'legal_conversion', 'market_fx', 'historical_purchasing_power', 'ppp', 'labor_time_equivalent'}:
            if direction == 'target_per_source' and method != 'labor_time_equivalent':
                return decimal_text(x * factors[0])
            if direction == 'source_per_target' and method != 'historical_purchasing_power':
                return decimal_text(x / factors[0])
        if method in {'original', 'official_volume'} and not factors:
            return decimal_text(x)
    raise ValueError('Incompatible method, reference direction or factor count')


def normalize(atlas, row, revision, method, series=None, *, target_year=2025):
    period = atlas.register['periods'][row['period_id']]
    unit = atlas.register['units'][revision['unit_id']]
    metric = atlas.register['metrics'][row['metric_id']]
    year = period['start']
    target_currency = series['target_currency_id'] if series else revision['currency_id']
    if method in {'original', 'official_volume'}:
        target_year = revision['reference_year']
    result = {
        'input_revision_id': revision['id'], 'method_id': f'method:{method}:1',
        'target_year': target_year, 'target_currency_id': target_currency,
        'target_geography_id': series['geography_id'] if series else row['geography_id'],
        'unit_id': revision['unit_id'], 'value_decimal': None, 'range_low': None, 'range_high': None,
        'status': 'unknown', 'input_status': revision['status'], 'reference_ids': [], 'reference_series_id': series['id'] if series else None,
        'precision': series['display_significant_digits'] if series else None, 'reason': None,
        'uncertainty': series['uncertainty'] if series else None,
    }

    def done(reason=None):
        result['reason'] = reason
        result['id'] = stable_id('norm', [revision['id'], result['method_id'], target_year, result['reference_series_id'],
                                          result['reference_ids']])
        return result

    if revision['value_decimal'] is None:
        return done('Kein Originalwert vorhanden.')
    if method in {'original', 'official_volume'}:
        if method == 'official_volume' and revision['price_basis'] != 'official_volume':
            return done('Keine amtliche Volumenreihe vorhanden.')
        result.update(value_decimal=revision['value_decimal'], range_low=revision['range_low'],
                      range_high=revision['range_high'], status=revision['status'])
        return done()
    if unit['dimension'] != 'money':
        return done('Die Beobachtung hat keine Geldeinheit.')
    if revision['price_basis'] == 'official_volume':
        return done('Amtlich preisbereinigte Reihe. Eine weitere Deflation wäre methodisch unzulässig.')
    if revision['review_status'] == 'rejected' or revision['legacy_status'] == 'legacy_unreviewed' or revision['status'] == 'hypothetical':
        return done('Für ungeprüfte Altbelege und Szenarien ist kein empirischer Vergleichswert freigegeben.')
    if revision['price_basis'] not in NOMINAL or not revision['currency_id']:
        return done('Währungsregime oder nominale Preisbasis ist nicht eindeutig belegt.')
    if (method in {'cpi_deflation', 'historical_purchasing_power'} and
            metric['normalization_policy'] != 'consumer_purchasing_power'):
        return done('Für diese Kennzahl ist kein Verbraucherpreisvergleich freigegeben.')
    currency = atlas.register['currencies'][revision['currency_id']]
    start, end = currency['valid_from'], currency['valid_to']
    if year is not None and ((start and year < int(start[:4])) or (end and year >= int(end[:4]))):
        return done('Das Jahr liegt außerhalb des belegten Währungsregimes.')
    if not series:
        return done('Keine geeignete Referenzreihe für Gebiet, Zeitraum und Methode vorhanden.')
    if series['method'] != method or revision['currency_id'] != series['source_currency_id']:
        return done('Die Referenzreihe passt nicht zur Methode oder zum Währungsregime.')
    scope = atlas.register['scopes'][row['scope_id']]
    if method in {'sector_deflation', 'ppp', 'labor_time_equivalent', 'market_fx'} and (
            row['metric_id'] not in series.get('metric_ids', []) or
            row['scope_id'] not in series.get('scope_ids', [])):
        return done('Die Referenzreihe ist für diesen Berichtskreis und diese Kennzahl nicht freigegeben.')
    if method == 'market_fx' and ((scope.get('kind') == 'year_end_stock') != (series.get('timing') == 'end_of_year')):
        return done('Kursfrequenz und zeitliche Bewertung der Beobachtung stimmen nicht überein.')
    coverage = series['geography_coverage']
    if row['geography_id'] not in coverage:
        return done('Beobachtungs- und Referenzgebiet sind nicht kompatibel.')
    if year is None or period['end_exclusive'] != year + 1:
        return done('Keine eindeutig erfasste Jahresperiode.')
    if method == 'historical_purchasing_power' and target_year != series['target_year']:
        return done('Für das ausgewählte Zielpreisjahr wurde kein Faktor publiziert.')
    if method == 'legal_conversion':
        target_year = result['target_year'] = None
    periods = [year, target_year] if method in PRICE_INDEX else [year]
    by_year = {item['year']: item for item in series['values'] if item['quality'] == 'verified'}
    if any(y not in by_year for y in periods):
        return done('Der Referenzwert für das benötigte Jahr fehlt.')
    references = [by_year[y] for y in periods]
    result['reference_ids'] = [r['id'] for r in references]
    values = [r['value_decimal'] for r in references]
    for field in ('value_decimal', 'range_low', 'range_high'):
        if revision[field] is not None:
            result[field] = compute(method, revision[field], values, series['direction'])
    qualification = coverage[row['geography_id']]
    if qualification:
        result['uncertainty'] = f'{qualification} {result["uncertainty"]}'
    result['status'] = revision['status'] if revision['status'] in {'estimated', 'reconstructed'} else 'calculated'
    return done()


def available(atlas, row, revision, refs, target_year=2025):
    unit = atlas.register['units'][revision['unit_id']]
    if unit['dimension'] != 'money':
        return []
    if revision['price_basis'] == 'official_volume':
        return [normalize(atlas, row, revision, 'official_volume')]
    origin = revision['currency_id']
    methods = ['historical_purchasing_power'] if origin in {'cur:DE_MARK_1873','cur:DE_DEUTSCHE_MARK','cur:DE_REICHSMARK'} else ['cpi_deflation']
    outcomes = []
    for method in methods:
        candidates = [s for s in refs.values() if s['method'] == method and s['source_currency_id'] == origin
                      and row['geography_id'] in s['geography_coverage']]
        outcomes.extend(normalize(atlas, row, revision, method, s, target_year=target_year)
                        for s in candidates or [None])
    return outcomes


def compare(atlas, a, b):
    """Check directly comparable observations. Monetary nominal years carry a warning."""
    ra, rb = current(a), current(b)
    if any(r['value_decimal'] is None or r['status'] == 'hypothetical' or
           r['legacy_status'] == 'legacy_unreviewed' or r['review_status'] == 'rejected' for r in (ra, rb)):
        return 'not_comparable', 'Fehlender, ungeprüfter oder hypothetischer Altwert.'
    for key in ('metric_id', 'geography_id', 'scope_id'):
        if a[key] != b[key]:
            return 'not_comparable', f'Abweichende Definition, Gebiet oder Berichtskreis ({key}).'
    for key in ('unit_id', 'currency_id', 'price_basis', 'reference_year'):
        if ra[key] != rb[key]:
            return 'not_comparable', f'Abweichende Einheit oder Preisbasis ({key}).'
    pa, pb = (atlas.register['periods'][row['period_id']] for row in (a, b))
    if pa['start'] is None or pb['start'] is None or pa['granularity'] != pb['granularity']:
        return 'not_comparable', 'Abweichender oder unbestimmter Zeitbezug.'
    if ra['price_basis'] == 'unspecified':
        return 'not_comparable', 'Preisbasis unbekannt.'
    if ra['price_basis'] in NOMINAL and pa != pb:
        return 'qualified', 'Nominale Beträge zu verschiedenen Preisständen.'
    if any(r['status'] in {'estimated', 'reconstructed'} for r in (ra, rb)):
        return 'qualified', 'Mindestens eine Beobachtung enthält eine Schätzung oder Rekonstruktion.'
    return 'comparable', None


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('id')
    parser.add_argument('--target-year', type=int, default=2025)
    args = parser.parse_args()
    atlas = foundation().validate()
    refs, _ = reference_data(atlas)
    row = atlas.observations[args.id]
    print(json.dumps(available(atlas, row, current(row), refs, args.target_year), ensure_ascii=False, indent=2))

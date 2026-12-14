"""Calculate annual ratios and decade summaries from compatible source series."""
import math
from decimal import Decimal
from statistics import mean

EFFECT_METRICS = {'io_direct_employment', 'indirect_employment', 'induced_employment'}
ESTIMATED = {'estimated', 'reconstructed'}
PERIOD_AVERAGES = {'annual_average', 'annual_rate'}
PERIOD_TOTALS = {'annual_flow', 'annual_quantity'}


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def divide(numerator, denominator, scale=1):
    if not finite(numerator) or not finite(denominator) or denominator <= 0:
        return None
    return numerator / denominator * scale


def decimal_total(values):
    return float(sum(Decimal(str(value)) for value in values))


def employment_multiplier(records):
    """Type I multiplier for the same non-overlapping gross I/O effect model."""
    direct, indirect = records
    if direct.get('effect_basis') != indirect.get('effect_basis') or not direct.get('effect_basis'):
        return None
    if min(direct['value'], indirect['value']) < 0:
        return None
    return divide(direct['value'] + indirect['value'], direct['value'])


def derive(metric, spec, records):
    inputs = [records.get(key) for key in spec['inputs']]
    if any(row is None for row in inputs):
        return {'value': None, 'reason': 'Mindestens eine Eingangsreihe ist für dieses Jahr unbekannt.'}
    if any(row['status'] == 'hypothetical' for row in inputs):
        return {'value': None, 'reason': 'Szenariowerte sind von Branchenkennzahlen getrennt.'}

    mode = spec.get('mode', 'ratio')
    if mode == 'national_share':
        compatible = (
            inputs[0]['geography'] == inputs[1]['geography']
            and inputs[0]['concept'] == inputs[1]['concept']
            and inputs[0]['price_basis'] == inputs[1]['price_basis']
        )
    else:
        compatible = len({row['basis'] for row in inputs}) == 1
    if not compatible:
        return {'value': None, 'reason': 'Die statistischen Abgrenzungen der Eingangsreihen unterscheiden sich.'}

    if mode == 'employment_multiplier':
        value = employment_multiplier(inputs)
    else:
        numerator = decimal_total(row['value'] for row in inputs[:-1])
        if mode == 'domestic_share' and not 0 <= numerator <= inputs[-1]['value']:
            return {'value': None, 'reason': 'Inländische Wertschöpfung muss innerhalb der Bruttoexporte liegen.'}
        value = divide(numerator, inputs[-1]['value'], spec.get('scale', 1))

    if not finite(value):
        return {'value': None, 'reason': 'Kein positiver Nenner oder keine kompatible Effektabgrenzung.'}
    statuses = {record['status'] for record in inputs}
    status = 'estimated' if 'estimated' in statuses else 'reconstructed' if 'reconstructed' in statuses else 'calculated'
    return {
        'value': value,
        'status': status,
        'metric': metric,
        'evidence_ids': [r['id'] for r in inputs],
    }


def decade_summary(series, decade):
    """Aggregate only like observations. Coverage is against the entire decade."""
    observations = {
        int(year): row for year, row in series['observations'].items()
        if decade <= int(year) < decade + 10 and row['value'] is not None
        and row['status'] != 'hypothetical'
    }
    result = {'years': sorted(observations), 'annual_count': len(observations)}
    if not observations:
        return result

    values = [row['value'] for row in observations.values()]
    kind = series['kind']
    if kind in PERIOD_AVERAGES:
        result['average'] = mean(values)
    if kind in PERIOD_TOTALS and not series.get('price_basis', '').startswith('chain-'):
        result['total'] = decimal_total(values)
    if series.get('price_basis', '').startswith('chain-'):
        result['official_volume'] = True
    if kind == 'annual_average' and series.get('metric') == 'employment':
        result['employment_years'] = decimal_total(values)
    if kind == 'year_end_stock' and decade + 9 in observations:
        result['end_stock'] = observations[decade + 9]['value']
    result['includes_estimates'] = any(row['status'] in ESTIMATED for row in observations.values())
    return result


def annual_records(series_list, year):
    """Resolve inherited statistical metadata for each annual evidence record."""
    records = {}
    for series in series_list:
        row = series['observations'].get(str(year))
        if row is not None and row['value'] is not None:
            metadata = {k: v for k, v in series.items() if k != 'observations'}
            records[series['metric']] = {**metadata, **row, 'id': f"{series['id']}:{year}"}
    return records

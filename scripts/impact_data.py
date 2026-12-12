"""Validate the Economic Impact data and assemble the shared static dataset."""
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

from impact_calculator import EFFECT_METRICS, annual_records, decade_summary, derive, finite

ROOT = Path(__file__).resolve().parents[1]
ID = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
STATUSES = {'documented', 'calculated', 'reconstructed', 'estimated', 'hypothetical', 'unknown'}
KINDS = {'annual_average', 'annual_rate', 'annual_flow', 'annual_quantity', 'year_end_stock', 'point'}
PRICE_BASES = {'none', 'current', 'chain-2020', 'current-replacement', 'historical-current'}


def read(path, root=ROOT):
    with (root / path).open(encoding='utf-8') as file:
        return json.load(file)


def require(condition, context, message):
    if not condition:
        raise ValueError(f'{context}: {message}')


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def indexed(rows, context):
    result = {}
    for row in rows:
        key = row.get('id')
        require(isinstance(key, str) and ID.fullmatch(key) and key not in result, context, f'invalid or duplicate ID {key}')
        result[key] = row
    return result


def read_collection(directory, root):
    rows = []
    for path in sorted((root / directory).glob('*.json')):
        item = read(path, root)
        require(item.get('id') == path.stem, path, 'filename must match ID')
        require(item.get('schema_version') == 1, path, 'invalid schema version')
        rows.append(item)
    return indexed(rows, directory)


def validate_profile(profile, metrics, sources, economies, models, kind):
    key = profile['id']
    for field in ('title', 'geography', 'territory', 'classification', 'description'):
        require(nonempty(profile.get(field)), key, f'missing {field}')
    start, end = profile.get('from'), profile.get('to')
    require(type(start) is int and type(end) is int and 1800 <= start <= end <= 2100, key, 'invalid period')
    for field in ('notes', 'questions'):
        require(isinstance(profile.get(field), list) and all(map(nonempty, profile[field])), key, f'invalid {field}')
    highlights = profile.get('highlights', [])
    require(isinstance(highlights, list) and 0 < len(highlights) <= 4 and len(set(highlights)) == len(highlights)
            and all(name in metrics for name in highlights), key, 'invalid highlights')
    source_ids = profile.get('research_sources', [])
    require(isinstance(source_ids, list) and all(name in sources for name in source_ids), key, 'unknown research source')
    if kind == 'economy':
        themes = profile.get('themes', {})
        require(set(themes) == {'prevalence', 'innovation', 'capital'} and all(map(nonempty, themes.values())),
                key, 'economy needs all three research dimensions')
        return
    require(isinstance(profile.get('family'), str) and ID.fullmatch(profile['family']), key, 'invalid industry family')
    economy = economies.get(profile.get('economy_id'))
    require(economy and economy['geography'] == profile['geography'] and economy['territory'] == profile['territory']
            and economy['from'] <= start <= end <= economy['to'], key, 'industry scope must fit its economy')
    links = indexed(profile.get('model_links', []), key)
    for model_id, link in links.items():
        model = models.get(model_id)
        require(model and nonempty(link.get('note')) and link.get('relationship') in {'case', 'context'},
                key, f'invalid model link {model_id}')
        if link['relationship'] == 'case':
            require(max(start, model['from']) <= min(end, model['to']), key, 'case study requires an overlapping period')


def validate_series(series, profile, metrics, sources):
    key = series['id']
    metric = metrics.get(series.get('metric'))
    require(metric and 'derived' not in metric and metric['unit'] == series.get('unit'), key, 'invalid raw metric/unit')
    require(series.get('source_id') in sources and series.get('geography') == profile['geography'], key, 'invalid source or geography')
    for field in ('locator', 'definition', 'basis', 'concept'):
        require(nonempty(series.get(field)), key, f'missing {field}')
    require(series.get('kind') in KINDS and series.get('price_basis') in PRICE_BASES, key, 'invalid kind or price basis')
    price = series['price_basis']
    unit = series['unit']
    if unit == 'Mio. EUR (verkettet, 2020)':
        require(price == 'chain-2020', key, 'chain-linked money requires its reference year')
    elif unit in {'Mio. EUR', 'Mio. USD'}:
        require(price in {'current', 'current-replacement'}, key, 'monetary price basis required')
    else:
        require(price == 'none', key, 'physical units cannot have a price basis')
    if series['metric'] in EFFECT_METRICS:
        require(nonempty(series.get('effect_basis')) and series.get('effect_type') == 'gross_disjoint',
                key, 'I/O effects need one non-overlapping gross model definition')
    if 'import' in series:
        spec = series['import']
        dataset = spec.get('dataset', '')
        filters = spec.get('filters')
        require(spec.get('provider') == 'eurostat' and re.fullmatch(r'[a-z0-9_]+', dataset)
                and series['source_id'] == f"eurostat-{dataset.replace('_', '-')}"
                and isinstance(filters, dict) and filters.get('freq') == 'A' and 'time' not in filters
                and all(nonempty(code) and nonempty(value) for code, value in filters.items())
                and type(spec.get('factor')) is int and spec['factor'] in {1, 1000},
                key, 'invalid approved import selection')
    rows = series.get('observations')
    require(isinstance(rows, dict) and rows, key, 'observations must be a non-empty object')
    for year, row in rows.items():
        require(re.fullmatch(r'[0-9]{4}', year) and profile['from'] <= int(year) <= profile['to'], key, f'invalid year {year}')
        point = f'{key}:{year}'
        require(isinstance(row, dict) and 'value' in row and row.get('status') in STATUSES, point, 'invalid observation')
        require((row['value'] is None) == (row['status'] == 'unknown'), point, 'unknown must be null and vice versa')
        require(row['value'] is None or finite(row['value']), point, 'invalid observation value')
        if row.get('source_id') is not None:
            require(row['source_id'] in sources, point, 'unknown observation source')
        for field in ('locator', 'flag', 'note', 'assumptions', 'range_note'):
            require(field not in row or nonempty(row[field]), point, f'invalid {field}')
        if row['status'] in {'estimated', 'hypothetical', 'reconstructed'}:
            require(nonempty(row.get('assumptions')), point, 'assumptions required')
        if row['status'] == 'estimated':
            require('range' in row or nonempty(row.get('range_note')), point, 'range or explanation required')
            if series['metric'] in {'wage_tax', 'corporate_tax', 'trade_tax', 'other_tax', *metrics_contributions(metrics)}:
                require(isinstance(row.get('method_sources'), list) and row['method_sources']
                        and all(s in sources for s in row['method_sources']),
                        point, 'fiscal estimates require method sources for rates and assessed bases')
        if 'range' in row:
            bounds = row['range']
            require(isinstance(bounds, list) and len(bounds) == 2 and all(map(finite, bounds))
                    and finite(row['value']) and bounds[0] <= row['value'] <= bounds[1], point, 'invalid range')


def metrics_contributions(metrics):
    return (key for key in metrics if key.startswith(('employer_', 'employee_')) and key != 'employee_compensation')


def validate_evidence(all_series):
    evidence = {f"{series['id']}:{year}": row for series in all_series
                for year, row in series['observations'].items()}
    dependencies = {}
    for key, row in evidence.items():
        refs = row.get('evidence_ids', [])
        require(isinstance(refs, list) and all(isinstance(ref, str) and ref in evidence and evidence[ref]['value'] is not None
                                              for ref in refs), key, 'invalid evidence references')
        if row['status'] == 'calculated':
            require(refs and nonempty(row.get('note')), key, 'a calculated raw observation needs inputs and formula')
        dependencies[key] = refs

    visiting, checked = set(), set()
    def visit(key):
        require(key not in visiting, key, 'circular evidence')
        if key in checked:
            return
        visiting.add(key)
        for ref in dependencies[key]:
            visit(ref)
        visiting.remove(key)
        checked.add(key)
    for key in dependencies:
        visit(key)


def compile_impact(model_entries, root=ROOT):
    model_index = indexed(model_entries, 'model catalog')
    catalog = read('data/impact-metrics.json', root)
    metrics = catalog['metrics']
    sources = indexed(read('data/sources/economic-impact.json', root)['sources'], 'economic sources')
    for key, source in sources.items():
        parsed = urlparse(source.get('url', ''))
        require(parsed.scheme == 'https' and parsed.hostname and all(nonempty(source.get(field))
                for field in ('title', 'type', 'publisher')), key, 'invalid source')
    economies = read_collection('data/economies', root)
    industries = read_collection('data/industries', root)
    require(not economies.keys() & industries.keys(), 'profiles', 'economy/industry IDs overlap')
    profiles = {**economies, **industries}
    grouped = defaultdict(list)
    for name in ('economy', 'industry'):
        for profile in (economies if name == 'economy' else industries).values():
            validate_profile(profile, metrics, sources, economies, model_index, name)

    series_index = read_collection('data/timeseries', root)
    used_metrics = defaultdict(set)
    for series in series_index.values():
        key = series.get('profile_id')
        require(key in profiles, series['id'], 'unknown profile')
        validate_series(series, profiles[key], metrics, sources)
        require(series['metric'] not in used_metrics[key], series['id'], 'duplicate metric for profile')
        used_metrics[key].add(series['metric'])
        grouped[key].append(series)
    validate_evidence(series_index.values())

    for key, profile in profiles.items():
        series = grouped[key]
        require(series, key, 'profile has no series')
        profile['series_ids'] = [item['id'] for item in series]
        start, end = profile['from'], profile['to']
        profile['decades'] = {
            str(decade): {
                item['metric']: decade_summary(item, decade) for item in series
            } for decade in range(start // 10 * 10, end // 10 * 10 + 1, 10)
        }
        profile['derived'] = {}
        for year in range(start, end + 1):
            raw = annual_records(series, year)
            if key in industries:
                national = annual_records(grouped[profile['economy_id']], year).get('gva')
                raw['national_gva'] = national
            profile['derived'][str(year)] = {
                metric: derive(metric, spec['derived'], raw) for metric, spec in metrics.items()
                if 'derived' in spec and (metric != 'national_gva_share' or key in industries)
            }

    return {**catalog, 'industries': list(industries.values()), 'economies': list(economies.values()),
            'series': series_index, 'sources': sources}

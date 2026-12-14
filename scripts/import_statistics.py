#!/usr/bin/env python3
"""Refresh approved annual data selections from Eurostat or a reviewed CSV extract."""
import argparse
import csv
import json
import re
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from impact_data import ID, ROOT, compile_impact, read, require
from impact_calculator import finite
from foundation import decimal_text, foundation, stable_id, write

EUROSTAT = 'https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/'
MAX_BYTES = 5_000_000
MAX_QUERIES = 32


def observation(value, flag='', factor=1, *, exact=False):
    if value is not None:
        require(finite(value) or isinstance(value, Decimal) and value.is_finite(), 'statistics', 'non-numeric observation')
        value = Decimal(str(value)) * factor
        if not exact:
            value = float(value)
            require(finite(value), 'statistics', 'overflow after unit conversion')
    result = {'value': value, 'status': 'unknown' if value is None else 'documented'}
    if flag:
        result['flag'] = flag
    if value is not None and 'e' in flag.split():
        result.update(status='estimated', assumptions='Amtliche Quellreihe mit Schätzkennzeichen e.',
                      range_note='In der amtlichen Quellzelle ist keine Bandbreite ausgewiesen.')
    return result


def decode_eurostat(payload, filters, start, end, factor=1, *, exact=False):
    """Select by dimension code and preserve sparse/null cells and quality flags."""
    dimensions, sizes = payload['id'], payload['size']
    require(payload.get('class') == 'dataset' and len(dimensions) == len(sizes)
            and set(dimensions) == {*filters, 'time'}, 'Eurostat', 'unexpected response dimensions')
    indexes = {}
    for dimension, size in zip(dimensions, sizes, strict=True):
        index = payload['dimension'][dimension]['category']['index']
        indexes[dimension] = {key: i for i, key in enumerate(index)} if isinstance(index, list) else index
        require(set(indexes[dimension].values()) == set(range(size)), dimension, 'invalid category index')
    require(all(filters[k] in indexes[k] for k in filters), 'Eurostat', 'requested series is absent')
    values, flags = payload['value'], payload.get('status', {})
    if isinstance(values, list):
        values = {str(i): v for i, v in enumerate(values)}
    if isinstance(flags, list):
        flags = {str(i): s for i, s in enumerate(flags) if s}
    result = {}
    for year in range(start, end + 1):
        key = str(year)
        if key not in indexes['time']:
            result[key] = observation(None)
            continue
        offset = 0
        for dim, size in zip(dimensions, sizes, strict=True):
            offset = offset * size + indexes[dim][key if dim == 'time' else filters[dim]]
        result[key] = observation(values.get(str(offset)), flags.get(str(offset)) or '', factor, exact=exact)
    require(any(row['value'] is not None for row in result.values()), 'Eurostat', 'response has no observations')
    return result


def decode_csv(file, start, end, *, exact=False):
    """Read an explicitly mapped CSV with values already in the target series unit."""
    dialect = csv.DictReader(file)
    require(dialect.fieldnames in (['year', 'value'], ['year', 'value', 'flag']),
            'CSV', 'expected year,value[,flag] columns')
    observations = {}
    for row in dialect:
        key = row.get('year', '')
        require(set(row) <= {'year','value','flag'} and isinstance(key, str) and re.fullmatch(r'\d{4}', key)
                and start <= int(key) <= end and key not in observations, 'CSV', 'invalid or duplicate year')
        token = (row.get('value') or '').strip()
        require(token in {'', ':'} or re.fullmatch(r'[+-]?\d+(?:\.\d+)?', token), 'CSV', f'invalid number in {key}')
        observations[key] = observation(Decimal(token) if token not in {'', ':'} else None, (row.get('flag') or '').strip(), exact=exact)
    require(observations, 'CSV', 'no rows')
    return observations


@lru_cache(maxsize=MAX_QUERIES)
def fetch_eurostat(dataset, filters, start, end):
    query = urlencode([('lang','en'), *filters, ('sinceTimePeriod',start), ('untilTimePeriod',end)])
    with urlopen(f'{EUROSTAT}{dataset}?{query}', timeout=10) as response:
        require(response.geturl().startswith(EUROSTAT), 'Eurostat', 'unexpected redirect')
        payload = response.read(MAX_BYTES + 1)
    require(len(payload) <= MAX_BYTES, 'Eurostat', 'response exceeds size cap')
    return json.loads(payload, parse_float=Decimal)


def guard_existing_observations(series, incoming):
    for year, current in incoming.items():
        previous = series['observations'].get(year)
        require(current['value'] is not None or not previous or previous['value'] is None,
                series['id'], f'the source omitted existing value {year}; review required')
        require(not previous or previous['status'] in {'documented', 'estimated', 'unknown'},
                series['id'], f'observation {year} was curated; review required')
        if previous and (previous.get('value') is None and current.get('value') is None or
                         previous.get('value') is not None and current.get('value') is not None and
                         Decimal(str(previous['value'])) == Decimal(str(current['value']))) and previous.get('status') == current.get('status') and previous.get('flag') == current.get('flag'):
            incoming[year] = previous  # Retain exact locators and reviewed metadata on unchanged rows.


def refresh(profile_id, series_id=None, csv_path=None, dry_run=False, fetch=fetch_eurostat):
    require(ID.fullmatch(profile_id), 'profile', 'invalid ID')
    require(series_id is None or ID.fullmatch(series_id), 'series', 'invalid ID')
    catalog = read('data/index.json')['models']
    bundle = compile_impact(catalog)
    profile = next((p for p in bundle['industries'] + bundle['economies'] if p['id'] == profile_id), None)
    require(profile is not None, 'profile', f'unknown profile {profile_id}')
    items = [bundle['series'][key] for key in profile['series_ids'] if series_id in (None, key)]
    if not csv_path:
        items = [series for series in items if series.get('import', {}).get('provider') == 'eurostat']
    require(0 < len(items) <= MAX_QUERIES, profile_id, 'no approved series or query cap exceeded')
    require(not csv_path or series_id is not None, profile_id, 'CSV import requires one named series')
    start, end = profile['from'], profile['to']
    pending = {}
    for series in items:
        if csv_path:
            with Path(csv_path).open(encoding='utf-8-sig', newline='') as file:
                incoming = decode_csv(file, start, end, exact=True)
        else:
            spec = series['import']
            filters = tuple(sorted(spec['filters'].items()))
            payload = fetch(spec['dataset'], filters, start, end)
            incoming = decode_eurostat(payload, spec['filters'], start, end, spec['factor'], exact=True)
        guard_existing_observations(series, incoming)
        updated = {**series['observations'], **incoming}
        if updated != series['observations']:
            pending[series['id']] = {**series, 'observations': updated}

    if pending and not dry_run:
        atlas = foundation()
        candidates = []
        for series in pending.values():
            key = series['id']
            previous = bundle['series'][key]['observations']
            for year, row in series['observations'].items():
                if row is previous.get(year):
                    continue
                oid = f'obs:{key}:{year}'
                if row['value'] is None and year not in previous:
                    continue
                existing = atlas.observations.get(oid)
                candidates.append({
                    'id': oid, 'previous_revision_id': existing['revisions'][-1]['id'] if existing else None,
                    'series_id': key, 'year': int(year), 'value_decimal': decimal_text(row['value']) if row['value'] is not None else None,
                    'metric_id': atlas.aliases['metric:impact'][series['metric']],
                    'geography': series['geography'], 'scope': series['definition'],
                    'original_unit': series['unit'], 'price_basis': series['price_basis'],
                    'locator': f'{series["locator"]} · {year}', 'source_id': atlas.aliases['source:economic-impact'][series['source_id']],
                    'status': row['status'], 'review_status': 'pending',
                    **{flag: row[flag] for flag in ('flag','assumptions','range_note') if flag in row},
                })
        if candidates:
            identifier = stable_id('proposal', candidates).split(':')[1]
            write(ROOT / 'research/statistics-proposals' / f'{profile_id}-{identifier}.json',
                  {'schema_version': 7, 'profile_id': profile_id, 'review_required': True,
                   'extraction': 'reviewed_csv' if csv_path else 'eurostat',
                   'observations': candidates})
    print(f'{profile_id}: {len(items)} Reihen geprüft, {len(pending)} Änderungen' + (' (Testlauf)' if dry_run else ''))
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', required=True)
    parser.add_argument('--series')
    parser.add_argument('--csv', type=Path, help='Reviewed UTF-8 year,value[,flag] export in the target unit')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    refresh(args.profile, args.series, args.csv, args.dry_run)


if __name__ == '__main__':
    main()

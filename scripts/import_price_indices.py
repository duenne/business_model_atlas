#!/usr/bin/env python3
"""Verify the reference register or stage an exact CSV extract for review."""
import argparse
import csv
from datetime import date
from decimal import Decimal
import hashlib
from pathlib import Path

from foundation import DECIMAL, ROOT, foundation, write
from normalize_values import reference_data


def stage(series_id, path, edition, retrieved_at):
    atlas = foundation().validate()
    series, _ = reference_data(atlas)
    form = series[series_id]
    content = path.read_bytes()
    with path.open(encoding='utf-8-sig', newline='') as source:
        rows = csv.DictReader(source)
        if rows.fieldnames != ['year', 'value_decimal', 'locator']:
            raise ValueError('Expected year,value_decimal,locator')
        values = {}
        for row in rows:
            year = int(row['year'])
            value = row['value_decimal']
            if (not 1800 <= year <= 2100 or year in values or not DECIMAL.fullmatch(value) or Decimal(value) <= 0
                    or not row['locator'] or not row['locator'].strip()):
                raise ValueError(f'Invalid reference row for {year}')
            values[year] = {'year': year, 'value_decimal': value, 'locator': row['locator'], 'quality': 'pending'}
    if not values:
        raise ValueError('No values in CSV extract')
    fingerprint = hashlib.sha256(content).hexdigest()
    series_key = series_id.split(':')[1]
    proposal_id = f'{series_key}-{fingerprint[:16]}'
    return ROOT/'research/reference-proposals'/f'{proposal_id}.json', {
        'schema_version': 7, 'review_required': True, 'review_status': 'pending',
        'previous_series_id': series_id, 'release': {'edition': edition, 'retrieved_at': date.fromisoformat(retrieved_at).isoformat(),
                                                    'source_id': atlas.releases[form['release_id']]['source_id'],
                                                    'content_hash': f'sha256:{fingerprint}'},
        'values': [values[year] for year in sorted(values)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--series')
    parser.add_argument('--csv', type=Path)
    parser.add_argument('--edition')
    parser.add_argument('--retrieved')
    args = parser.parse_args()
    if args.csv:
        if not (args.series and args.edition and args.retrieved):
            parser.error('--csv requires --series, --edition and --retrieved')
        path, proposal = stage(args.series,args.csv,args.edition,args.retrieved)
        write(path,proposal)
        print(f'REFERENCE PROPOSAL: {path}')
    else:
        series, values = reference_data(foundation().validate())
        print(f'PASS: {len(series)} reference series and {len(values)} exact factors verified')


if __name__ == '__main__':
    main()

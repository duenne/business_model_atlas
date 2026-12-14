"""Generate the v6-compatible public data contracts from the relational JSON."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from build_database import compile_public
from foundation import ROOT, current, foundation, read, write
from normalize_values import METHODS, available, reference_data
from validate import validate_all

ASSETS = ('index.html', 'app.js', 'impact.js', 'unit.js', 'evolution.js', 'normalization.js',
          'style.css', 'impact.css', 'evolution.css', '.nojekyll')


def annotations(atlas, observation_id, refs, factors):
    if not observation_id:
        return None
    row = atlas.observations[observation_id]
    revision = current(row)
    methods = []
    for outcome in available(atlas, row, revision, refs, int(os.getenv('ATLAS_TARGET_YEAR', '2025'))):
        method = outcome['method_id'].split(':')[1]
        citations = []
        if outcome['reference_series_id']:
            release = atlas.releases[refs[outcome['reference_series_id']]['release_id']]
            source = atlas.sources[release['source_id']]
            citations = [{'label': source['title'], 'url': release['url'], 'edition': release['edition'],
                          'locator': factors[key]['locator']} for key in dict.fromkeys(outcome['reference_ids'])]
        unit = atlas.register['units'][outcome['unit_id']]
        currency = (outcome['target_currency_id'] or '').removeprefix('cur:')
        scale = {'1000000': 'Mio. ', '1000000000': 'Mrd. '}.get(unit['scale'], '')
        unit_label = scale + currency + (f'/{unit["denominator"]}' if unit['denominator'] else '')
        if method == 'official_volume':
            unit_label = ''
        methods.append({'method': method, 'label': METHODS[method][0], 'value': outcome['value_decimal'],
                        'targetYear': outcome['target_year'], 'unit': unit_label,
                        'precision': outcome['precision'], 'status': outcome['status'], 'reason': outcome['reason'],
                        'uncertainty': outcome['uncertainty'], 'sources': citations,
                        'range': [outcome['range_low'], outcome['range_high']] if outcome['range_low'] is not None else None})
    return {'id': observation_id, 'revision': revision['id'], 'basis': revision['price_basis'],
            'review': revision['review_status'], 'status': revision['status'], 'legacyStatus': revision['legacy_status'],
            'methods': methods}


def data_for_web():
    atlas = foundation().validate()
    models = validate_all()
    index, decades = read('data/index.json'), read('data/decades.json')
    impact, evolution = compile_public()
    refs, factors = reference_data(atlas)
    aliases = atlas.aliases
    documents = {}
    for original in models:
        model = deepcopy(original)
        mid = model['id']
        for section, rows in [('highlights', model['highlights']), *((k, v['metrics']) for k, v in model['blocks'].items())]:
            for i, row in enumerate(rows):
                oid = aliases['observation:v6-model-views'].get(f'{mid}/{section}/{i}')
                if oid:
                    row['foundation'] = annotations(atlas, oid, refs, factors)
        documents[f'data/models/{mid}.json'] = model
        documents[f'data/evidence/{mid}.json'] = read(f'data/evidence/{mid}.json')
    for series in impact['series'].values():
        for year, row in series['observations'].items():
            oid = aliases['observation:v6-impact'].get(f'{series["id"]}:{year}')
            fallback = f'obs:{series["id"]}:{year}'
            if oid or fallback in atlas.observations:
                row['foundation'] = annotations(atlas, oid or fallback, refs, factors)
    for key, row in evolution['evidence'].items():
        oid = (aliases['observation:v6-impact'].get(key.removeprefix('impact/')) if key.startswith('impact/')
               else aliases['observation:v6-evolution'].get(key))
        if oid:
            row['foundation'] = annotations(atlas, oid, refs, factors)
    source_index = {}
    for model in models:
        for source in model['sources']:
            row = source_index.setdefault(source['url'], {**{k: source[k] for k in ('url','title','type')}, 'models': []})
            row['models'].append({'model_id':model['id'],'source_id':source['id']})
    for domain, library in [('economic',impact['sources']),('evolution',evolution['sources'])]:
        for source in library.values():
            if domain == 'evolution' and source['id'] in impact['sources']:
                continue
            row = source_index.setdefault(source['url'], {**{k: source[k] for k in ('url','title','type')}, 'models': []})
            row.setdefault(f'{domain}_source_ids', []).append(source['id'])
    for release in atlas.releases.values():
        if ':reference:' not in release['id']:
            continue
        source = atlas.sources[release['source_id']]
        row = source_index.setdefault(source['url'], {**{k: source[k] for k in ('url','title','type')}, 'models': []})
        row.setdefault('reference_release_ids', []).append(release['id'])
    documents.update({'data/impact.json':impact, 'data/evolution.json':evolution,
                      'data/sources/source-registry.json':list(source_index.values())})
    return index, decades, documents


def manifest(index, decades, docs):
    commit = os.getenv('GITHUB_SHA')
    if not commit:
        result = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=False)
        commit = result.stdout.strip() if result.returncode == 0 else None
    epoch = os.getenv('SOURCE_DATE_EPOCH')
    created = datetime.fromtimestamp(int(epoch), timezone.utc) if epoch else datetime.now(timezone.utc)
    fingerprint = hashlib.sha256()
    fingerprint.update((commit or "").encode())
    for name in sorted(ASSETS):
        fingerprint.update((ROOT / name).read_bytes())
    for name, value in sorted({'data/index.json':index, 'data/decades.json':decades, **docs}.items()):
        fingerprint.update(name.encode())
        fingerprint.update(json.dumps(value, sort_keys=True, ensure_ascii=False).encode())
    return {'version':'7.0.0', 'schema_version':7, 'commit_sha':commit,
            'generated_at':created.isoformat(timespec='seconds'), 'build_id':fingerprint.hexdigest()[:16]}


def export(output=ROOT/'dist'):
    index, decades, docs = data_for_web()
    build = manifest(index, decades, docs)
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    for name in ASSETS:
        if name != 'index.html':
            shutil.copyfile(ROOT / name, output / name)
    token = build['build_id']
    template = (ROOT / 'index.html').read_text(encoding='utf-8')
    for name in ASSETS:
        if name.endswith(('.js','.css')):
            template = template.replace(f'"{name}"', f'"{name}?v={token}"')
    (output / 'index.html').write_text(template, encoding='utf-8')
    for name, payload in {'data/index.json':index, 'data/decades.json':decades, **docs, 'data/manifest.json':build}.items():
        write(output / name, payload)
    print(f'BUILD: {output} | v{build["version"]} | {len(index["models"])} models | {build["build_id"]}')
    return build


if __name__ == '__main__':
    export()

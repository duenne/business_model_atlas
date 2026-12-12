#!/usr/bin/env python3
"""Create an atomic, reproducible SQLite release from the canonical JSON."""
import argparse
from copy import deepcopy
from decimal import Decimal, localcontext
import json
from pathlib import Path
import sqlite3
import tempfile

from evolution_data import compile_evolution
from foundation import ROOT, current, decimal_text, foundation, read, stable_id
from impact_data import compile_impact
from normalize_values import METHODS, available, reference_data


def compact(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def insert(db, table, columns, rows):
    fields = columns.split()
    sql = f'INSERT INTO {table} ({",".join(fields)}) VALUES ({",".join("?" for _ in fields)})'
    db.executemany(sql, rows)


def visible_links(atlas, identifier):
    return atlas.aliases.get('evidence:v6-evolution', {}).get(identifier)


def add_evidence_links(db, table, field, key, evidence):
    insert(db, table, f'{field} evidence_id', ((key, eid) for eid in sorted(set(evidence))))


def compile_public(root=ROOT):
    models = read('data/index.json', root)['models']
    impact = compile_impact(models, root)
    return impact, compile_evolution(models, impact, root)


def register_period(reg, first, last=None):
    end = (last if last is not None else first) + 1
    key = f'period:{first}' if end == first + 1 else f'period:{first}:{end}'
    reg['periods'].setdefault(key, {'start': first, 'end_exclusive': end, 'granularity': 'year'})
    return key


def register_area(reg, label):
    key = {'Deutschland': 'geo:de-modern', 'Deutsches Kaiserreich': 'geo:de-reich',
           'Deutsches Reich': 'geo:de-reich', 'Bundesrepublik Deutschland (vor 1990)': 'geo:de-west'}.get(label)
    key = key or stable_id('geo', label)
    reg['geographies'].setdefault(key, {'label': label})
    return key


def register_dimensions(atlas, reg, impact, evolution, models):
    for subject in list(reg['subjects']):
        if reg['subjects'][subject]['kind'] != 'model':
            continue
        model = models[subject.removeprefix('sub:model:')]
        area = model['region']
        register_area(reg, area)
        register_period(reg, model['from'], model['to'])
        if evolution['members'].get(model['id'], {}).get('kind') == 'case':
            key = stable_id('sub:organization', model['company'])
            reg['subjects'][key] = {'kind': 'organization', 'label': model['company']}
    for profile in impact['economies'] + impact['industries'] + list(evolution['orientation'].values()):
        register_area(reg, profile['geography'])
        register_period(reg, profile['from'], profile['to'])
        for record in profile.get('qualitative', []):
            register_period(reg, record['from'], record['to'])
    for member in evolution['members'].values():
        for record in member.get('lifecycle', []):
            register_period(reg, record['from'], record['to'])
            register_area(reg, record['geography'])
    for edge in evolution['transitions']:
        register_period(reg, edge['from'], edge['to'])
        register_area(reg, edge['geography'])


def catalog_tables(db, reg, atlas):
    for table, entry, name, columns in (
        ('geographies', 'geographies', 'id label', 'label'),
        ('periods', 'periods', 'id start_year end_year_exclusive granularity', 'start end_exclusive granularity'),
        ('industry_classifications', 'classifications', 'id label system version code', 'label system version code'),
        ('units', 'units', 'id label dimension scale_decimal denominator', 'label dimension scale denominator'),
        ('currencies', 'currencies', 'id label iso_code area valid_from valid_to', 'label iso area valid_from valid_to'),
        ('subjects', 'subjects', 'id kind label', 'kind label'),
    ):
        insert(db, table, name, ((key, *(row.get(field) for field in columns.split())) for key, row in sorted(reg[entry].items())))
    insert(db, 'scopes', 'id basis definition measurement_kind product classification_id details_json',
           ((key, row.get('basis'), row['definition'], row.get('kind'), row.get('product'), row.get('classification_id'), compact(row))
            for key, row in sorted(reg['scopes'].items())))
    insert(db, 'metrics', 'id label definition dimension measurement_kind aggregation_rule normalization_policy comparison_requirements_json definition_version',
           ((key, row['label_de'], row['definition'], row['dimension'], row['measurement_kind'], row['aggregation_rule'],
             row['normalization_policy'], compact(row['comparison_requirements']), row['definition_version'])
            for key, row in sorted(reg['metrics'].items())))
    insert(db, 'metric_units', 'metric_id unit_id', ((k, u) for k, row in sorted(reg['metrics'].items())
                                                  for u in sorted(row['allowed_units'])))
    insert(db, 'sources', 'id title publisher type url', ((r['id'],r['title'],r['publisher'],r['type'],r['url'])
                                                        for r in sorted(atlas.sources.values(), key=lambda r:r['id'])))
    insert(db, 'source_releases', 'id source_id edition published_at retrieved_at url license content_hash',
           ((r['id'],r['source_id'],r['edition'],r['published_at'],r['retrieved_at'],r['url'],r['license'],r.get('content_hash'))
            for r in sorted(atlas.releases.values(), key=lambda r:r['id'])))
    insert(db, 'evidence', 'id release_id locator claim status review_status original_json',
           ((r['id'],r['release_id'],r['locator'],r['claim'],r['status'],r['review_status'],compact(r['original']))
            for r in sorted(atlas.evidence.values(), key=lambda r:r['id'])))


def calculation_exact(domain, calculation_type, values, spec):
    with localcontext() as context:
        context.prec = 50
        if domain == 'orientation':
            if calculation_type == 'net-exports':
                return values[0] - values[1]
            denominator = values[1]
            if calculation_type == 'imported-intermediate-share':
                denominator -= values[2]
            elif calculation_type == 'import-penetration':
                denominator += values[0] - values[2]
            return (values[0] / denominator) * (1 if calculation_type == 'workers-per-establishment' else 100)
        if spec.get('mode') == 'employment_multiplier':
            return (values[0] + values[1]) / values[0]
        return sum(values[:-1], Decimal(0)) * spec.get('scale', 1) / values[-1]


def derived_observations(atlas, reg, impact, evolution):
    records, aliases = {}, {}
    impacts = atlas.aliases['observation:v6-impact']
    orientation = atlas.aliases['observation:v6-evolution']

    def build(domain, legacy, by_subject, year, old_metric, result, refs, spec=None):
        metric_id = atlas.aliases[f'metric:{domain}'][old_metric]
        if result['value'] is None:
            sample = None
        else:
            sample = atlas.observations[refs[0]]
        scope = {'definition': (spec or {}).get('formula') or result.get('definition') or reg['metrics'][metric_id]['definition'],
                 'basis': reg['scopes'][sample['scope_id']]['basis'] if sample else 'unavailable',
                 'kind': 'annual_rate'}
        scope_id = stable_id('scope', scope)
        reg['scopes'].setdefault(scope_id, scope)
        metric = reg['metrics'][metric_id]
        legacy_unit = metric['legacy'][domain]['unit']
        unit_id = next((uid for uid in metric['allowed_units'] if reg['units'][uid]['label'] == legacy_unit), None)
        if unit_id is None:
            # Monetary derived series share units by denomination and scale; scope carries their price basis.
            unit_id = metric['allowed_units'][0]
        if reg['units'][unit_id]['dimension'] == 'money':
            source_rev = current(sample) if sample else None
            currency = source_rev['currency_id'] if source_rev else None
            price = source_rev['price_basis'] if source_rev else 'unspecified'
        else:
            currency, price = None, 'none'
        exact = None
        if sample:
            exact = decimal_text(calculation_exact(domain, old_metric, [
                Decimal(current(atlas.observations[oid])['value_decimal']) for oid in refs], spec))
        identifier = f'obs:derived:{domain}:{legacy}'
        revision = dict(id=f'{identifier}:r1', revision_no=1, value_decimal=exact, unit_id=unit_id,
                        currency_id=currency, price_basis=price, reference_year=None, status=result.get('status') or 'unknown',
                        legacy_status=None, range_low=None, range_high=None, method_note=result.get('reason') or scope['definition'],
                        review_status='pending', recorded_at=None, superseded_at=None, evidence_ids=[],
                        input_revision_ids=[current(atlas.observations[oid])['id'] for oid in refs])
        records[identifier] = dict(id=identifier, subject_id=by_subject, metric_id=metric_id,
                                   period_id=register_period(reg, year), geography_id=(sample['geography_id'] if sample
                                          else register_area(reg, result.get('geography','Deutschland'))),
                                   scope_id=scope_id, migration_note=None, revisions=[revision])
        aliases[legacy] = identifier

    for level in ('industries', 'economies'):
        for profile in impact[level]:
            for year, values in profile['derived'].items():
                for metric, result in values.items():
                    spec = impact['metrics'][metric]['derived']
                    build('impact', f'{profile["id"]}:{metric}:{year}',
                          f'sub:{"industry" if level == "industries" else "economy"}:{profile["id"]}',
                          int(year), metric, {**result, 'geography': profile['geography']},
                          [impacts[ref] for ref in result.get('evidence_ids', [])], spec)
    for profile in evolution['orientation'].values():
        for row in profile['calculations']:
            refs = row['evidence_ids']
            first = (impacts[refs[0].removeprefix('impact/')] if refs[0].startswith('impact/') else orientation[refs[0]])
            year = reg['periods'][atlas.observations[first]['period_id']]['start']
            metric = row['metric']
            build('orientation', f'{profile["id"]}:{metric}:{year}', f'sub:{profile["target_type"]}:{profile["target_id"]}',
                  year, metric, profile['annual'][year][metric],
                  [impacts[ref.removeprefix('impact/')] if ref.startswith('impact/') else orientation[ref] for ref in refs])
    return records, aliases


def store_observations(db, observations):
    insert(db, 'observations', 'id subject_id metric_id period_id geography_id scope_id migration_note',
           ((r['id'], r['subject_id'], r['metric_id'], r['period_id'], r['geography_id'], r['scope_id'], r.get('migration_note'))
            for _, r in sorted(observations.items())))
    fields = ('id revision_no value_decimal unit_id currency_id price_basis reference_year status legacy_status range_low range_high '
              'method_note review_status recorded_at superseded_at')
    revisions = [(key, rev) for key, row in sorted(observations.items()) for rev in row['revisions']]
    insert(db, 'observation_revisions', 'observation_id ' + fields,
           ((key, *(rev[field] for field in fields.split())) for key, rev in revisions))
    insert(db, 'observation_evidence', 'revision_id evidence_id role',
           ((rev['id'], eid, 'context' if ':method:' in eid else 'supports') for _, rev in revisions for eid in sorted(set(rev['evidence_ids']))))
    insert(db, 'derivation_inputs', 'output_revision_id input_revision_id input_position',
           ((rev['id'], input_id, index) for _, rev in revisions for index, input_id in enumerate(rev['input_revision_ids'])))


def profile_tables(db, reg, atlas, models, impact, evolution, derived):
    insert(db, 'organizations', 'subject_id name', ((key, sub['label']) for key, sub in sorted(reg['subjects'].items())
                                                    if sub['kind'] == 'organization'))
    insert(db, 'markets', 'subject_id definition', ((key, sub['label']) for key, sub in sorted(reg['subjects'].items())
                                                 if sub['kind'] == 'market'))
    for level in ('economy', 'industry'):
        for profile in impact['economies' if level == 'economy' else 'industries']:
            pid = f'sub:{level}:{profile["id"]}'
            values = (pid, register_area(reg, profile['geography']), register_period(reg, profile['from'], profile['to']),
                      stable_id('class', profile['classification']))
            columns = 'subject_id geography_id period_id classification_id'
            if level == 'industry':
                columns += ' economy_id'
                values += (f'sub:economy:{profile["economy_id"]}',)
            insert(db, f'{level}_profiles', columns, [values])
    for mid, model in sorted(models.items()):
        subject = f'sub:model:{mid}'
        kind = evolution['members'].get(mid, {}).get('kind')
        org = stable_id('sub:organization', model['company']) if kind == 'case' else None
        insert(db, 'business_model_versions', 'subject_id legacy_id organization_id kind period_id geography_id reference_year description',
               [(subject, mid, org, kind, register_period(reg, model['from'],model['to']),
                 register_area(reg,model['region']), model['reference_year'], model['scope'])])
        for block, row in model['blocks'].items():
            bid = f'bmc:{mid}:{block}'
            insert(db, 'bmc_blocks', 'id model_id block_type summary_json detail status',
                   [(bid, subject, block, compact(row['summary']), row['detail'], row['status'])])
            add_evidence_links(db, 'bmc_evidence', 'block_id', bid,
                               (atlas.aliases[f'evidence:{mid}'][eid] for eid in row.get('evidence_ids', [])))
        if 'unit_economics' in model:
            spec = model['unit_economics']
            insert(db, 'unit_economics_specs', 'model_id unit currency_label period_label description formulas_json extra_json',
                   [(subject, spec['unit'], spec['currency'], spec['period'], spec['description'], compact(spec['formulas']), compact(spec.get('extra', [])))])
            for row in spec['inputs']:
                rkey = f'{mid}/{row["id"]}'
                oid = atlas.aliases['observation:v6-unit-inputs'].get(rkey)
                insert(db, 'unit_economics_inputs', 'id model_id observation_id label unit status scenario_value_decimal note',
                       [(f'ue:{mid}:{row["id"]}', subject, oid, row['label'], row['unit'], row['status'],
                         decimal_text(row['value']) if not oid and row['value'] is not None else None, row.get('note'))])
    links = set()
    for profile in impact['industries']:
        for link in profile['model_links']:
            links.add((link['id'], profile['id'], link['relationship'], link['note']))
    for family in evolution['families'].values():
        fid = f'fam:{family["id"]}'
        insert(db, 'business_model_families', 'id title description', [(fid,family['title'],family['description'])])
        for member in family['members']:
            mid = member['model_id']
            subject = f'sub:model:{mid}'
            insert(db, 'family_members', 'family_id model_id research_stage', [(fid,subject,member['research_stage'])])
            for link in member.get('impact_links', []):
                if not any(model == mid and industry == link['id'] for model, industry, *_ in links):
                    links.add((mid, link['id'], 'context', link['note']))
            for record in member.get('lifecycle', []):
                aid = stable_id('lifecycle', [mid,record['from'],record['to'],record['geography']])
                insert(db, 'lifecycle_assessments', 'id model_id period_id geography_id status reason',
                       [(aid,subject,register_period(reg, record['from'],record['to']),register_area(reg,record['geography']),
                         record['status'],record['reason'])])
                add_evidence_links(db,'lifecycle_evidence','assessment_id',aid,
                                   (visible_links(atlas,eid) for eid in record['evidence_ids']))
    insert(db, 'model_industry_links', 'id model_id industry_id relationship note',
           ((f'link:{mid}:{industry}:{relationship}',f'sub:model:{mid}',f'sub:industry:{industry}',relationship,note)
            for mid,industry,relationship,note in sorted(links)))
    for edge in evolution['transitions']:
        identifier = stable_id('transition',[edge[k] for k in ('source','target','relation','from','to','geography')])
        insert(db, 'transitions','id source_model_id target_model_id relationship period_id geography_id status drivers_json note',
               [(identifier,f'sub:model:{edge["source"]}',f'sub:model:{edge["target"]}',edge['relation'],
                 register_period(reg,edge['from'],edge['to']),register_area(reg,edge['geography']),edge['status'],compact(edge['drivers']),edge['note'])])
        add_evidence_links(db, 'transition_evidence','transition_id', identifier,
                           (visible_links(atlas,eid) for eid in edge.get('evidence_ids',[])))
    profile_links = {(row['subject_id'], oid, 'primary') for oid, row in {**atlas.observations, **derived}.items()}
    for key, oid in atlas.aliases['observation:v6-model-views'].items():
        mid, block, _ = key.split('/')
        profile_links.add((f'sub:model:{mid}', oid, block))
    for profile in evolution['orientation'].values():
        oid = f'orientation:{profile["id"]}'
        subject = f'sub:{profile["target_type"]}:{profile["target_id"]}'
        insert(db, 'orientation_profiles', 'id subject_id definition period_id geography_id',
               [(oid,subject,profile['definition'],register_period(reg,profile['from'],profile['to']),register_area(reg,profile['geography']))])
        for ref in profile['observations']:
            profile_links.add((subject, atlas.aliases['observation:v6-evolution'][ref], 'orientation'))
        for metadata in profile['qualitative']:
            aid = stable_id('qualitative',[oid,metadata['metric'],metadata['from'],metadata['to'],metadata['text']])
            insert(db,'orientation_assessments','id profile_id metric_id period_id status text category',
                   [(aid,oid,atlas.aliases['metric:orientation'][metadata['metric']],
                     register_period(reg,metadata['from'],metadata['to']),metadata['status'],metadata['text'],metadata.get('category'))])
            add_evidence_links(db,'orientation_evidence','assessment_id',aid,
                               (visible_links(atlas,eid) for eid in metadata['evidence_ids']))
    insert(db, 'profile_observation_links', 'profile_subject_id observation_id role', sorted(profile_links))


def normalization_tables(db, atlas, refs):
    insert(db, 'methods', 'id label version formula', ((f'method:{key}:1', name, 1, definition) for key,(name,definition) in sorted(METHODS.items())))
    insert(db, 'reference_series', 'id method_id geography_id release_id source_currency_id target_currency_id index_base_year target_year frequency direction definition coverage_json uncertainty',
           ((s['id'],f'method:{s["method"]}:1',s['geography_id'],s['release_id'],s['source_currency_id'],s['target_currency_id'],
             s['index_base_year'],s['target_year'],s['frequency'],s['direction'],s['definition'],compact(s['geography_coverage']),s['uncertainty'])
            for s in sorted(refs.values(), key=lambda s:s['id'])))
    insert(db, 'reference_values','id series_id year value_decimal locator quality',
           ((v['id'],s['id'],v['year'],v['value_decimal'],v['locator'],v['quality'])
            for s in sorted(refs.values(),key=lambda s:s['id']) for v in sorted(s['values'],key=lambda v:v['id'])))
    results = [result for row in sorted(atlas.observations.values(),key=lambda row:row['id']) for revision in row['revisions']
               for result in available(atlas,row,revision,refs)]
    fields = ('id input_revision_id method_id reference_series_id target_currency_id target_year target_geography_id unit_id '
              'value_decimal range_low range_high status input_status precision uncertainty reason')
    insert(db,'normalizations',fields,((*(r[key] for key in fields.split()),) for r in results))
    insert(db,'normalization_inputs','normalization_id reference_value_id input_position',
           ((r['id'],ref,i) for r in results for i,ref in enumerate(r['reference_ids'])))


def build_database(output, atlas=None, public=None):
    atlas = (atlas or foundation()).validate()
    impact, evolution = public or compile_public(atlas.root)
    refs, _ = reference_data(atlas)
    models = {entry['id']: read(entry['path'], atlas.root) for entry in read('data/index.json', atlas.root)['models']}
    reg = deepcopy(atlas.register)
    register_dimensions(atlas, reg, impact, evolution, models)
    derived, aliases = derived_observations(atlas, reg, impact, evolution)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.atlas-db-', dir=output.parent) as temp:
        target = Path(temp) / 'atlas.sqlite'
        db = sqlite3.connect(target)
        try:
            db.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
            with db:
                catalog_tables(db, reg, atlas)
                store_observations(db, {**atlas.observations, **derived})
                profile_tables(db, reg, atlas, models, impact, evolution, derived)
                normalization_tables(db, atlas, refs)
                insert(db,'legacy_id_map','namespace legacy_id target_id',
                       ((ns,k,v) for ns,mapping in sorted({**atlas.aliases,'observation:derived':aliases}.items())
                        for k,v in sorted(mapping.items())))
                if db.execute('PRAGMA foreign_key_check').fetchall():
                    raise ValueError('SQLite foreign-key check failed')
            db.executescript((ROOT/'database/views.sql').read_text(encoding='utf-8'))
            if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise ValueError('SQLite integrity check failed')
        finally:
            db.close()
        target.replace(output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, nargs='?', default=ROOT/'dist'/'atlas.sqlite')
    args = parser.parse_args()
    print(f'SQLITE: {build_database(args.output)}')

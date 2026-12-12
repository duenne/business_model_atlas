"""Validate historical profiles and compile their source-linked public view."""
from collections import defaultdict
from decimal import Decimal

from impact_calculator import divide, finite
from impact_data import ROOT, indexed, nonempty, read, read_collection, require
from validate import valid_url

LIFECYCLE = {'emerging', 'growing', 'mature', 'declining', 'niche', 'discontinued', 'unknown'}
RELATIONS = {'predecessor', 'successor', 'evolves_from', 'competes_with', 'substitutes', 'coexists_with'}
SYMMETRIC = {'competes_with', 'coexists_with'}
DRIVERS = {'technology', 'scale', 'consumer_behavior', 'regulation', 'globalization', 'capital', 'labor_productivity'}
MARKETS = {'local', 'regional', 'national', 'international'}
PRODUCTS = {'goods', 'services', 'mixed', 'intermediates', 'final_products'}
STATUSES = {'documented', 'calculated', 'reconstructed', 'estimated', 'hypothetical', 'unknown'}
USABLE = {'documented', 'calculated', 'reconstructed', 'estimated'}
# Requirements include source dimension, not just value and unit.
FORMULAS = {
    'export-quota': ('exports', 'output'),
    'import-penetration': ('product_imports', 'product_output', 'product_exports'),
    'imported-intermediate-share': ('intermediate_imports', 'output', 'gross_value_added'),
    'domestic-value-share': ('domestic_export_value', 'exports'),
    'foreign-production-share': ('foreign_production', 'world_production'),
    'foreign-owned-output-share': ('foreign_owned_output', 'output'),
    'net-exports': ('product_exports', 'product_imports'),
    'workers-per-establishment': ('workers', 'establishments'),
}


def period(row, context, bounds=(1800, 2100)):
    first, last = row.get('from'), row.get('to')
    require(type(first) is int and type(last) is int and bounds[0] <= first <= last <= bounds[1],
            context, 'invalid or out-of-scope period')
    return first, last


def cited(refs, evidence, context, geography=None, years=None):
    require(isinstance(refs, list) and bool(refs) and all(ref in evidence for ref in refs), context, 'missing evidence')
    if geography is not None:
        require(all(evidence[ref]['geography'] == geography for ref in refs), context, 'evidence geography differs')
    if years is not None:
        require(any(years[0] <= evidence[ref]['year'] <= years[1] for ref in refs), context, 'no evidence within period')


def status_details(row, context):
    status = row.get('status')
    require(status in STATUSES, context, 'invalid observation status')
    if status in {'estimated', 'reconstructed', 'hypothetical'}:
        require(nonempty(row.get('assumptions')), context, 'assumptions are required')
    if status == 'estimated':
        require('range' in row or nonempty(row.get('range_note')), context, 'range or documented gap required')
    if 'range' in row:
        bounds = row['range']
        require(isinstance(bounds, list) and len(bounds) == 2 and all(map(finite, bounds)) and
                finite(row.get('value')) and bounds[0] <= row['value'] <= bounds[1], context, 'invalid range')


def numeric_evidence(row, context):
    status_details(row, context)
    require(row.get('value') is None or finite(row['value']), context, 'invalid number')
    require((row.get('value') is None) == (row['status'] == 'unknown'), context, 'unknown requires null')
    for key in ('measure', 'unit', 'basis', 'product', 'price_basis'):
        require(nonempty(row.get(key)), context, f'missing {key}')
    require(row['product'] in PRODUCTS, context, 'unknown commodity scope')
    if row['status'] == 'calculated':
        require(nonempty(row.get('formula')) and nonempty(row.get('components')), context, 'traceable calculation is required')


def compile_evidence(impact, root):
    sources = indexed(read('data/sources/evolution.json', root)['sources'], 'evolution sources')
    for source in sources.values():
        require(valid_url(source.get('url')) and all(nonempty(source.get(k)) for k in ('title','publisher','type')),
                source['id'], 'invalid source')
    require(not sources.keys() & impact['sources'].keys(), 'evolution sources', 'duplicate ID in the source libraries')
    evidence = {}
    for key, row in indexed(read('data/evidence/evolution/index.json', root)['items'], 'evolution evidence').items():
        require(row.get('source_id') in (sources.keys() | impact['sources'].keys()) and type(row.get('year')) is int and 1800 <= row['year'] <= 2100
                and all(nonempty(row.get(k)) for k in ('locator','geography','definition')),
                key, 'invalid evidence citation')
        if 'value' in row or 'measure' in row:
            numeric_evidence(row, key)
        else:
            require(nonempty(row.get('claim')), key, 'missing qualitative claim')
        evidence[key] = row
    for series in impact['series'].values():
        meta = {k:v for k,v in series.items() if k != 'observations'}
        measure = {'domestic_export_gva':'domestic_export_value'}.get(series['metric'], series['metric'])
        if series['basis'].startswith('de-tiva-'):
            meta['product'] = 'mixed'
        for year, row in series['observations'].items():
            key = f"impact/{series['id']}:{year}"
            evidence[key] = {**meta, **row, 'id':key, 'year':int(year), 'measure':measure}
            if row.get('evidence_ids'):
                evidence[key]['evidence_ids'] = [f"impact/{ref}" for ref in row['evidence_ids']]
    for profile in impact['industries']:
        for year, rows in profile['derived'].items():
            for measure in ('gva_per_worker', 'gva_per_hour', 'capital_intensity'):
                row = rows[measure]
                if row['value'] is None:
                    continue
                key = f"impact-derived/{profile['id']}-{measure.replace('_', '-')}:{year}"
                refs = [f"impact/{ref}" for ref in row['evidence_ids']]
                first = evidence[refs[0]]
                metric = impact['metrics'][measure]
                evidence[key] = {
                    **row, 'id':key, 'year':int(year), 'geography':profile['geography'],
                    'unit':metric['unit'], 'measure':measure, 'basis':first['basis'],
                    'product':'mixed', 'price_basis':first['price_basis'],
                    'definition':metric['derived']['formula'], 'source_id':first['source_id'],
                    'locator':'Berechnung aus den verknüpften Economic Impact Datenzellen',
                    'evidence_ids':refs,
                }
    return {**sources, **impact['sources']}, evidence


def validate_families(families, models, impact_ids, evidence, root):
    members = {}
    for family in families.values():
        key = family['id']
        require(nonempty(family.get('title')) and nonempty(family.get('description'))
                and isinstance(family.get('members'), list) and len(family['members']) >= 2, key, 'incomplete family')
        for member in family['members']:
            mid = member.get('model_id')
            require(mid in models and mid not in members, key, f'invalid or duplicate family member {mid}')
            require(member.get('kind') in {'case','typology'} and member.get('research_stage') in {'anchor','draft'},
                    mid, 'missing model classification')
            window = (models[mid]['from'], models[mid]['to'])
            established = defaultdict(list)
            for record in member.get('lifecycle', []):
                first, last = period(record, mid, window)
                scope = record.get('geography')
                require(record.get('status') in LIFECYCLE and nonempty(scope) and nonempty(record.get('reason')),
                        mid, 'invalid lifecycle scope')
                require(all(last < a or b < first for a,b in established[scope]), mid, 'overlapping statuses in the same scope')
                established[scope].append((first,last))
                cited(record.get('evidence_ids'), evidence, mid, scope, (first,last))
            for link in member.get('impact_links', []):
                require(link.get('id') in impact_ids and nonempty(link.get('note')), mid, 'invalid industry context')
            indicators = member.get('indicators', [])
            if indicators:
                cited(indicators, evidence, mid)
                require(len(set(indicators)) == len(indicators) and all('measure' in evidence[x] and
                        window[0] <= evidence[x]['year'] <= window[1] for x in indicators), mid, 'wrong indicator scope')
            model = read(models[mid]['path'], root)
            members[mid] = {'family_id':key, **member, **{k:model[k] for k in
                ('from','to','reference_year','title','company','region')},
                'canvas': {k:{'summary':block['summary'],'status':block['status']} for k,block in model['blocks'].items()}}
    return members


def validate_transitions(collection, members, evidence):
    transitions = []
    edges, seen = defaultdict(set), set()
    for graph in collection.values():
        for edge in graph['links']:
            a, b, relation = edge.get('source'), edge.get('target'), edge.get('relation')
            require(a in members and b in members and a != b and relation in RELATIONS, graph['id'], 'invalid transition endpoints')
            require(members[a]['family_id'] == members[b]['family_id'] == graph['id'], graph['id'], 'transition crosses families')
            first, last = period(edge, graph['id'])
            require(min(members[a]['from'],members[b]['from']) <= first <= last <= max(members[a]['to'],members[b]['to']),
                    graph['id'], 'transition outside the combined eras')
            if relation in SYMMETRIC:
                require(max(members[a]['from'],members[b]['from']) <= last and first <= min(members[a]['to'],members[b]['to'])
                        and max(members[a]['from'],members[b]['from']) <= min(members[a]['to'],members[b]['to']),
                        graph['id'], 'symmetric relationship needs an overlapping era')
                key = (relation,*sorted((a,b)))
            else:
                earlier, later = (a,b) if relation == 'predecessor' else (b,a)
                require(members[earlier]['from'] <= members[later]['from'], graph['id'], 'transition time direction')
                edges[earlier].add(later)
                key = ('predecessor',earlier,later) if relation in {'predecessor','successor'} else (relation,a,b)
            require(key not in seen and nonempty(edge.get('geography')) and nonempty(edge.get('note')),
                    graph['id'], 'duplicate transition or missing context')
            seen.add(key)
            drivers = edge.get('drivers', [])
            require(bool(drivers) and set(drivers) <= DRIVERS and len(set(drivers)) == len(drivers), graph['id'], 'invalid drivers')
            require(edge.get('status') in {'documented','reconstructed','unknown'}, graph['id'], 'invalid relationship certainty')
            if edge['status'] == 'unknown':
                require(not edge.get('evidence_ids'), graph['id'], 'an open hypothesis has no confirming evidence')
            else:
                cited(edge.get('evidence_ids'), evidence, graph['id'])
            transitions.append(edge)
    visiting, done = set(), set()
    def visit(node):
        require(node not in visiting, node, 'cyclic historical transitions')
        if node in done:
            return
        visiting.add(node)
        for successor in edges[node]:
            visit(successor)
        visiting.remove(node)
        done.add(node)
    for node in members:
        visit(node)
    return transitions


def calculate(metric, components):
    """Use only a common industry/product, reporting year and valuation basis."""
    expected = FORMULAS[metric]
    if len(components) != len(expected) or any(row is None for row in components):
        return None
    if tuple(row.get('measure') for row in components) != expected or any(
        row.get('status') not in USABLE or not finite(row.get('value')) or row['value'] < 0 for row in components
    ):
        return None
    for field in ('year','geography','basis','product','price_basis'):
        if not all(row.get(field) == components[0].get(field) for row in components):
            return None
    if metric != 'workers-per-establishment' and len({row.get('unit') for row in components}) != 1:
        return None
    values = [Decimal(str(r['value'])) for r in components]
    if metric in {'import-penetration','net-exports'} and components[0]['product'] not in {'goods','final_products','services'}:
        return None
    if metric == 'net-exports':
        return float(values[0] - values[1])
    denominator = values[1]
    if metric == 'imported-intermediate-share':
        denominator -= values[2]
    elif metric == 'import-penetration':
        denominator += values[0] - values[2]
    elif metric == 'workers-per-establishment':
        if [r['unit'] for r in components] != ['Personen','Betriebsstätten']:
            return None
        return divide(float(values[0]), float(denominator))
    if values[0] > denominator:
        return None
    return divide(float(values[0]), float(denominator), 100)


def compile_orientation(profiles, models, industry_index, evidence, data_labels):
    by_target = {}
    for profile in profiles.values():
        context = profile['id']
        level, target = profile.get('target_type'), profile.get('target_id')
        require(level in {'model','industry'} and target in (models if level == 'model' else industry_index),
                context, 'unknown orientation target')
        require(f'{level}/{target}' not in by_target, context, 'duplicate orientation profile')
        geography = profile.get('geography')
        require(nonempty(geography) and nonempty(profile.get('definition')), context, 'missing reporting scope')
        if level == 'industry':
            require(geography == industry_index[target]['geography'], context, 'industry geography differs')
        target_record = (models if level == 'model' else industry_index)[target]
        first, last = period(profile, context, (target_record['from'], target_record['to']))
        rows = {}
        for record in profile.get('qualitative', []):
            years = period(record, context, (first,last))
            key = record.get('metric')
            require(key in data_labels and nonempty(record.get('text')) and record.get('status') in
                    {'documented','reconstructed','estimated','hypothetical'}, context, 'invalid qualitative assessment')
            if key == 'market':
                require(record.get('category') in MARKETS, context, 'invalid market scale')
            status_details(record, context)
            cited(record.get('evidence_ids'), evidence, context, geography, years)
        for ref in profile.get('observations', []):
            cited([ref], evidence, context, geography, (first,last))
            row = evidence[ref]
            key = (row['year'], row.get('measure'))
            require(key not in rows and row.get('measure') in data_labels and 'value' in row, context, 'invalid observation field')
            rows[key] = {**row,'evidence_ids':[ref]}
        for definition in profile.get('calculations', []):
            metric = definition.get('metric')
            refs = definition.get('evidence_ids')
            require(metric in FORMULAS and metric in data_labels and nonempty(definition.get('definition')),
                    context, 'invalid calculation')
            cited(refs, evidence, context, geography)
            inputs = [evidence[ref] for ref in refs]
            year = inputs[0]['year']
            require(first <= year <= last and (year,metric) not in rows and
                    tuple(row.get('measure') for row in inputs) == FORMULAS[metric], context, 'incompatible formula references')
            value = calculate(metric, inputs)
            statuses = {row['status'] for row in inputs}
            status = 'unknown' if value is None else 'estimated' if 'estimated' in statuses else (
                'reconstructed' if 'reconstructed' in statuses else 'calculated')
            rows[(year,metric)] = {**{k:inputs[0].get(k) for k in ('year','geography','basis','product','price_basis')},
                'measure':metric,'unit':data_labels[metric]['unit'],'value':value,'status':status,
                'evidence_ids':refs,'definition':definition['definition']}
        observations = defaultdict(dict)
        for (year, metric), row in rows.items():
            observations[year][metric] = row
        by_target[f'{level}/{target}'] = {**profile, 'annual':dict(observations)}
    return by_target


def compile_evolution(model_entries, impact, root=ROOT):
    models = indexed(model_entries, 'model catalog')
    industries = indexed(impact['industries'], 'economic industries')
    sources, evidence = compile_evidence(impact, root)
    families = read_collection('data/families', root)
    members = validate_families(families, models, industries, evidence, root)
    transitions = validate_transitions(read_collection('data/transitions', root), members, evidence)
    labels = read('data/orientation-metrics.json', root)['metrics']
    orientation = compile_orientation(read_collection('data/orientation', root), models, industries, evidence, labels)
    refs = {ref for m in members.values() for ref in m.get('indicators', [])}
    refs.update(ref for m in members.values() for row in m.get('lifecycle', []) for ref in row['evidence_ids'])
    refs.update(ref for edge in transitions for ref in edge.get('evidence_ids', []))
    refs.update(ref for p in orientation.values() for row in p.get('qualitative', []) for ref in row['evidence_ids'])
    refs.update(ref for p in orientation.values() for year in p['annual'].values() for row in year.values()
                for ref in row['evidence_ids'])
    pending = list(refs)
    while pending:
        for ref in evidence[pending.pop()].get('evidence_ids', []):
            if ref not in refs:
                refs.add(ref)
                pending.append(ref)
    return {'families':families,'members':members,'transitions':transitions,'orientation':orientation,
            'orientation_metrics':labels,'sources':sources,'evidence':{key:evidence[key] for key in sorted(refs)}}

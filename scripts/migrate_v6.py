#!/usr/bin/env python3
"""Dry-run or apply the v6 → v7 migration to an untouched v6 input tree."""
import argparse
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

from foundation import Foundation, ROOT, decimal_text, raw, stable_id, write

STATUS = {'reconstruction': 'reconstructed', 'estimate': 'estimated',
          'legacy_unreviewed': 'documented', 'evidence': 'documented', 'scenario': 'hypothetical'}
AGGREGATION = {'annual_flow': 'sum_disjoint_nominal', 'annual_quantity': 'sum_disjoint',
               'annual_average': 'time_weighted_mean', 'annual_rate': 'recompute_from_components',
               'year_end_stock': 'last_matching_period', 'point': 'none'}
METRICS = {
    'employment': 'employment_persons', 'work_hours': 'hours_worked', 'gva': 'gross_value_added',
    'turnover': 'revenue', 'rd': 'rd_expenditure', 'investment': 'gross_fixed_capital_formation',
    'output': 'gross_output', 'exports': 'export_value', 'imports': 'import_value',
    'export-quota': 'export_quota', 'import-penetration': 'import_penetration',
    'imported-intermediate-share': 'imported_intermediate_share',
    'domestic-value-share': 'domestic_export_value_share', 'foreign-production-share': 'foreign_production_share',
}
# The overlap between the impact quotient and the orientation registry is only an alias
# where both definitions explicitly refer to domestic value added in gross exports.
ORIENTATION_MEASURES = {
    **METRICS, 'gross_value_added': 'gross_value_added', 'domestic_export_value': 'domestic_export_gva',
}
CURRENCIES = {
    'DE_MARK_1873': ['Mark im Kaiserreich (Goldparität)', None, 'Deutsches Kaiserreich', '1873', '1914-08'],
    'DE_PAPIERMARK': ['Mark nach Aussetzung der Goldparität', None, 'Deutsches Reich', '1914-08', '1924'],
    'DE_REICHSMARK': ['Reichsmark', None, 'Deutsches Reich und Nachkriegsgebiete', '1924', '1948'],
    'DE_RENTENMARK': ['Rentenmark', None, 'Deutsches Reich und Nachkriegsgebiete', '1923', '1948'],
    'DE_DEUTSCHE_MARK': ['Deutsche Mark', 'DEM', 'Westzonen/Bundesrepublik Deutschland', '1948', '2002'],
    'DE_DDR_MARK': ['Mark der DDR', None, 'DDR', '1968', '1990-07'],
    'EUR': ['Euro', 'EUR', 'Euro-Währungsraum', '1999', None],
    'USD': ['US-Dollar', 'USD', 'USA', None, None],
    'JPY': ['Yen', 'JPY', 'Japan', None, None],
    'GBP': ['Pfund Sterling', 'GBP', 'Vereinigtes Königreich', None, None],
    'ECU': ['European Currency Unit', 'XEU', 'Europäisches Währungssystem', '1979', '1999'],
}
GEOS = {'Deutschland': 'geo:de-modern', 'Deutsches Reich': 'geo:de-reich',
        'Deutsches Kaiserreich': 'geo:de-reich', 'Berlin': 'geo:berlin-empire',
        'Bundesrepublik Deutschland (vor 1990)': 'geo:de-west'}


class Migration:
    def __init__(self, source):
        self.source = source
        self.originals = {str(path.relative_to(source)): raw(path, source, exact=True)
                          for path in sorted((source / 'data').rglob('*.json')) if 'schemas' not in path.relative_to(source).parts}
        self.projections = deepcopy(self.originals)
        self.register = {k: {} for k in ('subjects', 'metrics', 'geographies', 'periods', 'scopes', 'units',
                                        'currencies', 'classifications')}
        self.sources, self.releases, self.evidence = {}, {}, {}
        self.observations = defaultdict(dict)
        self.aliases = defaultdict(dict)
        self.decisions = {}
        for key, (label, iso, area, start, end) in CURRENCIES.items():
            self.register['currencies'][f'cur:{key}'] = {
                'label': label, 'iso': iso, 'area': area, 'valid_from': start, 'valid_to': end}

    def ref(self, table, key, record):
        return self.register[table].setdefault(key, record)

    def period(self, first, last=None):
        if first is None:
            key = 'period:unknown'
            end = None
        else:
            end = (last if last is not None else first) + 1
            key = f'period:{first}' if end == first + 1 else f'period:{first}:{end}'
        self.ref('periods', key, {'start': first, 'end_exclusive': end,
                                 'granularity': 'unknown' if first is None else 'year'})
        return key

    def geography(self, label):
        key = GEOS.get(label) or stable_id('geo', label)
        canonical = {'geo:de-reich': 'Deutsches Reich (historischer Gebietsstand)',
                     'geo:de-modern': 'Bundesrepublik Deutschland, Gebietsstand seit 1990'}
        self.ref('geographies', key, {'label': canonical.get(key, label or 'Nicht zugeordnet')})
        return key

    def metric(self, key, label, unit, kind, definition, policy='original_only'):
        key = f'metric:{key}'
        rule = {'real_gva': 'no_addition_chain_linked', 'real_gdp': 'no_addition_chain_linked',
                'gross_value_added': 'sum_disjoint_nominal'}.get(key.removeprefix('metric:'), AGGREGATION[kind])
        row = self.ref('metrics', key, {
            'label_de': label, 'definition': definition or label, 'dimension': self.register['units'][unit]['dimension'],
            'allowed_units': [], 'measurement_kind': kind, 'aggregation_rule': rule,
            'comparison_requirements': ['metric_id', 'geography_id', 'scope_id', 'unit_id', 'currency_id', 'price_basis'],
            'normalization_policy': policy, 'aliases': [], 'definition_version': 1, 'legacy': {}})
        if unit not in row['allowed_units']:
            row['allowed_units'].append(unit)
        if policy != 'original_only':
            row['normalization_policy'] = policy
        return key

    def unit(self, label):
        match = re.fullmatch(r'(?:(Mio\.|Mrd\.|1000) )?(EUR|USD|DEM|Mark|Reichsmark|GBP|JPY|ECU)(?:/([^ ]+)| (?:per|je) (.+)| \(verkettet, 2020\))?', label)
        scale = {'Mio.': '1000000', 'Mrd.': '1000000000', '1000': '1000'}
        if match:
            currency = {'DEM': 'DE_DEUTSCHE_MARK', 'Mark': None, 'Reichsmark': 'DE_REICHSMARK'}.get(match[2], match[2])
            denominator = match[3] or match[4]
            key = f'unit:money:{scale.get(match[1], "1")}' + (f':per-{denominator}' if denominator else '')
            row = {'label': 'Geld', 'dimension': 'money', 'scale': scale.get(match[1], '1'), 'denominator': denominator}
        else:
            currency = None
            if label == '%':
                dimension = 'percentage'
            elif label == 'Kategorie':
                dimension = 'category'
            else:
                dimension = 'physical'
            key = stable_id('unit', label)
            factor = '1000000' if label.startswith('Mio. ') else '1000' if label.startswith('1000 ') else '1'
            row = {'label': label, 'dimension': dimension, 'scale': factor, 'denominator': None}
        self.ref('units', key, row)
        return key, f'cur:{currency}' if currency else None

    def source_link(self, namespace, legacy, entry):
        # Preserve source editions. The same URL can point at multiple editions.
        key = f'src:{namespace}:{legacy}'
        original = {k: v for k, v in entry.items() if k != 'id'}
        omit = []
        if legacy == 'vw-50s-list-prices':
            # The citations name the same PDF edition/page. Only the publisher field differs.
            key = 'src:vw-beetle-pricelist'
            if 'publisher' not in original:
                omit = ['publisher']
            original['publisher'] = 'Volkswagen'
            self.decisions['source:vw-50s-list-prices'] = 'same PDF, URL, table and title; legacy publisher field preserved'
        release = key.replace('src:', 'rel:', 1) + ':v6'
        self.sources.setdefault(key, {'id': key, 'title': entry['title'], 'url': entry['url'],
                                     'publisher': original.get('publisher'), 'type': entry.get('type'),
                                     'original': original})
        self.releases.setdefault(release, {'id': release, 'source_id': key, 'url': entry['url'],
                                          'edition': None, 'retrieved_at': None, 'published_at': None,
                                          'license': None})
        self.aliases[f'source:{namespace}'][str(legacy)] = key
        return {'$source': [key, entry.get('id'), *omit]}, release

    def register_evidence(self, eid, release, original, locator, claim, status):
        self.evidence[eid] = {'id': eid, 'release_id': release, 'locator': locator,
                              'claim': claim, 'status': STATUS.get(status, status) or 'documented',
                              'review_status': 'pending', 'original': original}

    def subject(self, kind, legacy, label):
        key = f'sub:{kind}:{legacy}'
        self.ref('subjects', key, {'kind': kind, 'label': label})
        self.aliases[f'subject:{kind}'][legacy] = key
        return key

    def observation(self, group, legacy, subject, metric, year, geography, scope, row, unit, currency,
                    basis, evidence, *, note=None, reference_year=None):
        oid = f'obs:{group}:{legacy}'
        sid = stable_id('scope', scope)
        self.ref('scopes', sid, scope)
        rid = f'{oid}:r1'
        revision = {
            'id': rid, 'revision_no': 1, 'value_decimal': (None if row['value'] is None else decimal_text(row['value'])),
            'unit_id': unit, 'currency_id': currency, 'price_basis': basis, 'reference_year': reference_year,
            'status': STATUS.get(row.get('status'), row.get('status')) or 'documented',
            'legacy_status': row.get('status'), 'range_low': None, 'range_high': None,
            'method_note': row.get('assumptions') or row.get('formula') or row.get('note'),
            'review_status': 'pending', 'recorded_at': None, 'superseded_at': None,
            'evidence_ids': list(evidence), 'input_revision_ids': [],
        }
        if 'range' in row:
            revision['range_low'], revision['range_high'] = map(decimal_text, row['range'])
            row['range'] = [{'$bound': [oid, 'range_low']}, {'$bound': [oid, 'range_high']}]
        self.observations[group][oid] = {'id': oid, 'subject_id': subject, 'metric_id': metric,
                                        'period_id': self.period(year), 'geography_id': self.geography(geography),
                                        'scope_id': sid, 'migration_note': note, 'revisions': [revision]}
        self.aliases[f'observation:{group}'][str(legacy)] = oid
        row['value'] = {'$value': oid}
        return oid

    def series_observations(self, releases):
        for path, series in self.projections.items():
            if not path.startswith('data/timeseries/'):
                continue
            key = series['id']
            profile = self.register['subjects']
            subject = next(s for s in profile if s.endswith(':' + series['profile_id']))
            unit, currency = self.unit(series['unit'])
            legacy_metric = series['metric']
            metric_key = METRICS.get(legacy_metric, legacy_metric)
            policy = {'gross_wages': 'consumer_purchasing_power', 'employee_compensation': 'consumer_purchasing_power'}.get(legacy_metric, 'original_only')
            metric = self.metric(metric_key, legacy_metric, unit, series['kind'], series['definition'], policy)
            for year, row in series['observations'].items():
                locator = f'{row.get("locator", series["locator"])} · {year}'
                eid = f'ev:impact:{key}:{year}'
                release = releases[row.get('source_id') or series['source_id']]
                self.register_evidence(eid, release, {}, locator, series['definition'], row['status'])
                scope = {k: series[k] for k in ('basis', 'concept', 'definition', 'kind')}
                scope['classification_id'] = self.classification_for[series['profile_id']]
                basis = {'current': 'nominal', 'historical-current': 'nominal', 'chain-2020': 'official_volume'}.get(series['price_basis'], series['price_basis'])
                oid = self.observation(key, year, subject, metric, int(year), series['geography'], scope,
                                       row, unit, currency, basis, [eid], reference_year=2020 if basis == 'official_volume' else None)
                series['observations'][year] = {'$series_cell': [oid, {k: v for k, v in row.items()
                                                                     if k not in {'value','status'}}]}
                self.aliases['evidence:v6-evolution'][f'impact/{key}:{year}'] = eid
                self.aliases['observation:v6-impact'][f'{key}:{year}'] = oid
                for source in row.get('method_sources', []):
                    context = f'{eid}:method:{source}'
                    self.register_evidence(context, releases[source], {}, locator, 'Methodenquelle', row['status'])
                    self.observations[key][oid]['revisions'][0]['evidence_ids'].append(context)
        for path, series in self.originals.items():
            if path.startswith('data/timeseries/'):
                for year, row in series['observations'].items():
                    rev = self.observations[series['id']][f'obs:{series["id"]}:{year}']['revisions'][0]
                    rev['input_revision_ids'] = [self.aliases['observation:v6-impact'][ref] + ':r1'
                                                 for ref in row.get('evidence_ids', [])]

    def model_observations(self):
        for path, model in self.projections.items():
            if not path.startswith('data/models/'):
                continue
            mid = model['id']
            subject = f'sub:model:{mid}'
            proof = self.projections[f'data/evidence/{mid}.json']
            local_releases = {}
            for i, source in enumerate(model['sources']):
                model['sources'][i], local_releases[source['id']] = self.source_link(mid, source['id'], source)
            index = {}
            for i, evidence in enumerate(proof['items']):
                local = evidence['id']
                eid = f'ev:{mid}:{local}'
                self.register_evidence(eid, local_releases[evidence['source_id']], evidence, evidence['locator'],
                                       evidence['claim'], evidence['status'])
                proof['items'][i] = {'$evidence': eid}
                self.aliases[f'evidence:{mid}'][local] = eid
                if 'metric' not in evidence:
                    continue
                value = evidence['metric']
                signature = tuple(value[k] for k in ('label', 'value', 'unit')) + tuple(
                    evidence[k] for k in ('year', 'scope', 'source_id'))
                unit, currency = self.unit(value['unit'])
                area = None
                note = 'Legacy-Evidenz ohne geprüfte Fundstelle' if evidence['status'] == 'legacy_unreviewed' else None
                definition = {'definition': evidence['scope'], 'basis': evidence['scope'], 'kind': 'point'}
                basis = 'none' if self.register['units'][unit]['dimension'] != 'money' else 'unspecified'
                policy, obs_subject = 'original_only', subject
                if mid == 'kleinbauer-1900' and local == 'e3':
                    currency, area, basis, policy = 'cur:DE_MARK_1873', 'Berlin', 'nominal', 'consumer_purchasing_power'
                    obs_subject = self.subject('market', 'berlin-rye', 'Berliner Roggen-Großhandel')
                    metric_key = 'commodity_wholesale_price'
                elif mid == 'kleinbauer-1900' and local in {'e1', 'e2'}:
                    area = 'Deutsches Reich'
                    metric_key = 'crop_yield' if local == 'e2' else 'share_farms_2_to_5_ha'
                    obs_subject = 'sub:industry:reich-agrar-1900'
                elif mid == 'vw-kaefer-1950-1960' and local == 'beetle-list-price-1954':
                    area, basis, policy = evidence['scope'], 'nominal', 'consumer_purchasing_power'
                    metric_key = 'retail_list_price'
                    definition = {'definition': 'Deutscher Listenpreis Ovali-Käfer 1200 Standard, 30 PS',
                                  'basis': 'vw-kaefer-1200-30ps-standard-de', 'kind': 'point', 'product': 'final_products'}
                else:
                    metric_key = 'scoped_' + stable_id('def', [mid, value['label'], evidence['scope']]).split(':')[1]
                if basis == 'unspecified':
                    note = 'Preisbasis im Altbestand nicht explizit' + (f'. {note}' if note else '')
                metric = self.metric(metric_key, value['label'], unit, 'point', definition['definition'], policy)
                oid = self.observation(mid, local, obs_subject, metric, evidence['year'], area, definition,
                                       {**value, 'status': evidence['status']}, unit, currency, basis, [eid], note=note)
                self.evidence[eid]['original']['metric']['value'] = {'$value': oid}
                index[local] = (oid, signature)
            for area, fields in [('highlights', model['highlights']), *((k, v['metrics']) for k, v in model['blocks'].items())]:
                for pos, entry in enumerate(fields):
                    signature = tuple(entry[k] for k in ('label','value','unit','year','scope','source_id'))
                    direct = index.get(entry.get('evidence_id'))
                    matches = [oid for oid, candidate in index.values() if candidate == signature]
                    alias = f'{mid}/{area}/{pos}'
                    if direct and direct[1] == signature:
                        oid = direct[0]
                    elif len(matches) == 1:
                        oid = matches[0]
                    else:
                        unit, currency = self.unit(entry['unit'])
                        metric = self.metric('scoped_' + stable_id('def', [mid, entry['label'], entry['scope']]).split(':')[1],
                                             entry['label'], unit, 'point', entry['scope'])
                        eid = f'ev:{mid}:display:{area}:{pos}'
                        self.register_evidence(eid, local_releases[entry['source_id']], {}, 'Keine eindeutige Alt-Fundstelle',
                                               entry['label'], 'documented')
                        oid = self.observation(mid, f'{area}:{pos}', subject, metric, entry['year'], None,
                                               {'definition': entry['scope'], 'kind': 'point'}, entry, unit, currency,
                                               'unspecified', [eid], note='Keine eindeutige Zuordnung zur lokalen Evidenz')
                    entry['value'] = {'$value': oid}
                    self.aliases['observation:v6-model-views'][alias] = oid
                    self.decisions[alias] = 'shared citation' if oid in matches else 'retained as independent legacy display'
            for item in model.get('unit_economics', {}).get('inputs', []):
                if item['status'] == 'evidence':
                    oid = index[item['evidence_id']][0]
                    item['value'] = {'$value': oid}
                    self.aliases['observation:v6-unit-inputs'][f'{mid}/{item["id"]}'] = oid
            if model.get('calculation'):
                calc = model['calculation']
                pairs = [('yield_t', 'e2'), ('market_price', 'e3')] if calc['kind'] == 'farm' else [
                    ('numerator', 'e2'), ('denominator', 'e1')]
                for field, local in pairs:
                    calc[field] = {'$value': index[local][0]}

    def evolution_observations(self, releases):
        base = self.projections['data/evidence/evolution/index.json']
        family_target = {}
        for path, family in self.projections.items():
            if path.startswith('data/families/'):
                for member in family['members']:
                    for key in member.get('indicators', []):
                        family_target.setdefault(key, f'sub:model:{member["model_id"]}')
        orientation_target = {}
        for path, profile in self.projections.items():
            if path.startswith('data/orientation/'):
                target = f'sub:{profile["target_type"]}:{profile["target_id"]}'
                for key in profile['observations'] + [eid for calculation in profile['calculations'] for eid in calculation['evidence_ids']]:
                    orientation_target.setdefault(key, target)
        for i, row in enumerate(base['items']):
            key = row['id']
            eid = f'ev:evolution:{key}'
            self.register_evidence(eid, releases[row['source_id']], row, row['locator'], row.get('claim') or row['definition'], row.get('status'))
            base['items'][i] = {'$evidence': eid}
            self.aliases['evidence:v6-evolution'][key] = eid
            if 'value' not in row:
                continue
            if key == 'beetle-list-price-1954':
                oid = 'obs:vw-kaefer-1950-1960:beetle-list-price-1954'
                existing = self.observations['vw-kaefer-1950-1960'][oid]['revisions'][0]
                if existing['value_decimal'] != decimal_text(row['value']):
                    raise ValueError(f'{key}: conflicting source cell')
                existing['evidence_ids'].append(eid)
                row['value'] = {'$value': oid}
                self.aliases['observation:v6-evolution'][key] = oid
                self.decisions[key] = 'same PDF table, cell, territory, year, unit and variant'
                continue
            target = orientation_target.get(key) or family_target.get(key)
            if row.get('measure') in {'product_imports', 'product_exports'}:
                target = self.subject('market', 'de-hs8703', 'Deutscher Endproduktmarkt HS 8703')
            target = target or self.subject('context', row['basis'], row['basis'])
            unit, currency = self.unit(row['unit'])
            measure = 'retail_list_price' if row['measure'] == 'list_price' else ORIENTATION_MEASURES.get(row['measure'], row['measure'])
            policy = 'consumer_purchasing_power' if measure == 'retail_list_price' else 'original_only'
            metric = self.metric(measure, row['measure'], unit, 'point', row['definition'], policy)
            basis = 'nominal' if row['price_basis'] == 'historical-nominal' else row['price_basis']
            scope = {k: row[k] for k in ('basis', 'definition', 'product')}
            if measure == 'retail_list_price':
                scope = {'definition': 'Deutscher Listenpreis Ovali-Käfer 1200 Standard, 30 PS',
                         'basis': 'vw-kaefer-1200-30ps-standard-de', 'kind': 'point', 'product': 'final_products'}
            oid = self.observation('evolution', key, target, metric, row['year'], row['geography'], scope,
                                   row, unit, currency, basis, [eid])
            self.aliases['observation:v6-evolution'][key] = oid

    def evolution_components(self):
        """Preserve exact source components already spelled out in the legacy citations."""
        domain = self.aliases['observation:v6-evolution']
        old = {row['id']: row for row in self.originals['data/evidence/evolution/index.json']['items']}
        for key, candidate in old.items():
            if candidate.get('status') != 'calculated':
                continue
            oid = domain[key]
            parent = self.observations['evolution'][oid]
            revision = parent['revisions'][0]
            text = candidate.get('components')
            values = []
            if candidate.get('formula') == 'D + F':
                tokens = re.fullmatch(r'D=([0-9.]+) \(Flag ohne\); F=([0-9.]+) \(Flag ohne\)', text or '')
                if tokens:
                    values = [('domestic_control', tokens[1], candidate['unit'], candidate['measure']),
                              ('foreign_control', tokens[2], candidate['unit'], candidate['measure'])]
                    result = Decimal(tokens[1]) + Decimal(tokens[2])
            elif candidate['measure'] == 'foreign-production-share':
                tokens = re.match(r'Deutschlandanteil ([0-9.]+) %;', text or '')
                if tokens:
                    values = [('domestic_share', tokens[1], '%', 'domestic_production_share')]
                    result = Decimal(100) - Decimal(tokens[1])
            elif candidate['measure'] == 'workers_per_establishment':
                tokens = re.fullmatch(r'([1-9][0-9.]+) Personen ÷ ([1-9][0-9]*) Einheiten aus derselben Tabellenzeile\.', text or '')
                if tokens:
                    count = tokens[1].replace('.', '')
                    values = [('workers', count, 'Personen', 'monthly_report_workers'),
                              ('reporting_units', tokens[2], 'Erhebungseinheiten', 'monthly_report_establishments')]
                    result = Decimal(count) / Decimal(tokens[2])
            if not values:
                parent['migration_note'] = 'Altberechnung mit Formel; einzelne Quellzellen sind noch nicht erfasst.'
                continue
            if abs(result - Decimal(str(candidate['value']))) > max(Decimal('0.00000000001'), abs(result)*Decimal('0.000000000000001')):
                raise ValueError(f'{key}: legacy amount and extracted components disagree')
            revision['method_note'] = f'{candidate["formula"]} · {text}'
            for component, token, unit_label, measure in values:
                existing = old.get(key.removesuffix('output') + 'foreign-owned-output')
                if component == 'foreign_control' and candidate['measure'] == 'output' and existing:
                    if (Decimal(str(existing['value'])) != Decimal(token) or
                        any(existing[k] != candidate[k] for k in ('geography','source_id','year','basis','unit','price_basis'))):
                        raise ValueError(f'{key}: conflicting foreign-control cell')
                    revision['input_revision_ids'].append(domain[existing['id']] + ':r1')
                    continue
                unit, currency = self.unit(unit_label)
                label = f'{measure} · {component}'
                metric = self.metric(f'{measure}_{component}', label, unit, 'point', candidate['definition'])
                scope = {k: candidate[k] for k in ('basis','definition','product')}
                scope['component'] = component
                eid = f'ev:evolution:{key}'
                component_oid = self.observation('components', f'{key}:{component}', parent['subject_id'],
                                    metric, candidate['year'], candidate['geography'], scope,
                                    {'value': Decimal(token), 'status':'documented'}, unit, currency,
                                    revision['price_basis'], [eid])
                revision['input_revision_ids'].append(component_oid + ':r1')

    def project_decades_and_sources(self):
        for record in self.projections['data/decades.json']['decades']:
            for index, context in enumerate(record['context']):
                key = f'{record["decade"]}:{index}'
                entry = {'title': context['label'], 'url': context['source'], 'type': 'decade context'}
                pointer, release = self.source_link('decade', key, entry)
                context['source'] = {'$source_url': pointer['$source'][0]}
                if 'sectors' not in context:
                    continue
                eid = f'ev:decade:{key}'
                self.register_evidence(eid, release, {}, context['locator'], context['label'], 'documented')
                subject = self.subject('context', f'decade-{key}', context['label'])
                unit, _ = self.unit('%')
                scope = {'definition': context['label'], 'kind': 'point'}
                for i, label in enumerate(('agriculture', 'production', 'services')):
                    metric = self.metric(f'decade_{label}_share', label, unit, 'point', context['label'])
                    row = {'value': context['sectors'][i], 'status': 'documented'}
                    self.observation('decade', f'{key}:{label}', subject, metric, context['year'], context['region'],
                                     scope, row, unit, None, 'none', [eid])
                    context['sectors'][i] = row['value']
        archives = self.projections['data/sources/archives.json']
        for index, archive in enumerate(archives):
            archives[index] = self.source_link('archive', str(index), archive)[0]

    def run(self):
        self.classification_for = {}
        for kind, plural in [('industry', 'industries'), ('economy', 'economies'), ('model', 'models')]:
            for path, profile in self.projections.items():
                if path.startswith(f'data/{plural}/'):
                    self.subject(kind, profile['id'], profile.get('title', profile.get('company')))
                    if kind != 'model':
                        code = stable_id('class', profile['classification'])
                        self.ref('classifications', code, {'label': profile['classification']})
                        self.classification_for[profile['id']] = code
        sources = {}
        for domain in ('economic-impact', 'evolution'):
            registry = self.projections[f'data/sources/{domain}.json']['sources']
            for i, source in enumerate(registry):
                registry[i], sources[source['id']] = self.source_link(domain, source['id'], source)
        self.series_observations(sources)
        self.model_observations()
        self.evolution_observations(sources)
        self.evolution_components()
        self.project_decades_and_sources()
        for domain, aliases in [('impact', METRICS), ('orientation', ORIENTATION_MEASURES)]:
            registry = self.projections[f'data/{domain}-metrics.json']['metrics']
            for key, original in registry.items():
                unit, _ = self.unit(original['unit'])
                target = aliases.get(key, key)
                if domain == 'impact' and key == 'domestic_value_share':
                    target = 'domestic_export_value_share'
                mid = self.metric(target, original['label'], unit, 'annual_rate' if 'derived' in original or
                                  domain == 'orientation' else 'point',
                                  original.get('derived', {}).get('formula') or original['label'])
                self.register['metrics'][mid]['label_de'] = original['label']
                self.register['metrics'][mid]['legacy'][domain] = original
                self.register['metrics'][mid]['aliases'].append(f'{domain}:{key}')
                self.aliases[f'metric:{domain}'][key] = mid
                registry[key] = {'$metric': [domain, mid]}
        return self

    def output(self, target):
        for path, data in self.projections.items():
            if data != self.originals[path]:
                # Legacy structures are checked for exact equality after rehydration.
                # Any untouched Decimal remaining here is a config/scenario number.
                write(target / path, make_json(data))
        for group, rows in self.observations.items():
            write(target / 'data/observations' / f'{group}.json', {'schema_version': 7, 'observations': list(rows.values())})
        write(target / 'data/reference/register.json', {'schema_version': 7, **self.register})
        write(target / 'data/reference/legacy-map.json', {'schema_version': 7, 'aliases': self.aliases, 'decisions': self.decisions})
        write(target / 'data/sources/register.json', {'schema_version': 7, 'sources': list(self.sources.values()),
                                                       'releases': list(self.releases.values())})
        write(target / 'data/evidence/canonical/register.json', {'schema_version': 7, 'evidence': list(self.evidence.values())})
        atlas = Foundation(target).validate()
        for path, original in self.originals.items():
            projection = self.projections[path]
            if atlas.project(make_json(projection)) != make_json(original):
                raise ValueError(f'Legacy roundtrip differs for {path}')
        manifest = {path: hashlib.sha256(json.dumps(make_json(data), ensure_ascii=False, sort_keys=True,
                    separators=(',', ':')).encode()).hexdigest() for path, data in self.originals.items()}
        write(target / 'data/reference/v6-baseline.json', {'schema_version': 7, 'commit': '225980d53930e86ebfcbca3cbff375f2b7c3ec0b',
                                                        'documents': manifest})
        return atlas.report()


def make_json(data):
    if isinstance(data, Decimal):
        return float(data)
    if isinstance(data, dict):
        return {key: make_json(value) for key, value in data.items()}
    if isinstance(data, list):
        return [make_json(value) for value in data]
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT)
    parser.add_argument('--write-to', type=Path, help='Write only to a v6 tree with the same baseline')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if (args.source / 'data/reference/register.json').exists():
        parser.error('--source must point to an unmodified v6 checkout')
    state = Migration(args.source).run()
    if args.write_to:
        if (args.write_to / 'data/reference/register.json').exists():
            raise SystemExit('Target has already been migrated.')
        report = state.output(args.write_to)
    else:
        report = {'documents': len(state.originals), 'observations': sum(map(len, state.observations.values())),
                  'aliases': sum(map(len, state.aliases.values())), 'source_records': len(state.sources),
                  'evidence': len(state.evidence), 'decisions': state.decisions}
    if args.report:
        checks = {}
        for group, records in state.observations.items():
            for record in records.values():
                original = record['revisions'][0]
                checks[record['id']] = {
                    'original_decimal': original['value_decimal'],
                    'canonical_decimal': original['value_decimal'],
                    'status': original['status'],
                    'decision': 'extracted component' if group == 'components' else 'preserved',
                    'open_assignment': record['migration_note'],
                }
        write(args.report, {**report, 'legacy_id_map': state.aliases, 'observation_checks': checks})
    print(json.dumps({k: v for k, v in report.items() if not isinstance(v, dict)}, ensure_ascii=False))


if __name__ == '__main__':
    main()

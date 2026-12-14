"""Read canonical JSON and resolve the stable v6 presentation contracts."""
from collections import Counter
from decimal import Decimal
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STATUSES = {'documented', 'calculated', 'reconstructed', 'estimated', 'hypothetical', 'unknown'}
DECIMAL = re.compile(r'^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$')


def raw(path, root=ROOT, *, exact=False):
    with (root / path).open(encoding='utf-8') as file:
        return json.load(file, parse_float=Decimal if exact else float, parse_constant=invalid_constant)


def invalid_constant(value):
    raise ValueError(f'Invalid JSON number {value}')


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def decimal_text(value):
    value = Decimal(str(value))
    if not value.is_finite():
        raise ValueError('Non-finite observation')
    return format(value, 'f')


def stable_id(namespace, value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return f'{namespace}:{hashlib.sha256(data.encode()).hexdigest()[:20]}'


def current(observation):
    active = [r for r in observation['revisions'] if r['superseded_at'] is None]
    if len(active) != 1:
        raise ValueError(f'{observation["id"]}: expected exactly one current revision')
    return active[0]


def number(value):
    if value is None:
        return None
    return int(value) if '.' not in value else float(value)


def unique(items):
    result = {}
    for item in items:
        identifier = item['id']
        if identifier in result:
            raise ValueError(f'Duplicate ID {identifier}')
        result[identifier] = item
    return result


class Foundation:
    def __init__(self, root=ROOT):
        self.root = root
        self.register = raw('data/reference/register.json', root)
        library = raw('data/sources/register.json', root)
        extra = root / 'data/reference/series/sources.json'
        reference = raw(extra, root) if extra.is_file() else {'sources': [], 'releases': []}
        self.sources = unique(library['sources'] + reference['sources'])
        self.releases = unique(library['releases'] + reference['releases'])
        self.evidence = unique(raw('data/evidence/canonical/register.json', root)['evidence'])
        self.observations = unique(row for path in sorted((root / 'data/observations').glob('*.json'))
                                   for row in raw(path, root)['observations'])
        self.aliases = raw('data/reference/legacy-map.json', root)['aliases']
        self.revisions = unique(r for row in self.observations.values() for r in row['revisions'])

    def project(self, value):
        if isinstance(value, list):
            return [self.project(item) for item in value]
        if isinstance(value, dict):
            if len(value) == 1:
                if '$value' in value:
                    return number(current(self.observations[value['$value']])['value_decimal'])
                if '$series_cell' in value:
                    oid, metadata = value['$series_cell']
                    revision = current(self.observations[oid])
                    return {'value': number(revision['value_decimal']), 'status':revision['status'], **self.project(metadata)}
                if '$bound' in value:
                    oid, field = value['$bound']
                    return number(current(self.observations[oid])[field])
                if '$source' in value:
                    key, alias, *omit = value['$source']
                    original = {k: v for k, v in self.sources[key]['original'].items() if k not in omit}
                    return self.project({**({'id': alias} if alias else {}), **original})
                if '$source_url' in value:
                    return self.sources[value['$source_url']]['url']
                if '$evidence' in value:
                    return self.project(self.evidence[value['$evidence']]['original'])
                if '$metric' in value:
                    registry, key = value['$metric']
                    return self.register['metrics'][key]['legacy'][registry]
            if any(k.startswith('$') for k in value):
                raise ValueError(f'Unknown compatibility projection {value}')
            return {k: self.project(v) for k, v in value.items()}
        return value

    def validate(self):
        tables = {k: set(v) for k, v in self.register.items() if isinstance(v, dict)}
        revision_ids = set(self.revisions)
        for release in self.releases.values():
            if release['source_id'] not in self.sources:
                raise ValueError(f'Unknown source for {release["id"]}')
        for evidence in self.evidence.values():
            if evidence['release_id'] not in self.releases or not evidence['locator']:
                raise ValueError(f'Invalid provenance for {evidence["id"]}')
        ids = [*self.sources, *self.releases, *self.evidence, *self.observations, *revision_ids,
               *(identifier for table in tables.values() for identifier in table)]
        if len(set(ids)) != len(ids):
            raise ValueError('Global ID collision')
        for row in self.observations.values():
            oid = row['id']
            for field, table in [('subject_id', 'subjects'), ('metric_id', 'metrics'), ('period_id', 'periods'),
                                 ('scope_id', 'scopes'), ('geography_id', 'geographies')]:
                if row[field] not in tables[table]:
                    raise ValueError(f'{oid}: invalid {field}')
            revisions = sorted(row['revisions'], key=lambda revision: revision['revision_no'])
            if [r['revision_no'] for r in revisions] != list(range(1, len(revisions) + 1)) or current(row) != revisions[-1]:
                raise ValueError(f'{oid}: invalid revision sequence')
            for i, revision in enumerate(revisions):
                value = revision['value_decimal']
                status = revision['status']
                if status not in STATUSES or (status == 'unknown') != (value is None):
                    raise ValueError(f'{oid}: inconsistent status/value')
                if revision['review_status'] not in {'pending', 'verified', 'rejected', 'superseded'}:
                    raise ValueError(f'{oid}: invalid review status')
                if i < len(revisions) - 1 and (not revision['superseded_at'] or not revisions[i+1]['recorded_at']
                        or revision['superseded_at'] != revisions[i+1]['recorded_at']
                        or (revision['recorded_at'] and revision['recorded_at'] >= revision['superseded_at'])):
                    raise ValueError(f'{oid}: invalid revision history')
                unit = revision['unit_id']
                if unit not in self.register['metrics'][row['metric_id']]['allowed_units']:
                    raise ValueError(f'{oid}: unit outside metric definition')
                if revision['currency_id'] and revision['currency_id'] not in tables['currencies']:
                    raise ValueError(f'{oid}: unknown currency')
                low, high = revision['range_low'], revision['range_high']
                for entry in (value, low, high):
                    if entry is not None and (not isinstance(entry, str) or not DECIMAL.fullmatch(entry)):
                        raise ValueError(f'{oid}: expected exact decimal text')
                if (low is None) != (high is None) or (low is not None and
                        (value is None or not Decimal(low) <= Decimal(value) <= Decimal(high))):
                    raise ValueError(f'{oid}: invalid value range')
                if set(revision['evidence_ids']) - self.evidence.keys():
                    raise ValueError(f'{oid}: unknown evidence')
                if value is not None and status in {'documented', 'estimated', 'reconstructed'} and not revision['evidence_ids']:
                    raise ValueError(f'{oid}: missing evidence')
                if set(revision['input_revision_ids']) - revision_ids:
                    raise ValueError(f'{oid}: unknown derivation input')
                if status == 'calculated' and not revision['input_revision_ids'] and not revision['method_note']:
                    raise ValueError(f'{oid}: undocumented calculation')
        visiting, checked = set(), set()

        def verify(identifier):
            if identifier in visiting:
                raise ValueError(f'Cyclic derivation at {identifier}')
            if identifier in checked:
                return
            visiting.add(identifier)
            for dependency in self.revisions[identifier]['input_revision_ids']:
                verify(dependency)
            visiting.remove(identifier)
            checked.add(identifier)

        for identifier in sorted(revision_ids):
            verify(identifier)
        allowed = set(ids)
        for namespace, mapping in self.aliases.items():
            if set(mapping.values()) - allowed:
                raise ValueError(f'Invalid legacy alias in {namespace}')
        return self

    def report(self):
        return {
            'observations': len(self.observations),
            'revisions': len(self.revisions),
            'sources': len(self.sources),
            'releases': len(self.releases),
            'evidence': len(self.evidence),
            'metrics': len(self.register['metrics']),
            'aliases': sum(map(len, self.aliases.values())),
            'statuses': dict(Counter(current(o)['status'] for o in self.observations.values())),
            'open_assignments': {o['id']: o['migration_note'] for o in self.observations.values()
                                 if o.get('migration_note')},
        }


@lru_cache(maxsize=3)
def foundation(root=ROOT):
    return Foundation(root)


def read(path, root=ROOT):
    root = Path(root)
    document = raw(path, root)
    if not (root / 'data/reference/register.json').is_file():
        return document
    # The reference registers themselves are canonical documents.
    relative = (root / path).relative_to(root)
    if relative.parts[0] != 'data' or relative.parts[1] in {'reference', 'observations', 'schemas'}:
        return document
    return foundation(root).project(document)

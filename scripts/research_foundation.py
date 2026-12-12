"""Generate review-only proposal metadata for the live research workflows."""
from foundation import decimal_text, foundation


def research_contract():
    atlas = foundation()
    return {
        'schema_version': 7,
        'metric_ids': sorted(atlas.register['metrics']),
        'currency_ids': sorted(atlas.register['currencies']),
        'statuses': ['documented', 'calculated', 'reconstructed', 'estimated', 'hypothetical', 'unknown'],
        'requirements': ('Vorschläge im Originalmaßstab mit Quellenausgabe, URL, exakter Fundstelle, Zeitraum und '
                         'Gebiet sowie statistischem Scope. Fehlende Zuordnungen bleiben offen. Research-Prüfstatus pending. '
                         'Neue Definitionen, Referenzfaktoren und Methoden ausschließlich zur manuellen Prüfung vorschlagen.'),
    }


def proposal_rows(task, rows, domain):
    atlas = foundation()
    aliases = atlas.aliases.get(f'metric:{domain}', {})
    return [{
        'id': f'proposal:{domain}:{task}:{i}',
        'metric_id': aliases.get(row.get('metric') if isinstance(row.get('metric'), str) else row.get('measure')),
        'source_id': f'proposal-source:{domain}:{task}:{row["source_id"]}' if row.get('source_id') else None,
        'release': row.get('release'),
        'locator': row.get('locator'),
        'period': {'from': row['year'], 'to_exclusive': row['year'] + 1} if isinstance(row.get('year'), int) else None,
        'geography': row.get('geography') or row.get('scope'),
        'scope': row.get('definition') or row.get('scope'),
        'original_unit': row.get('unit') or (row.get('metric', {}).get('unit') if isinstance(row.get('metric'), dict) else None),
        'original_currency': row.get('currency_id'),
        'price_basis': row.get('price_basis'),
        'value_decimal': decimal_text(row['value']) if row.get('value') is not None else None,
        'status': row.get('status') or 'unknown', 'review_status': 'pending',
    } for i, row in enumerate(rows)]

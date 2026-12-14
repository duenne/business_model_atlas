#!/usr/bin/env python3
"""Create one validated Economic Impact research proposal for a review PR."""
from research_foundation import proposal_rows, research_contract
import argparse
import os
from pathlib import Path

from impact_calculator import finite
from impact_data import ID, ROOT, compile_impact, indexed, nonempty, read, require, validate_profile
from import_statistics import refresh
from research import ask, write
from validate import valid_url

PROPOSALS = Path('research/economic-proposals')
COLLECTIONS = {'sources':8, 'facts':10, 'gaps':10, 'estimates':4, 'model_links':5, 'profile_notes':6}
FORMAT = {
    'sources': [{'id':'new-source-id', 'title':'Titel', 'url':'aufgerufene HTTPS-URL', 'publisher':'Institution'}],
    'facts': [{'source_id':'new-source-id', 'metric':'Kennzahl-ID aus der Liste', 'locator':'Tabelle und Zelle',
               'year':2019, 'geography':'Deutschland', 'definition':'Statistische Definition', 'unit':'Einheit',
               'value':42, 'status':'documented'}],
    'gaps':['Konkrete Datenlücke'],
    'estimates':[{'source_ids':['new-source-id'], 'metric':'Kennzahl-ID aus der Liste', 'year':2019,
                  'geography':'Deutschland', 'unit':'Einheit', 'definition':'Statistische Definition',
                  'assumptions':'Konkret und belegbar', 'range':[40,45], 'range_note':'optional wenn Bandbreite fehlt',
                  'locator':'Fundstelle der Ausgangswerte und Regeln'}],
    'model_links':[{'id':'ID aus dem Katalog', 'relationship':'case oder context', 'note':'Abgrenzung'}],
    'profile_notes':['Quellen- oder Methodenhinweis'],
}


def validate_discovery(result, urls, profile, metrics, models):
    context = profile['id']
    require(isinstance(result, dict) and set(result) == set(COLLECTIONS), context, 'unexpected proposal sections')
    for key, limit in COLLECTIONS.items():
        require(isinstance(result[key], list) and len(result[key]) <= limit, context, f'invalid {key}')
    sources = indexed(result['sources'], context)
    for source in sources.values():
        require(source.get('url') in urls and valid_url(source['url']) and nonempty(source.get('title'))
                and nonempty(source.get('publisher')), context, 'source must come from the web tool')
    for key in ('facts','estimates'):
        for row in result[key]:
            metric = metrics.get(row.get('metric'))
            y = row.get('year')
            require(metric and row.get('unit') == metric['unit'] and row.get('geography') == profile['geography']
                    and type(y) is int and profile['from'] <= y <= profile['to']
                    and nonempty(row.get('definition')) and nonempty(row.get('locator')), context, 'invalid evidence scope')
            if key == 'facts':
                require(row.get('source_id') in sources and row.get('status') == 'documented' and finite(row.get('value')),
                        context, 'invalid factual observation')
            else:
                ids = row.get('source_ids')
                require(isinstance(ids, list) and ids and all(ref in sources for ref in ids)
                        and nonempty(row.get('assumptions')), context, 'untraceable estimate')
                bounds = row.get('range')
                require(('range' not in row and nonempty(row.get('range_note'))) or
                        (isinstance(bounds, list) and len(bounds) == 2 and all(map(finite,bounds)) and bounds[0] <= bounds[1]),
                        context, 'invalid or unexplained estimate bounds')
    for key in ('gaps','profile_notes'):
        require(all(nonempty(text) for text in result[key]), context, f'invalid {key}')
    for id, link in indexed(result['model_links'], context).items():
        model = models.get(id)
        require(model and nonempty(link.get('note')) and link.get('relationship') in {'case','context'},
                context, 'invalid model link')
        if link['relationship'] == 'case':
            require(max(model['from'],profile['from']) <= min(model['to'],profile['to']), context, 'case study lacks overlap')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', default='')
    parser.add_argument('--plan', action='store_true')
    parser.add_argument('--import-only', action='store_true')
    args = parser.parse_args()
    task_index = indexed(read('research/economic-backlog.json'), 'economic backlog')
    if args.task:
        require(args.task in task_index, 'task', 'unknown task ID')
        require(args.import_only or not (ROOT / PROPOSALS / f'{args.task}.json').exists(),
                'task', 'proposal already on the default branch')
        task = task_index[args.task]
    else:
        task = next((t for key, t in task_index.items() if not (ROOT / PROPOSALS / f'{key}.json').exists()
                     and (not args.import_only or t['refresh'])), None)
    if task is None:
        print('No pending economic research tasks.')
        return

    models = indexed(read('data/index.json')['models'], 'models')
    bundle = compile_impact(list(models.values()))
    industries = indexed(bundle['industries'], 'industries')
    existing = industries.get(task['profile_id'])
    profile = existing or task.get('draft')
    require(profile and profile['id'] == task['profile_id'], task['id'], 'missing target profile')
    validate_profile(profile, bundle['metrics'], bundle['sources'],
                     indexed(bundle['economies'], 'economies'), models, 'industry')
    print(f"TASK: {task['id']} · {profile['title']}")
    if args.plan:
        return
    if args.import_only:
        require(task['refresh'] and existing, task['id'], 'task has no approved automatic import')
        refresh(profile['id'])
        return
    require(bool(os.environ.get('OPENAI_API_KEY')), 'research', 'OPENAI_API_KEY is missing')
    if task['refresh']:
        refresh(profile['id'])

    draft = {key: value for key, value in profile.items() if key not in {'series_ids','decades','derived'}}
    allowed_metrics = {key: spec['unit'] for key, spec in bundle['metrics'].items() if 'derived' not in spec}
    result, urls = ask((ROOT / 'agents/economic-impact.md').read_text(encoding='utf-8'), {
        'task':task['question'], 'profile':draft, 'metrics':allowed_metrics,
        'sources':[bundle['sources'][key] for key in draft['research_sources']],
        'models':list(models.values()), 'foundation':research_contract(), 'format':FORMAT, 'caps':COLLECTIONS,
    }, True, max_output_tokens=4800, max_tool_calls=4)
    validate_discovery(result, urls, profile, bundle['metrics'], models)
    links = {link['id']:link for link in draft['model_links']}
    for link in result['model_links']:
        links.setdefault(link['id'], link)
    draft['model_links'] = list(links.values())
    draft['notes'] = list(dict.fromkeys([*draft['notes'], *result['profile_notes']]))
    draft['questions'] = list(dict.fromkeys([*draft['questions'], *result['gaps']]))
    validate_profile(draft, bundle['metrics'], bundle['sources'],
                     indexed(bundle['economies'], 'economies'), models, 'industry')
    write(PROPOSALS / f"{task['id']}.json", {
        'schema_version':7, 'task_id':task['id'], 'review_required':True, 'draft_profile':draft, **result,
        'observation_candidates':proposal_rows(task['id'],result['facts'],'impact'),
    })


if __name__ == '__main__':
    main()

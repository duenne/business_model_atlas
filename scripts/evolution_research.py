#!/usr/bin/env python3
"""Propose one historical or market-orientation research task for human review."""
from research_foundation import proposal_rows, research_contract
import argparse
import os
from pathlib import Path

from evolution_data import DRIVERS, RELATIONS, compile_evolution, period, status_details
from impact_calculator import finite
from impact_data import ID, ROOT, compile_impact, indexed, nonempty, read, require
from research import ask, write
from validate import valid_url

PROPOSALS = Path('research/evolution-proposals')
TRACKS = {'evolution', 'orientation'}
CAPS = {'sources':8, 'evidence':14, 'missing_versions':4, 'transitions':5, 'orientation':6, 'gaps':8}
FORMAT = {
    'sources':[{'id':'source-id','url':'exact web-tool URL','title':'Titel','publisher':'Institution'}],
    'evidence':[{'id':'evidence-id','source_id':'source-id','year':1985,'geography':'Gebiet',
                 'locator':'Tabelle und Zelle','definition':'Statistische Definition','claim':'Belegter Befund',
                 'unit':'Einheit oder qualitativ','value':None,'status':'unknown'}],
    'missing_versions':[{'id':'new-model-id','from':1980,'to':1990,'kind':'typology','geography':'Gebiet',
                         'title':'Titel','note':'Abgrenzung','evidence_ids':['evidence-id']}],
    'transitions':[{'source':'existing-or-proposed-id','target':'existing-or-proposed-id','relation':'evolves_from',
                    'from':1985,'to':1990,'geography':'Gebiet','drivers':['technology'],'note':'Befund','evidence_ids':['evidence-id']}],
    'orientation':[{'target_type':'model','target_id':'existing-or-proposed-id','metric':'export-quota','year':2019,
                    'geography':'Gebiet','definition':'Zähler, Nenner, Güter- und Preisabgrenzung','evidence_ids':['evidence-id']}],
    'gaps':['Konkrete Datenlücke oder methodischer Vorbehalt'],
}


def validate_proposal(result, urls, task, atlas, industry):
    ctx = task['id']
    require(isinstance(result, dict) and set(result) == set(CAPS), ctx, 'unexpected sections')
    for key, limit in CAPS.items():
        require(isinstance(result[key], list) and len(result[key]) <= limit, ctx, f'invalid {key}')
    require(all(nonempty(x) for x in result['gaps']), ctx, 'invalid data gaps')
    sources = indexed(result['sources'], ctx)
    for source in sources.values():
        require(source.get('url') in urls and valid_url(source['url']) and all(nonempty(source.get(k))
                for k in ('title','publisher')), ctx, 'source is outside documented web results')
    evidence = indexed(result['evidence'], ctx)
    for row in evidence.values():
        require(row.get('source_id') in sources and type(row.get('year')) is int and 1800 <= row['year'] <= 2100
                and all(nonempty(row.get(k)) for k in ('geography','locator','definition','claim','unit')),
                ctx, 'incomplete evidence')
        status_details(row, ctx)
        require('value' in row and (row['value'] is None or finite(row['value'])) and
                (row['status']!='unknown' or row['value'] is None), ctx, 'invalid observation')
        if row['status']=='calculated':
            require(nonempty(row.get('formula')) and nonempty(row.get('components')), ctx, 'calculation needs inputs')
    def cited(row,lo,hi):
        refs=row.get('evidence_ids')
        require(isinstance(refs,list) and refs and all(ref in evidence for ref in refs)
                and any(lo <= evidence[ref]['year'] <= hi for ref in refs),ctx,'missing scoped evidence')
    known = {key:row for key,row in atlas['members'].items() if row['family_id']==task['family_id']}
    for key,row in indexed(result['missing_versions'],ctx).items():
        require(key not in atlas['members'] and all(nonempty(row.get(k)) for k in ('geography','title','note'))
                and row.get('kind') in {'case','typology'},ctx,'invalid missing version')
        first,last=period(row,ctx)
        cited(row,first,last)
        known[key]=row
    for row in result['transitions']:
        a,b,relation=row.get('source'),row.get('target'),row.get('relation')
        require(a in known and b in known and a!=b and relation in RELATIONS
                and nonempty(row.get('geography')) and nonempty(row.get('note')),ctx,'invalid proposed relation')
        require(isinstance(row.get('drivers'),list) and row['drivers'] and set(row['drivers'])<=DRIVERS,ctx,'invalid drivers')
        lo=min(known[a]['from'],known[b]['from']); hi=max(known[a]['to'],known[b]['to'])
        period(row,ctx,(lo,hi))
        cited(row,lo,hi)
    for row in result['orientation']:
        level,target,y=row.get('target_type'),row.get('target_id'),row.get('year')
        pool=known if level=='model' else industry
        require(level in {'model','industry'} and target in pool and row.get('metric') in atlas['orientation_metrics']
                and type(y) is int and pool[target]['from']<=y<=pool[target]['to']
                and nonempty(row.get('geography')) and nonempty(row.get('definition')),ctx,'invalid orientation proposal')
        if level=='industry':
            require(row['geography']==pool[target]['geography'],ctx,'industry geography mismatch')
        cited(row,y,y)
        require(all(evidence[ref]['geography']==row['geography'] for ref in row['evidence_ids']),ctx,'orientation evidence geography mismatch')
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task',default='')
    parser.add_argument('--track',choices=sorted(TRACKS))
    parser.add_argument('--plan',action='store_true')
    args=parser.parse_args()
    backlog=indexed(read('research/evolution-backlog.json'),'evolution research backlog')
    for key,row in backlog.items():
        require(row.get('track') in TRACKS and nonempty(row.get('question')),key,'invalid task')
    if args.task:
        require(args.task in backlog and (not args.track or backlog[args.task]['track']==args.track),
                'task','unknown task or wrong track')
        require(not (ROOT / PROPOSALS / f'{args.task}.json').exists(),'task','already proposed')
    task=next((row for key,row in backlog.items() if (not args.task or key==args.task)
               and (not args.track or row['track']==args.track)
               and not (ROOT / PROPOSALS / f'{key}.json').exists()),None)
    if task is None:
        print('No pending evolution research tasks.')
        return
    catalog=read('data/index.json')['models']
    economy=compile_impact(catalog)
    data=compile_evolution(catalog,economy)
    family=data['families'].get(task['family_id'])
    require(family and ID.fullmatch(task['id']),task['id'],'unknown family')
    print(f"TASK: {task['id']} · {task['track']} · {family['title']}")
    if args.plan:
        return
    require(bool(os.getenv('OPENAI_API_KEY')),'research','OPENAI_API_KEY is missing')
    industries={p['id']:{k:p[k] for k in ('id','title','geography','classification','from','to')}
                for p in economy['industries']}
    members=[{k:v for k,v in row.items() if k not in ('canvas','indicators')}
             for row in data['members'].values() if row['family_id']==family['id']]
    result, urls=ask((ROOT/'agents/business-model-evolution.md').read_text(encoding='utf-8'),{
        'task':task,'family':family['title'],'members':members,'industries':list(industries.values()),
        'sources':list(data['sources'].values()),'metrics':data['orientation_metrics'],
        'constraints':CAPS,'foundation':research_contract(), 'format':FORMAT,
    },True,max_output_tokens=5200,max_tool_calls=4)
    validate_proposal(result,urls,task,data,industries)
    write(PROPOSALS/f"{task['id']}.json",{
        'schema_version':7,'task_id':task['id'],'track':task['track'],'family_id':family['id'],
        'review_required':True,**result,
        'observation_candidates':proposal_rows(task['id'],result['evidence'],'orientation'),
    })


if __name__=='__main__':
    main()

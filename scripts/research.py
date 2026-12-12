#!/usr/bin/env python3
"""One bounded research task; writes only a new data proposal for human review."""
import argparse, json, os, sys, urllib.request
from pathlib import Path
from validate import ROOT, KEYS, ID, read, check, validate_model, validate_all, valid_url

def write(path, obj):
    p=ROOT/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def ask(instructions, payload, search=False, *, max_output_tokens=12000, max_tool_calls=8):
    body={'model':os.environ.get('OPENAI_MODEL','gpt-5-mini'),'instructions':instructions,'input':json.dumps(payload,ensure_ascii=False),'max_output_tokens':max_output_tokens,'store':False}
    if search: body.update(tools=[{'type':'web_search'}],tool_choice='required',max_tool_calls=max_tool_calls,include=['web_search_call.action.sources'])
    request=urllib.request.Request('https://api.openai.com/v1/responses',data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+os.environ['OPENAI_API_KEY'],'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(request,timeout=240) as r: response=json.load(r)
    check(response.get('status')=='completed','API response not completed')
    chunks=[]; urls=set()
    for item in response['output']:
        if item['type']=='web_search_call':
            for source in item.get('action',{}).get('sources',[]):
                if source.get('url'): urls.add(source['url'])
        if item['type']=='message':
            for part in item.get('content',[]):
                if part['type']=='output_text':
                    chunks.append(part['text'])
                    for ann in part.get('annotations',[]):
                        if ann.get('type')=='url_citation' and ann.get('url'): urls.add(ann['url'])
    raw=''.join(chunks).strip()
    if raw.startswith('```') and raw.endswith('```'): raw=raw.split('\n',1)[1].rsplit('```',1)[0].strip()
    return json.loads(raw),urls

def create(task, discovery, canvas):
    mid=task['id']; sources=discovery['sources']; evidence=discovery['evidence']; emap={e['id']:e for e in evidence}
    check(bool(evidence) and bool(sources),'No usable sources/evidence')
    def metric(e):
        return {**e['metric'],'year':e['year'],'scope':e['scope'],'source_id':e['source_id'],'evidence_id':e['id'],'status':'documented'}
    blocks={}
    for key in KEYS:
        b=canvas['blocks'][key];ids=b['evidence_ids']; records=[emap[i] for i in ids]
        blocks[key]={'summary':b['summary'],'detail':b['detail'],'status':'reconstruction' if ids else 'unknown','source_ids':sorted({e['source_id'] for e in records}),'evidence_ids':ids,'metrics':[metric(e) for e in records if 'metric' in e]}
    model={**task,'status':'Quellenbasierte Rekonstruktion','research_status':'source_linked','intro':canvas['intro'],'scope':canvas['scope'],'sources':sources,'blocks':blocks,'highlights':[metric(emap[i]) for i in canvas['highlight_evidence_ids']][:6],'open_questions':discovery['open_questions']+canvas['open_questions']}
    validate_model(model,evidence)
    return model,{'model_id':mid,'items':evidence}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--task',default='');parser.add_argument('--plan',action='store_true');args=parser.parse_args()
    cat=read('data/index.json');ids={m['id'] for m in cat['models']};tasks=read('research/backlog.json')
    available=[t for t in tasks if t['id'] not in ids and not (ROOT / 'research/model-proposals' / (t['id']+'.json')).exists()];task=next((t for t in available if not args.task or t['id']==args.task),None)
    if task is None:
        if args.task: sys.exit('Task unknown or already present; no overwrite.')
        print('No pending research tasks.');return
    check(bool(ID.fullmatch(task['id'])),'Bad task id');print('TASK:',task['id'])
    if args.plan:return
    if not os.environ.get('OPENAI_API_KEY'):sys.exit('OPENAI_API_KEY is missing')
    from research_foundation import research_contract
    discovery,urls=ask((ROOT/'agents/research.md').read_text(),{'task':task,'foundation':research_contract(),'archives':read('data/sources/archives.json'),'format':{'sources':[{'id':'s1','title':'Titel','url':'exakte HTTPS-URL aus Websuche','type':'Primärquelle/Sekundärquelle'}],'evidence':[{'id':'e1','source_id':'s1','claim':'konkret belegte paraphrasierte Erkenntnis','locator':'exakter Abschnitt oder Seite','year':1927,'scope':'Unternehmen/Region/Produkt','status':'documented','metric':'optional: Objekt mit label, value als Zahl, unit; sonst Feld weglassen'}],'open_questions':['offene Frage']},'constraints':'Maximal 12 Quellen und 25 Evidenzen, nur tatsächlich gelesene und nachprüfbare Fundstellen, keine Schätzwerte. Jede Quellen-URL muss exakt in den Websuchergebnissen oder Zitaten erscheinen.'},True)
    check(bool(urls),'No traceable web search results')
    check(0<len(discovery['sources'])<=12 and 0<len(discovery['evidence'])<=25,'Research record count out of bounds')
    for s in discovery['sources']:check(valid_url(s['url']) and s['url'] in urls,'Source URL not present in tool results')
    for e in discovery['evidence']:check(e['status']=='documented','Only documented evidence allowed')
    canvas,_=ask((ROOT/'agents/canvas.md').read_text(),{'task':task,'research':discovery,'format':{'intro':'kurzer Überblick nur aus Evidenz','scope':'Abgrenzung und Grenzen','blocks':{k:{'summary':['belegte Kurzpunkte'],'detail':'belegte Analyse oder explizit unbekannt','evidence_ids':['e1 oder leer']} for k in KEYS},'highlight_evidence_ids':['nur IDs mit metric'],'open_questions':['offene Frage']},'constraints':'Alle neun Schlüssel exakt; keine neuen Fakten; keine Werte außerhalb evidence. Wenn leer: summary ["Unbekannt"], detail mit Datenlücke, evidence_ids [].'})
    model,ev=create(task,discovery,canvas);mid=task['id']
    from research_foundation import proposal_rows
    proposed = [{**item, **item.get('metric', {})} for item in ev['items']]
    write(f'research/model-proposals/{mid}.json', {
        'schema_version': 7, 'task_id': mid, 'review_required': True,
        'draft_model': model, 'draft_evidence': ev,
        'observation_candidates': proposal_rows(mid, proposed, 'model'),
    })
    print(f'PROPOSAL: {mid} — human verification required')

if __name__=='__main__':main()

#!/usr/bin/env python3
"""Build a clean public-only static Pages directory."""
import json, shutil
from pathlib import Path
from impact_data import compile_impact
from validate import ROOT, validate_all

def build():
    models=validate_all(); out=ROOT/'dist'
    catalog=json.loads((ROOT/'data/index.json').read_text(encoding='utf-8'))
    impact=compile_impact(catalog['models'])
    if out.exists(): shutil.rmtree(out)
    out.mkdir()
    for name in ('index.html','app.js','impact.js','unit.js','style.css','impact.css','.nojekyll'):
        shutil.copy2(ROOT/name,out/name)
    for name in ('data/index.json', 'data/decades.json', *(f'data/{kind}/{m["id"]}.json' for kind in ('models','evidence') for m in models)):
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dest)
    registry={}
    for m in models:
        for s in m['sources']:
            row=registry.setdefault(s['url'], {'url':s['url'],'title':s['title'],'type':s['type'],'models':[]})
            row['models'].append({'model_id':m['id'],'source_id':s['id']})
    for source in impact['sources'].values():
        row=registry.setdefault(source['url'], {'url':source['url'],'title':source['title'],'type':source['type'],'models':[]})
        row.setdefault('economic_source_ids', []).append(source['id'])
    path=out/'data/sources/source-registry.json';path.parent.mkdir(parents=True);path.write_text(json.dumps(list(registry.values()),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out/'data/impact.json').write_text(json.dumps(impact,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print(f'BUILD: {out.relative_to(ROOT)}/ | {len(models)} models | {len(impact["industries"])} industries | {len(registry)} distinct source URLs')

if __name__=='__main__': build()

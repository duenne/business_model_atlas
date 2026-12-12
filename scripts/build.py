#!/usr/bin/env python3
"""Build a clean public-only static Pages directory."""
import json, shutil
from pathlib import Path
from validate import ROOT, validate_all

def build():
    models=validate_all(); out=ROOT/'dist'
    if out.exists(): shutil.rmtree(out)
    out.mkdir()
    for name in ('index.html','app.js','unit.js','style.css','.nojekyll'):
        shutil.copy2(ROOT/name,out/name)
    for name in ('data/index.json', 'data/decades.json', *(f'data/{kind}/{m["id"]}.json' for kind in ('models','evidence') for m in models)):
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dest)
    registry={}
    for m in models:
        for s in m['sources']:
            row=registry.setdefault(s['url'], {'url':s['url'],'title':s['title'],'type':s['type'],'models':[]})
            row['models'].append({'model_id':m['id'],'source_id':s['id']})
    path=out/'data/sources/source-registry.json';path.parent.mkdir(parents=True);path.write_text(json.dumps(list(registry.values()),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'BUILD: {out.relative_to(ROOT)}/ | {len(models)} models | {len(registry)} distinct source URLs')

if __name__=='__main__': build()

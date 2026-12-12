#!/usr/bin/env python3
"""Build a portable standalone HTML preview (all datasets embedded, no network required)."""
import argparse,json
from pathlib import Path
from evolution_data import compile_evolution
from impact_data import compile_impact
from validate import ROOT,read,validate_all

def preview(output):
    models=validate_all();data={'index':read('data/index.json'),'decades':read('data/decades.json'),'models':{}}
    data['models']['data/impact.json']=compile_impact(data['index']['models'])
    data['models']['data/evolution.json']=compile_evolution(data['index']['models'],data['models']['data/impact.json'])
    for m in models:
        data['models'][f'data/models/{m["id"]}.json']=m
        data['models'][f'data/evidence/{m["id"]}.json']=read(f'data/evidence/{m["id"]}.json')
    html=(ROOT/'index.html').read_text();css=(ROOT/'style.css').read_text();unit=(ROOT/'unit.js').read_text();app=(ROOT/'app.js').read_text()
    payload=json.dumps(data,ensure_ascii=False).replace('<','\\u003c')
    html=html.replace('<link rel="stylesheet" href="style.css">',f'<style>{css}</style>').replace('<script src="unit.js"></script>',f'<script>window.ATLAS_DATA={payload};</script><script>{unit}</script>').replace('<script src="app.js"></script>',f'<script>{app}</script>')
    for module in ('impact','evolution'):
        html=html.replace(f'<link rel="stylesheet" href="{module}.css">',f'<style>{(ROOT/(module+".css")).read_text(encoding="utf-8")}</style>')
        html=html.replace(f'<script src="{module}.js"></script>',f'<script>{(ROOT/(module+".js")).read_text(encoding="utf-8")}</script>')
    output.write_text(html,encoding='utf-8');print('PREVIEW:',output)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path,nargs='?',default=ROOT/'preview.html');preview(p.parse_args().output)

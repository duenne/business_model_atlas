#!/usr/bin/env python3
"""Validate data structure, references and publication boundaries (not historical truth)."""
import math, re, sys
from foundation import ROOT, read
from urllib.parse import urlparse
KEYS = ('partners','activities','resources','value','relationships','channels','customers','costs','revenues')
ID = re.compile(r'^[a-z0-9][a-z0-9-]{0,100}$')

def check(ok, msg):
    if not ok: raise ValueError(msg)

def string(x): return isinstance(x,str) and bool(x.strip())
def num(x): return type(x) in (int,float) and math.isfinite(x)
def year(x): return type(x) is int and 1000 <= x <= 2100

def valid_url(x):
    if not string(x): return False
    p=urlparse(x)
    return p.scheme=='https' and bool(p.hostname) and not p.username and not p.password

def validate_unit(spec, emap, mid):
    for key in ('unit','currency','period','description'):
        check(string(spec[key]),f'{mid}: missing unit economics {key}')
    fields=spec['inputs']; ids={f['id'] for f in fields}
    check(bool(fields) and len(ids)==len(fields),f'{mid}: duplicate/missing unit inputs')
    for f in fields:
        check(bool(ID.fullmatch(f['id'])) and all(string(f[k]) for k in ('label','unit')),f'{mid}: invalid unit input')
        value=f['value'];status=f['status']
        check(value is None or (num(value) and value>=0),f'{mid}: invalid unit value')
        if 'max' in f:
            check(num(f['max']) and f['max']>=0 and (value is None or value<=f['max']),f'{mid}: invalid unit max')
        if status=='evidence':
            e=emap.get(f.get('evidence_id'));check(e and e.get('metric') and e['metric']['value']==value and e['metric']['unit']==f['unit'] and e['status'] in ('documented','legacy_unreviewed'),f'{mid}: untraceable unit input')
        else:
            check('evidence_id' not in f and ((status=='unknown' and value is None) or (status=='scenario' and value is not None)),f'{mid}: invalid unit input status')
    def expr(x, depth=0):
        check(depth<20,f'{mid}: formula too deeply nested')
        if num(x): return
        if isinstance(x,str):
            check(x in ids,f'{mid}: unknown formula input {x}');return
        check(isinstance(x,list) and len(x)>=3 and x[0] in ('add','sub','mul','div'),f'{mid}: invalid formula')
        check(x[0] not in ('div','sub') or len(x)==3,f'{mid}: bad formula arity')
        for arg in x[1:]:expr(arg,depth+1)
    check(set(spec['formulas'])=={'revenue','variable','quantity','fixed'},f'{mid}: invalid unit formula keys')
    for e in spec['formulas'].values():expr(e)
    for e in spec.get('extra',[]):
        check(string(e['label']) and string(e['unit']),f'{mid}: invalid unit extra');expr(e['formula'])

def validate_model(m, evidence):
    mid=m['id']; check(bool(ID.fullmatch(mid)), f'{mid}: invalid model id')
    for key in ('company','title','industry','region','status','intro','scope'):
        check(string(m[key]), f'{mid}: missing {key}')
    check(all(year(m[k]) for k in ('from','to','reference_year')) and m['from']<=m['reference_year']<=m['to'],f'{mid}: dates')
    sources=m['sources']; sids={s['id'] for s in sources}
    check(len(sids)==len(sources) and bool(sources),f'{mid}: duplicate/missing sources')
    for s in sources:
        check(string(s['id']) and string(s['title']) and string(s['type']) and valid_url(s['url']),f'{mid}: invalid source')
    eids={e['id'] for e in evidence}; check(len(eids)==len(evidence),f'{mid}: duplicate evidence')
    emap={e['id']:e for e in evidence}
    for e in evidence:
        check(e['source_id'] in sids and string(e['claim']) and string(e['locator']) and year(e['year']) and string(e['scope']),f'{mid}: evidence missing source/locator/scope')
        check(e['status'] in ('documented','reconstruction','estimate','legacy_unreviewed'),f'{mid}: invalid evidence status')
        if 'metric' in e:
            v=e['metric'];check(string(v['label']) and num(v['value']) and string(v['unit']),f'{mid}: invalid evidence metric')
    check(set(m['blocks'])==set(KEYS),f'{mid}: expected nine BMC blocks')
    legacy=m.get('research_status')=='legacy_unreviewed'
    for k,b in m['blocks'].items():
        check(isinstance(b['summary'],list) and all(string(x) for x in b['summary']) and string(b['detail']),f'{mid}: invalid block {k}')
        check(set(b['source_ids'])<=sids and set(b.get('evidence_ids',[]))<=eids,f'{mid}: broken references {k}')
        check(b['status'] in ('reconstruction','unknown','documented','estimate'),f'{mid}: block status')
        if not legacy and b['status']!='unknown':
            check(bool(b['evidence_ids']),f'{mid}: missing evidence {k}')
            check(set(b['source_ids'])=={emap[e]['source_id'] for e in b['evidence_ids']},f'{mid}: mismatched sources {k}')
        if b['status']=='unknown': check(not b['metrics'] and not b['source_ids'] and not b.get('evidence_ids'),f'{mid}: unknown block contains evidence')
    for v in m['highlights']+[v for b in m['blocks'].values() for v in b['metrics']]:
        check(num(v['value']) and string(v['label']) and string(v['unit']) and year(v['year']) and string(v['scope']) and v['source_id'] in sids,f'{mid}: invalid metric')
        check(v['status'] in ('documented','estimate','calculated'),f'{mid}: metric status')
        if not legacy:
            e=emap.get(v.get('evidence_id'));check(e and e['source_id']==v['source_id'] and e['year']==v['year'] and e['scope']==v['scope'] and e.get('metric')=={k:v[k] for k in ('label','value','unit')},f'{mid}: metric not traceable')
    if 'unit_economics' in m: validate_unit(m['unit_economics'], emap, mid)
    if 'calculation' in m:
        c=m['calculation'];check(string(c['note']),f'{mid}: missing calculation note')
        if c['kind']=='farm':
            check(num(c['yield_t']) and c['yield_t']>0 and num(c['market_price']) and c['market_price']>0,f'{mid}: bad farm parameters')
            check(c['yield_t']==emap['e2']['metric']['value'] and c['market_price']==emap['e3']['metric']['value'],f'{mid}: farm inputs not traceable')
        elif c['kind']=='ratio':
            check(num(c['numerator']) and num(c['denominator']) and 0<=c['numerator']<=c['denominator'] and c['denominator']>0,f'{mid}: bad ratio')
            check(c['numerator']==emap['e2']['metric']['value'] and c['denominator']==emap['e1']['metric']['value'],f'{mid}: ratio inputs not traceable')
        else: raise ValueError(f'{mid}: unknown calculation type')
    if 'scenario' in m:
        s=m['scenario'];check(s['currency']=='EUR' and num(s['volume']) and s['volume']>0 and string(s['note']),f'{mid}: invalid scenario')
        for k in ('fixed','variable'):
            check(all(string(v['label']) and num(v['value']) and v['value']>=0 for v in s[k]),f'{mid}: invalid scenario inputs')
        check(sum(v['value'] for k in ('fixed','variable') for v in s[k])>0,f'{mid}: empty scenario')

def validate_all():
    cat=read('data/index.json');ids=set(); models=[]
    for entry in cat['models']:
        mid=entry['id'];check(bool(ID.fullmatch(mid)) and mid not in ids, f'duplicate/invalid id: {mid}');ids.add(mid)
        check(entry['path']==f'data/models/{mid}.json',f'{mid}: catalog path')
        m=read(entry['path']);e=read(f'data/evidence/{mid}.json');check(e['model_id']==mid,f'{mid}: evidence model id')
        check(all(entry[k]==m[k] for k in ('id','company','title','industry','from','to')),f'{mid}: catalog mismatch')
        validate_model(m,e['items']);models.append(m)
        print(f'PASS {mid}: 9 BMC blocks, {len(m["sources"])} sources, {len(e["items"])} evidence records')
    check({p.stem for p in (ROOT/'data/models').glob('*.json')}==ids,'uncataloged model file')
    check({p.stem for p in (ROOT/'data/evidence').glob('*.json')}==ids,'uncataloged evidence file')
    dec=read('data/decades.json');check(string(dec['method']),'Missing decade method')
    check([x['decade'] for x in dec['decades']]==list(range(1900,2030,10)),'Decade coverage')
    for r in dec['decades']:
        check(r['status']=='curated_hypothesis' and bool(r['candidates']) and all(string(c) for c in r['candidates']),'Bad decade candidates')
        check(set(r['model_ids'])<=ids,'Unknown decade model reference')
        for mid in r['model_ids']:
            m=next(m for m in models if m['id']==mid);check(m['from']<=r['decade']+9 and m['to']>=r['decade'],'Model outside decade')
        for c in r['context']:
            check(valid_url(c['source']) and string(c['locator']) and string(c['region']) and r['decade']<=c['year']<=r['decade']+9 and c['status']=='documented','Invalid decade evidence')
            if 'sectors' in c:check(len(c['sectors'])==3 and all(num(x) and 0<=x<=100 for x in c['sectors']) and abs(sum(c['sectors'])-100)<.3,'Invalid sector shares')
    print('PASS: 13 decade profiles; model references and sector data validated')
    return models

if __name__=='__main__':
    from evolution_data import compile_evolution
    from impact_data import compile_impact
    try:
        from foundation import foundation
        from normalize_values import reference_data
        atlas = foundation().validate()
        reference_data(atlas)
        print(f'PASS: {len(atlas.observations)} canonical observations and their provenance validated')
        models = validate_all()
        catalog = read('data/index.json')['models']
        impact = compile_impact(catalog)
        evolution = compile_evolution(catalog, impact)
        print(f'PASS: {len(models)} models, {len(impact["industries"])} industries and {len(impact["series"])} economic series validated')
        print(f'PASS: {len(evolution["families"])} families and {len(evolution["transitions"])} transitions validated')
    except (ValueError, KeyError, TypeError, OSError) as exc: sys.exit(f'FAIL: {exc}')

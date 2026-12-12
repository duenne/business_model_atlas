'use strict';
const $=id=>document.getElementById(id), fmt=n=>new Intl.NumberFormat('de-DE',{maximumFractionDigits:3}).format(n), euro=n=>new Intl.NumberFormat('de-DE',{style:'currency',currency:'EUR',maximumFractionDigits:0}).format(n);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const labels={partners:'Schlüsselpartner',activities:'Schlüsselaktivitäten',resources:'Schlüsselressourcen',value:'Wertangebote',relationships:'Kundenbeziehungen',channels:'Kanäle',customers:'Kundensegmente',costs:'Kostenstruktur',revenues:'Einnahmeströme'};
let catalog,decades,model,evidence=[],active=null,tab='canvas',request=0,impactView,evolutionView,mode='models';
const safeUrl=url=>{try{const u=new URL(url);return u.protocol==='https:'?u.href:'#';}catch{return '#';}};
const local=()=>window.ATLAS_DATA;
const buildQuery=new URL(document.currentScript?.src || location.href).search;
async function load(path){if(local())return path==='data/index.json'?local().index:path==='data/decades.json'?local().decades:local().models[path];const r=await fetch(path + buildQuery);if(!r.ok)throw Error(`Daten konnten nicht geladen werden: ${path}`);return r.json();}
function sourceList(ids){return `<div class="sources"><h4>Quellen & Forschungsgrundlage</h4>${ids.map(id=>model.sources.find(s=>s.id===id)).filter(Boolean).map(s=>`<a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.title)} ↗</a><small>${esc(s.type)}</small>`).join('')}</div>`;}
function evidenceList(ids){const rows=ids.map(id=>evidence.find(e=>e.id===id)).filter(Boolean);return `<div class="sources"><h4>Konkrete Evidenzen</h4>${rows.length?rows.map(e=>{const src=model.sources.find(s=>s.id===e.source_id);return `<div class="ev-row"><b>${esc(e.claim)}</b><small>${esc(e.year)} · ${esc(e.scope)} · ${e.status==='legacy_unreviewed'?'Fundstelle noch nicht geprüft':esc(e.status==='documented'?'Dokumentiert (Fundstelle erfasst)':e.status)}</small><small>${esc(e.locator)}</small>${src?`<a href="${esc(safeUrl(src.url))}" target="_blank" rel="noopener noreferrer">${esc(src.title)} ↗</a>`:''}</div>`}).join(''):'<p class="scope">Keine konkreten Belegstellen erfasst.</p>'}</div>`;}
function valuation(row, value = row?.value, unit = row?.unit, year = row?.year) {
    return AtlasNormalization.panel(row?.foundation, {value, unit, year, esc, safeUrl});
}
function metric(m){return `<div class="metric"><small>${esc(m.label)} · ${m.year}</small><strong>${fmt(m.value)} ${esc(m.unit)}</strong><small>${esc(m.scope)} · ${model?.research_status==='legacy_unreviewed'?'Altbestand · Fundstelle offen':esc(m.status==='documented'?'Dokumentiert':m.status)}</small>${valuation(m)}</div>`;}
function opt(v,t,selected=false){return `<option value="${esc(v)}"${selected?' selected':''}>${esc(t)}</option>`;}
function matches(){const y=Number($('year').value);return catalog.models.filter(m=>m.from<=y&&m.to>=y);}
function filterIndustry(){const previous=$('industry').value, industries=[...new Set(matches().map(m=>m.industry))];$('industry').innerHTML=opt('','Alle Branchen')+industries.map(x=>opt(x,x)).join('');if(industries.includes(previous))$('industry').value=previous;filterModel();}
function filterModel(){const previous=$('model').value, a=matches().filter(m=>!$('industry').value||m.industry===$('industry').value);$('model').innerHTML=a.length?a.map(m=>opt(m.id,`${m.company} · ${m.title}`)).join(''):opt('','Keine Daten für dieses Jahr');if(a.some(m=>m.id===previous))$('model').value=previous;$('model').disabled=!a.length;$('result').textContent=`${a.length} Geschäftsmodell${a.length===1?'':'e'} verfügbar`;renderModel();}
function chooseYear(y){$('year').value=y;yearChanged();}
function yearChanged(){drawDecade();$('yearOut').textContent=$('year').value;document.querySelectorAll('.quick button').forEach(b=>b.classList.toggle('active',Number($('year').value)>=Number(b.dataset.from)&&Number($('year').value)<=Number(b.dataset.to)));filterIndustry();if(mode==='impact')impactView?.render();if(mode==='evolution')evolutionView?.render();}
async function renderModel(){const ticket=++request,entry=catalog.models.find(m=>m.id===$('model').value);if(!entry){model=null;$('content').innerHTML='<div class="panel empty"><h2>Noch kein Datensatz für dieses Jahr</h2><p>Diese Lücke ist Teil des Forschungsprojekts. Wählen Sie eine erschlossene Periode oder ergänzen Sie einen Datensatz im Repository.</p></div>';return;}try{if(model?.id!==entry.id){$('content').innerHTML='<div class="panel">Datensatz wird geladen …</div>';const [loaded,ev]=await Promise.all([load(entry.path),load(`data/evidence/${entry.id}.json`)]);if(ticket!==request)return;model=loaded;evidence=ev.items;active=null;tab='canvas';}if(ticket!==request)return;drawModel();}catch(e){if(ticket===request)$('content').textContent=e.message;}}
const tabs={canvas:'Canvas',unit:'Unit Economics',metrics:'Kennzahlen',sources:'Quellen',research:'Forschung',evolution:'Evolution',orientation:'Marktorientierung'};
function fold(title,html){return `<details class="fold"><summary>${esc(title)}</summary>${html}</details>`;}
function drawModel(){const m=model;$('content').innerHTML=`<div class="model-head"><div><div class="eyebrow">${esc(m.region)} · ${m.from}–${m.to} · REFERENZ ${m.reference_year}</div><h2>${esc(m.company)}<span>${esc(m.title)}</span></h2></div><span class="tag">${esc(m.status)}</span></div><details class="model-meta"><summary>Zum Geschäftsmodell und Forschungsstand</summary><p>${esc(m.intro)}</p><p>${esc(m.scope)}</p>${m.research_status==='legacy_unreviewed'?'<p class="notice">Altbestand: genaue Belegstellen noch zu prüfen.</p>':''}</details>${impactView?.modelLinks(m.id) ?? ''}<nav class="model-tabs" aria-label="Geschäftsmodell-Ansicht">${Object.entries(tabs).map(([k,v])=>`<button data-tab="${k}" aria-pressed="${tab===k}">${v}</button>`).join('')}</nav><div id="tabContent"></div>`;document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>selectTab(b.dataset.tab));impactView?.bindLinks($('content'));drawTab();}
function selectTab(t){tab=t;document.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tab===t)));drawTab();}
function drawTab(){const m=model,el=$('tabContent');
if(tab==='evolution'){
    el.innerHTML=evolutionView?.modelEvolution(m.id) ?? '<p class="scope">Entwicklungsdaten konnten nicht geladen werden.</p>';
    evolutionView?.bind(el);
    return;
}
if(tab==='orientation'){
    el.innerHTML='<section class="panel">'+(evolutionView?.orientationView('model',m.id,Number($('year').value)) ?? '<p class="scope">Marktdaten konnten nicht geladen werden.</p>')+'</section>';
    return;
}
if(tab==='canvas'){el.innerHTML=`<div class="workarea${active?' has-detail':''}"><section class="panel canvas"><div class="canvas-title"><h3>Business Model Canvas</h3><span class="scope">Baustein auswählen ↗</span></div><div class="canvas-grid">${Object.keys(labels).map(k=>`<button class="block ${k}${k===active?' active':''}" data-key="${k}" aria-pressed="${k===active}"><b>${labels[k]}</b><span class="items">${esc((m.blocks[k]?.summary||['Noch nicht erschlossen'])[0])}</span><span class="arrow">↗</span></button>`).join('')}</div></section><aside class="panel details" id="details" ${active?'':'hidden'} aria-label="Details zum gewählten Baustein"></aside></div>`;document.querySelectorAll('.block').forEach(b=>b.onclick=()=>{active=b.dataset.key;drawTab();$('detailTitle').focus({preventScroll:true});if(window.innerWidth<=980)$('details').scrollIntoView({block:'nearest'});});if(active)drawDetails();}
else if(tab==='unit')drawUnit();else if(tab==='metrics')el.innerHTML=`<section class="panel"><h3>Kennzahlen · ${m.reference_year}</h3><div class="metrics">${m.highlights.map(metric).join('')}</div>${fold('Weitere Kennzahlen nach BMC-Baustein',Object.entries(m.blocks).filter(([,b])=>b.metrics?.length).map(([k,b])=>`<h4 style="margin-top:12px">${labels[k]}</h4><div class="metrics">${b.metrics.map(metric).join('')}</div>`).join(''))}</section>`;else if(tab==='sources')el.innerHTML=`<section class="panel"><h3>Quellen (${m.sources.length})</h3>${sourceList(m.sources.map(s=>s.id))}${fold(`Evidenzbibliothek (${evidence.length})`,evidenceList(evidence.map(e=>e.id)))}</section>`;else el.innerHTML=`<section class="panel"><h3>Offene Forschungsfragen</h3><ul>${(m.open_questions||[]).map(q=>`<li>${esc(q)}</li>`).join('')}</ul><p class="scope">Quellenbelege und Forschungslücken bleiben sichtbar. Fehlende Daten werden nicht als Null interpretiert.</p></section>`;}
function drawDetails(){const b=model.blocks[active];$('details').innerHTML=`<div class="details-head"><h3 tabindex="-1" id="detailTitle">${labels[active]}</h3><button class="secondary-button" id="closeDetail" aria-label="Details schließen">×</button></div><span class="tag">${b.status==='unknown'?'Noch nicht erschlossen':b.status==='documented'?'Dokumentiert':b.status==='estimate'?'Geschätzt':'Analytische Rekonstruktion'}</span><p>${esc(b.detail)}</p>${fold('Alle Stichpunkte',`<ul>${b.summary.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`)}${b.metrics?.length?fold('Kennzahlen',b.metrics.map(metric).join('')):''}${['costs','revenues'].includes(active)?'<button id="goUnit" class="secondary-button" style="margin-top:12px">Unit Economics öffnen ↗</button>':''}${fold('Evidenz und Quellen',evidenceList(b.evidence_ids||[])+sourceList(b.source_ids||[]))}`;$('closeDetail').onclick=()=>{const old=active;active=null;drawTab();document.querySelector(`[data-key="${old}"]`).focus();};if($('goUnit'))$('goUnit').onclick=()=>selectTab('unit');}
const resultLabels={revenue:'Erlös je Einheit',variable:'Variable Kosten je Einheit',contribution:'Deckungsbeitrag je Einheit',allocated:'Fixkosten je Einheit',full:'Vollkosten je Einheit',result:'Rechnerisches Ergebnis je Einheit',break_even:'Break-even-Menge / Periode'};
let unitValues={};
const unitSessions=new Map();
function drawUnit(){const spec=model.unit_economics,el=$('tabContent');if(!spec){el.innerHTML='<section class="panel"><h3>Unit Economics</h3><p>Für dieses Modell ist noch keine standardisierte Einheitenrechnung hinterlegt.</p></section>';return;}unitValues=unitSessions.get(model.id)||Object.fromEntries(spec.inputs.map(x=>[x.id,x.value]));unitSessions.set(model.id,unitValues);el.innerHTML=`<section class="panel"><div class="unit-header"><div><div class="eyebrow">RECHENMODELL · ${esc(spec.period)}</div><h3>Pro ${esc(spec.unit)}</h3><p class="scope">${esc(spec.description)}</p></div><span class="tag">Szenario / Datenlücken</span></div><div class="unit-grid" aria-live="polite">${['revenue','variable','contribution','full'].map(k=>resultCard(k)).join('')}</div>${fold('Weitere Ergebnisse & Break-even',`<div class="unit-grid">${['allocated','result','break_even'].map(resultCard).join('')}</div><p class="scope">Break-even nur bei positivem Deckungsbeitrag und konstanten Stückkosten; Kapazitätsgrenzen, Steuern und Finanzierung sind nicht berücksichtigt.</p>`)}${spec.extra?.length?`<div class="unit-aux"><h4>Ergänzende Kennzahlen</h4><div class="costrows">${spec.extra.map((x,i)=>`<div><span>${esc(x.label)}</span><b><span id="extra-${i}"></span><small class="extra-status" id="extra-status-${i}"></small></b></div>`).join('')}</div></div>`:''}<details class="fold" id="unitInputs"><summary>Annahmen & Eingaben bearbeiten</summary><div class="unit-inputs">${spec.inputs.map(x=>unitField(x)).join('')}</div><button class="secondary-button" id="unitReset" style="margin-top:12px">Eingaben zurücksetzen</button></details>${fold('Methodik und Grenzen',`<p>Deckungsbeitrag = Erlös − variable Kosten. Vollkosten = variable Kosten + Fixkosten / Menge. Ergebnis = Erlös − Vollkosten. Break-even = Fixkosten / Deckungsbeitrag. Fehlende Werte bleiben unbekannt. Die Szenariorechnung verwendet die ursprüngliche Währung. Bewertungsvergleiche stehen bei den Kennzahlen.</p><p>Dokumentierte Eingaben sind gesperrt. Alle veränderbaren Werte sind Szenarien, keine historischen Schätzungen. Ein aus belegten Werten berechneter Kontextwert ist keine Ist-Unit-Economics-Kennzahl.</p>`)}</section>`;el.querySelectorAll('[data-input]').forEach(input=>input.oninput=()=>{unitValues[input.dataset.input]=input.value!==''&&input.validity.valid&&Number.isFinite(input.valueAsNumber)?input.valueAsNumber:null;updateUnit();});$('unitReset').onclick=()=>{unitSessions.delete(model.id);drawUnit();$('unitInputs').open=true;$('unitReset').focus();};updateUnit();}
function resultCard(k){return `<div class="unit-result" data-result="${k}"><small>${resultLabels[k]}</small><strong id="unit-${k}">—</strong><small id="status-${k}"></small></div>`;}
function unitField(x){const e=evidence.find(e=>e.id===x.evidence_id),s=e&&model.sources.find(s=>s.id===e.source_id);const status=e?(e.status==='legacy_unreviewed'?'Altbestand · ungeprüft':'Dokumentiert'):x.value===null?'Unbekannt · Szenarioeingabe':'Szenario';return `<div class="unit-field"><label for="input-${esc(x.id)}">${esc(x.label)} (${esc(x.unit)})</label><input id="input-${esc(x.id)}" data-input="${esc(x.id)}" type="number" min="0" ${x.max!==undefined?`max="${x.max}"`:''} step="any" value="${unitValues[x.id]??''}" placeholder="Unbekannt" ${e?'readonly':''}><small class="status">${status}</small>${x.note?`<small>${esc(x.note)}</small>`:''}${e?`<small>${e.year} · ${esc(e.scope)} · ${esc(e.locator)} ${s?`<a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">Quelle ↗</a>`:''}</small>`:''}</div>`;}
function formulaStatus(expr,spec){const refs=[];function visit(x){if(typeof x==='string')refs.push(x);else if(Array.isArray(x))x.slice(1).forEach(visit);}visit(expr);const records=refs.map(id=>spec.inputs.find(x=>x.id===id));if(records.some(x=>x.status!=='evidence'))return 'Szenario · berechnet';if(records.some(x=>evidence.find(e=>e.id===x.evidence_id)?.status==='legacy_unreviewed'))return 'Altbestand · ungeprüft';return Array.isArray(expr)?'Berechnet aus dokumentierten Werten':'Dokumentiert';}
function updateUnit(){const spec=model.unit_economics,r=AtlasUnit.calculate(spec,unitValues);Object.entries(resultLabels).forEach(([k])=>{if(!$('unit-'+k))return;const v=r[k];$('unit-'+k).textContent=v===null?'—':fmt(v)+' '+(k==='break_even'?'Einheiten':spec.currency);$('status-'+k).textContent=v===null?'Nicht berechenbar':'Szenario · berechnet';});(spec.extra||[]).forEach((x,i)=>{const v=AtlasUnit.evaluate(x.formula,unitValues);$('extra-'+i).textContent=v===null?'—':fmt(v)+' '+x.unit;$('extra-status-'+i).textContent=v===null?'Nicht berechenbar':formulaStatus(x.formula,spec);});}
function setMode(next) {
    mode = next;
    $('modelView').hidden = mode !== 'models';
    $('decade').hidden = mode !== 'decades';
    $('impactView').hidden = mode !== 'impact';
    $('evolutionView').hidden = mode !== 'evolution';
    for (const [view, id] of Object.entries({models:'modeModels', decades:'modeDecades', impact:'modeImpact', evolution:'modeEvolution'})) {
        $(id).setAttribute('aria-pressed', String(mode === view));
    }
    if (mode === 'impact') {
        if (impactView) impactView.render();
        else $('impactView').textContent = 'Wirtschaftsprofile konnten nicht geladen werden.';
    }
    if (mode === 'evolution') {
        if (evolutionView) evolutionView.render();
        else $('evolutionView').textContent = 'Geschäftsmodellfamilien konnten nicht geladen werden.';
    }
}

async function init() {
    try {
        $('modeModels').onclick = () => setMode('models');
        $('modeDecades').onclick = () => setMode('decades');
        $('modeImpact').onclick = () => setMode('impact');
        $('modeEvolution').onclick = () => setMode('evolution');
        const impact = load('data/impact.json').catch(() => null);
        load('data/manifest.json').then(info => {
            $('atlas-build').textContent = 'Version ' + info.version + (info.commit_sha ? ' · ' + info.commit_sha.slice(0, 8) : '');
        }).catch(() => {});
        const evolution = load('data/evolution.json').catch(() => null);
        [catalog, decades] = await Promise.all([load('data/index.json'), load('data/decades.json')]);
        const years = [1888,1900,1920,1940,1960,1980,2000,2020,2030];
        $('ticks').innerHTML = years.map(y => `<span>${y}</span>`).join('');
        $('quick').innerHTML = catalog.models.map(m => `<button data-from="${m.from}" data-to="${m.to}" data-id="${esc(m.id)}" data-year="${Math.floor((m.from+m.to)/2)}">${m.from}–${m.to} · ${esc(m.company)}</button>`).join('');
        document.querySelectorAll('.quick button').forEach(b => b.addEventListener('click', () => chooseModel(b.dataset.id, Number(b.dataset.year))));
        $('year').addEventListener('input', yearChanged);
        $('industry').addEventListener('change', filterModel);
        $('model').addEventListener('change', renderModel);
        yearChanged();
        const [data, historical] = await Promise.all([impact,evolution]);
        if (data) {
            impactView = AtlasImpact.create(data, {
                element: $('impactView'),
                models: catalog.models,
                year: () => Number($('year').value),
                chooseYear,
                chooseModel,
                setMode,
                esc, safeUrl, fmt, opt, valuation,
                orientationView: (id,y) => evolutionView?.orientationView('industry',id,y),
            });
            if (historical) {
                evolutionView = AtlasEvolution.create(historical, {
                    element: $('evolutionView'),
                    impact: data, labels,
                    year: () => Number($('year').value),
                    chooseYear, chooseModel, setMode,
                    openIndustry: impactView.openProfile,
                    esc, safeUrl, fmt, opt, valuation,
                });
            }
            drawDecade();
            if (model) drawModel();
            if (mode === 'impact') impactView.render();
            if (mode === 'evolution') evolutionView?.render();
        }
    } catch (e) {
        $('content').innerHTML = `<div class="panel empty"><h2>Datensatz nicht erreichbar</h2><p>${esc(e.message)}. Bitte die Website über GitHub Pages oder einen lokalen HTTP-Server öffnen.</p></div>`;
    }
}
function chooseModel(id,y){setMode('models');$('industry').value='';chooseYear(y);if([...$('model').options].some(o=>o.value===id)){$('model').value=id;renderModel();}}
function drawDecade(){const y=Number($('year').value),dec=Math.floor(y/10)*10;const r=decades?.decades.find(x=>x.decade===dec);$('decade').innerHTML=`<div class="eyebrow">WIRTSCHAFTLICHER KONTEXT / DEKADEN</div><div class="quick decade-links">${decades.decades.map(x=>`<button data-decade="${x.decade}" class="${x.decade===dec?'active':''}">${x.decade}er</button>`).join('')}</div>${r?`<h2>${r.decade}er · ${esc(r.title)}</h2>${impactView?.decadeLinks(dec) ?? ''}<details class="fold"><summary>Wie werden prägende Modelle bestimmt?</summary><p class="scope">${esc(decades.method)}</p></details><div class="decade-columns"><div><h4>Prägende Geschäftsmodelle · kuratierte Hypothesen</h4>${r.candidates.map(c=>`<div class="candidate">${esc(c)}</div>`).join('')}<div class="quick">${r.model_ids.map(id=>{const m=catalog.models.find(x=>x.id===id);return m?`<button data-case="${esc(id)}" data-y="${Math.max(m.from,r.decade)}">Canvas: ${esc(m.company)} ↗</button>`:''}).join('')}</div></div><details class="fold"><summary>Belegbare Wirtschaftsstruktur / Kapitaldynamik</summary>${r.context.length?r.context.map(c=>`<div class="ev-row"><b>${esc(c.label)}</b><small>${c.year} · ${esc(c.region)}</small>${c.sectors?`<div class="sectorbar">${c.sectors.map((v,i)=>`<span class="sector${i}" style="width:${v}%"></span>`).join('')}</div><small>${['Landwirtschaft','Produzierendes Gewerbe','Dienstleistungen'].map((l,i)=>`${l}: ${fmt(c.sectors[i])} %`).join(' · ')}</small>`:''}<small>${esc(c.locator)}</small><a href="${esc(safeUrl(c.source))}" target="_blank" rel="noopener noreferrer">Originalquelle ↗</a></div>`).join(''):'<p class="scope">Quantitative Strukturbelege noch nicht erfasst. Kein Ranking.</p>'}</details></div>`:'<p class="scope">Noch keine Dekadenübersicht für diese Zeit.</p>'}`;$('decade').querySelectorAll('[data-decade]').forEach(b=>b.onclick=()=>chooseYear(Number(b.dataset.decade)));$('decade').querySelectorAll('[data-case]').forEach(b=>b.onclick=()=>chooseModel(b.dataset.case,Number(b.dataset.y)));impactView?.bindLinks($('decade'));}
init();

'use strict';

const AtlasEvolution = (() => {
    const lifecycle = {
        emerging:'Entstehend', growing:'Wachsend', mature:'Etabliert', declining:'Rückläufig',
        niche:'Nische', discontinued:'Eingestellt', unknown:'Unbekannt',
    };
    const status = {
        documented:'Dokumentiert', calculated:'Berechnet', reconstructed:'Rekonstruiert',
        estimated:'Geschätzt', hypothetical:'Hypothetisch', unknown:'Unbekannt',
    };
    const market = {local:'Lokal', regional:'Regional', national:'National', international:'International'};
    const relationships = {
        predecessor:'Vorgänger von', successor:'Nachfolger von', evolves_from:'Entwickelt aus',
        competes_with:'Konkurriert mit', substitutes:'Substituiert', coexists_with:'Koexistiert mit',
    };
    const inverse = {
        predecessor:'Nachfolger', successor:'Vorgänger', evolves_from:'Weiterentwicklung', substitutes:'Substituiert durch',
        competes_with:'Konkurriert mit', coexists_with:'Koexistiert mit',
    };
    const drivers = {
        technology:'Technologie', scale:'Skaleneffekte', consumer_behavior:'Konsumentenverhalten',
        regulation:'Regulierung', globalization:'Globalisierung', capital:'Kapitalbedarf', labor_productivity:'Arbeitsproduktivität',
    };
    const measureTitle = {
        cumulative_vehicles:'Kumulierter Produktionsmeilenstein', tractor_power:'Schlepperleistung',
        establishments:'Betriebe', farm_area:'Landwirtschaftlich genutzte Fläche', store_conversions:'Ladenumbauten',
        buyer_concentration:'Konzentration der Beschaffung', online_sales_share:'Online-Umsatzanteil',
        real_gva:'Preisbereinigte Bruttowertschöpfung', employment:'Direkte Erwerbstätigkeit',
        rye_harvest:'Roggenernte', exported_vehicles:'Pkw-Ausfuhren',
        workers_per_establishment:'Beschäftigte je erfasster Einheit', survey_work_hours:'Arbeitsstunden im Monatsbericht',
        gross_wages:'Bruttolöhne und -gehälter', rd:'Forschungsausgaben', list_price:'Historischer Listenpreis',
        gva_per_worker:'Bruttowertschöpfung je Erwerbstätigen', gva_per_hour:'Bruttowertschöpfung je Arbeitsstunde',
        capital_intensity:'Kapitalintensität',
    };
    const usable = new Set(['documented','calculated','reconstructed','estimated']);
    const within = (value, {from,to}) => from <= value && value <= to;
    const clamp = (value,{from,to}) => Math.max(from,Math.min(to,value));

    function canvasDifference(a, b) {
        const normalize = item => item.summary.map(s => s.trim().replace(/\s+/g,' ')).join('\n');
        if (a.status === 'unknown' || b.status === 'unknown') return 'open';
        return normalize(a) === normalize(b) ? 'similar' : 'different';
    }

    function comparable(a,b) {
        return a && b && Number.isFinite(a.value) && Number.isFinite(b.value) &&
            usable.has(a.status) && usable.has(b.status) &&
            ['measure','geography','basis','unit','price_basis','product'].every(key => a[key] && a[key] === b[key]);
    }

    function coordinates(observations) {
        const x = observations?.['export-quota'], y = observations?.['imported-intermediate-share'];
        if (!x || !y || ![x,y].every(row => usable.has(row.status) &&
            Number.isFinite(row.value) && row.value >= 0 && row.value <= 100 && row.unit === '%')) return null;
        if (!['year','geography','basis','product','price_basis'].every(key => x[key] && x[key] === y[key])) return null;
        return {x:x.value,y:y.value,status:x.status === 'estimated' || y.status === 'estimated' ? 'Geschätzt'
            : x.status === 'reconstructed' || y.status === 'reconstructed' ? 'Rekonstruiert' : 'Berechnet'};
    }

    function create(data, options) {
        const {element,year,chooseYear,chooseModel,openIndustry,setMode,labels,esc,fmt,opt,safeUrl,impact,valuation}=options;
        const {families,members,transitions,evidence,sources,orientation,orientation_metrics:metrics}=data;
        const industryById = Object.fromEntries(impact.industries.map(industry => [industry.id,industry]));
        let familyId = 'automobilherstellung';
        let filter = 'all';
        let comparison = {};
        let shown = 'timeline';
        let mapTarget = '';
        let mapLevel = 'all';
        let requestFocus = false;

        const span = ({from,to}) => from === to ? String(from) : `${from}–${to}`;
        const details = (summary,contents) => `<details class="fold"><summary>${esc(summary)}</summary>${contents}</details>`;
        const value = row => row?.value == null ? 'Unbekannt' : `${fmt(row.value)} ${esc(row.unit)}`;
        const button = (attribute,id,label) => `<button class="secondary-button" ${attribute}="${esc(id)}">${esc(label)} ↗</button>`;
        const evidenceTitle = row => measureTitle[row.measure] || metrics[row.measure]?.label || row.definition;

        function sourceEvidence(keys) {
            return keys.map(key => {
                const row = evidence[key], source = sources[row.source_id];
                const units = Number.isFinite(row.value) ? `<small>${value(row)} · ${status[row.status]}</small>` : '';
                const inputs = row.components ? `<small>${esc(row.formula)} · ${esc(row.components)}</small>` : '';
                const basis = row.evidence_ids?.length ? details('Eingangsdaten',sourceEvidence(row.evidence_ids)) : '';
                return `<div class="ev-row"><b>${esc(row.claim || row.definition)}</b>${units}
                    <small>${row.year} · ${esc(row.geography)}${row.price_basis && row.price_basis !== 'none' ? ` · ${esc(row.price_basis)}` : ''}</small>
                    <small>${esc(row.locator)}</small>${row.assumptions ? `<small>${esc(row.assumptions)}</small>` : ''}${inputs}
                    <a href="${esc(safeUrl(source.url))}" target="_blank" rel="noopener noreferrer">${esc(source.title)} ↗</a>${basis}</div>`;
            }).join('');
        }

        function openFamily(id, fromModel) {
            if (!families[id]) return;
            familyId=id;
            filter='all';
            comparison=fromModel ? {left:fromModel} : {};
            shown='timeline';
            requestFocus=true;
            setMode('evolution');
        }

        function bind(container) {
            container.querySelectorAll('[data-family-link]').forEach(control => {
                control.onclick=()=>openFamily(control.dataset.familyLink,control.dataset.familyModel);
            });
            container.querySelectorAll('[data-evolution-model]').forEach(control => {
                control.onclick=()=>{
                    const item=members[control.dataset.evolutionModel];
                    chooseModel(item.model_id, item.reference_year);
                    document.querySelector('#modelView .selection')?.scrollIntoView({block:'nearest'});
                };
            });
            container.querySelectorAll('[data-evolution-industry]').forEach(control => {
                control.onclick=()=>openIndustry(control.dataset.evolutionIndustry,year());
            });
        }

        function lifecyclePanel(member) {
            if (!member.lifecycle.length) return '<p class="scope">Lebenszyklusstatus für diese Version unbekannt.</p>';
            return member.lifecycle.map(row => details(`${lifecycle[row.status]} · ${span(row)} · ${row.geography}`,
                `<p>${esc(row.reason)}</p>${sourceEvidence(row.evidence_ids)}`)).join('');
        }

        function impactLinks(member) {
            return member.impact_links.map(link => `<div class="ev-row">
                ${button('data-evolution-industry',link.id,industryById[link.id].title)}
                <small>${esc(link.note)}</small></div>`).join('');
        }

        function relationPanel(member) {
            const related = transitions.filter(edge=>edge.source===member.model_id||edge.target===member.model_id);
            return related.map(edge => {
                const outgoing=edge.source===member.model_id;
                const id=outgoing?edge.target:edge.source;
                const label=(outgoing?relationships:inverse)[edge.relation];
                return details(`${label} · ${members[id].title}`, `<p>${esc(edge.note)}</p>
                    <small>${span(edge)} · ${esc(edge.geography)} · ${status[edge.status]}</small>
                    <p class="scope">${edge.drivers.map(key=>drivers[key]).join(' · ')}</p>
                    ${sourceEvidence(edge.evidence_ids)}${button('data-evolution-model',id,members[id].title)}`);
            }).join('');
        }

        function modelEvolution(id) {
            const member = members[id];
            if (!member) return '<section class="panel"><p>Für dieses Modell ist noch keine Geschäftsmodellfamilie erfasst.</p></section>';
            const family = families[member.family_id];
            return `<section class="panel evolution-panel"><h3>${esc(family.title)}</h3>
                <p class="scope">${member.kind==='typology'?'Typisiertes Geschäftsmodell':'Konkreter Unternehmensfall'} · ${member.research_stage==='draft'?'Forschungsentwurf':'Historischer Anker'}</p>
                <button class="secondary-button" data-family-link="${esc(family.id)}" data-family-model="${esc(id)}">Entwicklungslinie und Vergleich ↗</button>
                ${lifecyclePanel(member)}${relationPanel(member)}
                ${impactLinks(member)}
                ${member.indicators.length ? details('Historische Kennzahlen und Abgrenzung',sourceEvidence(member.indicators)) : ''}
            </section>`;
        }

        function orientationTitle(profile) {
            if (profile.target_type==='industry') return industryById[profile.target_id].title;
            return members[profile.target_id]?.title || profile.target_id;
        }

        function orientationView(type,id,y) {
            const profile=orientation[`${type}/${id}`];
            if (!profile) return '<p class="scope">Für diesen Geltungsbereich ist noch kein Marktorientierungsprofil erschlossen.</p>';
            const values=profile.annual[y]||{};
            const qualitative=profile.qualitative.filter(row=>within(y,row));
            const kinds={goods:'Waren',services:'Dienstleistungen',mixed:'Waren und Dienstleistungen',
                intermediates:'Vorleistungen',final_products:'Endprodukte'};
            const rows=Object.entries(metrics).map(([key, spec])=>{
                const observed=values[key];
                const assessments=qualitative.filter(item=>item.metric===key);
                const label=observed ? value(observed) : assessments.length
                    ? assessments.map(row=>market[row.category]||'Qualitativ eingeordnet').join(' · ') : 'Unbekannt';
                const quantitative=observed?.value == null ? '' : `<div class="ev-row">
                    <p>${esc(observed.definition)}</p>
                    <small>${status[observed.status]} · ${observed.year} · ${esc(observed.geography)}
                        ${observed.product ? ` · ${kinds[observed.product]}` : ''}</small>${sourceEvidence(observed.evidence_ids)}</div>`;
                const text=assessments.map(row=>`<div class="ev-row"><p>${esc(row.text)}</p>
                    <small>Qualitative Einordnung · ${status[row.status]} · ${span(row)}</small>
                    ${sourceEvidence(row.evidence_ids)}</div>`).join('');
                return `<details class="impact-row"><summary><span>${esc(spec.label)}</span><strong>${label}</strong></summary>
                    ${quantitative}${text}${quantitative||text?'':'<p class="scope">Für dieses Jahr ist keine kompatible Beobachtung erfasst.</p>'}
                </details>`;
            });
            return `<div class="evolution-orientation"><h3>Marktorientierung · ${y}</h3>
                <p>${esc(profile.definition)}</p><p class="scope">${esc(profile.geography)} · ${span(profile)}</p>
                ${rows.join('')}</div>`;
        }

        function matchesFilter(member,y) {
            if (filter==='historical') return member.to<y;
            if (filter==='active') return member.lifecycle.some(row=>within(y,row) &&
                ['emerging','growing','mature','niche'].includes(row.status));
            if (filter==='declining') return member.lifecycle.some(row=>within(y,row)&&row.status==='declining');
            if (filter==='substituted') return transitions.some(edge=>edge.relation==='substitutes' &&
                edge.target===member.model_id && edge.status!=='unknown' && edge.from<=y);
            return true;
        }

        function lifecycleChart(rows,years) {
            const records=rows.flatMap(m=>m.lifecycle.map(row=>({row,m})));
            if (!records.length) return '';
            const duration=years.to-years.from+1;
            return details('Lebenszyklusdiagramm · belegte Zeiträume',
                `<div class="evolution-axis"><span>${years.from}</span><span>${years.to}</span></div>
                <ul class="evolution-lifecycle">${records.map(({row,m})=>`<li>
                    <b>${esc(m.title)}</b>
                    <div class="evolution-lifebar" aria-hidden="true"><span style="inset-inline-start:${(row.from-years.from)/duration*100}%;width:${(row.to-row.from+1)/duration*100}%"></span></div>
                    ${details(`${lifecycle[row.status]} · ${span(row)} · ${row.geography}`,`<p>${esc(row.reason)}</p>${sourceEvidence(row.evidence_ids)}`)}</li>`).join('')}</ul>`);
        }

        function timeline(rows,years) {
            const y=year(), current=clamp(y,years);
            return `<label class="evolution-year" for="family-year">Jahr in der Familie <output id="family-year-out" for="family-year">${current}</output></label>
                <input id="family-year" type="range" min="${years.from}" max="${years.to}" value="${current}">
                <div class="evolution-axis"><span>${years.from}</span><span>${years.to}</span></div>
                ${y!==current?`<p class="scope">Das Atlas-Jahr ${y} liegt außerhalb dieser Entwicklungslinie.</p>`:''}
                <label class="impact-field evolution-filter">Lebenszyklus und Zeitbezug<select id="family-filter">${[
                    ['all','Alle Versionen'],['historical','Historisch vor dem Referenzjahr'],['active','Belegte aktive Phase im Referenzjahr'],
                    ['declining','Belegter Rückgang im Referenzjahr'],['substituted','Belegte Substitution bis zum Referenzjahr'],
                ].map(([key,label])=>opt(key,label,key===filter)).join('')}</select></label>
                <ol class="evolution-timeline">${rows.map(m=>`<li${within(y,m)?' class="in-period"':''}>
                    <div><small>${span(m)} · ${esc(m.region)}</small><h3>${esc(m.title)}</h3>
                    <small>${m.kind==='case'?'Unternehmensfall':'Typisierung'} · ${m.research_stage==='anchor'?'Historischer Anker':'Forschungsentwurf'}</small></div>
                    ${button('data-evolution-model',m.model_id,'Canvas öffnen')}
                    ${details('Lebenszyklus und Übergänge',lifecyclePanel(m)+relationPanel(m))}
                </li>`).join('')}</ol>
                ${rows.length?lifecycleChart(rows,years):'<p class="scope">Für diesen Filter sind keine passenden Phasen belegt.</p>'}`;
        }

        function compareIndicators(a,b) {
            const left=a.indicators.map(id=>evidence[id]), right=b.indicators.map(id=>evidence[id]);
            const pairs=left.flatMap(row=>right.filter(other=>comparable(row,other)).map(other=>[row,other]));
            const sharedRows=pairs.map(([previous,next])=>`<div class="ev-row">
                <b>${esc(evidenceTitle(previous))}</b><small>${previous.year} · ${value(previous)} → ${next.year} · ${value(next)}</small>
                ${previous.year!==next.year?`<small>${previous.foundation?.basis === 'nominal' ? 'Nominale Differenz' : 'Differenz'} ${fmt(next.value-previous.value)} ${esc(previous.unit)}</small>`:''}
                ${details('Quellen und Bezugsgrößen',sourceEvidence([previous.id,next.id]))}</div>`).join('');
            const perSide=(heading,items)=>`<div><h4>${esc(heading)}</h4>${items.length
                ? items.map(row=>details(`${evidenceTitle(row)} · ${row.year} · ${value(row)}`,sourceEvidence([row.id])+ (valuation?.(row) ?? ''))).join('')
                : '<p class="scope">Keine Kennzahlen erfasst.</p>'}</div>`;
            return `<section><h3>Quantitative Kennzahlen</h3>${sharedRows ||
                '<p class="notice">Für diese Auswahl gibt es keine Kennzahlen mit gleicher Einheit, Preisbasis, Statistik und Gebietsabgrenzung.</p>'}
                <div class="evolution-pair">${perSide(a.title,left)}${perSide(b.title,right)}</div></section>`;
        }

        function renderCompare(rows) {
            const a=rows.find(m=>m.model_id===comparison.left)||rows[0];
            const otherRows=rows.filter(m=>m!==a);
            const b=otherRows.find(m=>m.model_id===comparison.right)||otherRows[0];
            const field=(id,label,pool,selected)=>`<label class="impact-field">${label}<select id="${id}">
                ${pool.map(m=>opt(m.model_id,`${span(m)} · ${m.title}`,m===selected)).join('')}</select></label>`;
            const badges={different:'Geänderte Beschreibung',similar:'Gleiche Beschreibung',open:'Datenlücke'};
            return `<div class="evolution-pair">${field('compare-canvas-left','Erste Canvas-Version',rows,a)}
                ${field('compare-canvas-right','Zweite Canvas-Version',otherRows,b)}</div>
                <p class="scope">Die Gegenüberstellung hebt Unterschiede in den erfassten Bausteinen hervor. Veränderungen innerhalb einer typisierten Darstellung brauchen eine eigene historische Einordnung.</p>
                <div class="canvas-comparison">${Object.entries(labels).map(([key,label])=>{
                    const sa=a.canvas[key],sb=b.canvas[key],difference=canvasDifference(sa,sb);
                    const bullets=part=>`<ul>${part.summary.map(text=>`<li>${esc(text)}</li>`).join('')}</ul>`;
                    return `<section class="canvas-comparison-row ${difference}"><h4>${label} <small>${badges[difference]}</small></h4>
                        <div class="evolution-pair">${bullets(sa)}${bullets(sb)}</div></section>`;
                }).join('')}</div>${compareIndicators(a,b)}`;
        }

        function renderMap() {
            const y=year();
            const profiles=Object.entries(orientation).filter(([,p])=>mapLevel==='all'||p.target_type===mapLevel);
            const points=profiles.map(([key,p])=>({key,p,coords:coordinates(p.annual[y])})).filter(item=>item.coords);
            const active=points.find(p=>p.key===mapTarget)||points[0];
            const qualitative=profiles.filter(([key,p])=>!points.some(point=>point.key===key)&&p.qualitative.some(row=>within(y,row)));
            return `<section><h3>Economic Orientation Map · ${y}</h3>
                <p class="scope">Die Achsen zeigen echte Exporte relativ zur Produktion und importierte Vorleistungen relativ zum Vorleistungsverbrauch. Nur Profile mit kompatiblen Werten für beide Achsen erhalten einen Marker.</p>
                <label class="impact-field evolution-filter">Beobachtungsebene<select id="orientation-level">
                    ${[['all','Alle'],['industry','Branchen'],['model','Geschäftsmodelle']].map(([key,label])=>opt(key,label,key===mapLevel)).join('')}</select></label>
                ${points.length?`<div class="orientation-chart">
                    <div class="orientation-axis-y">Importierte Vorleistungen · %</div><div class="orientation-plane" aria-label="Exportquote und Anteil importierter Vorleistungen">
                    <span class="orientation-y-max" aria-hidden="true">100</span><span class="orientation-y-min" aria-hidden="true">0</span>
                    ${points.map(({key,p,coords})=>`<button class="orientation-dot" data-map-target="${esc(key)}" aria-pressed="${key===active.key}"
                        aria-label="${esc(orientationTitle(p))}, ${fmt(coords.x)} % Exportquote, ${fmt(coords.y)} % importierte Vorleistungen"
                        style="--orientation-x:${coords.x}%;--orientation-y:${coords.y}%"><span></span></button>`).join('')}
                    </div><div class="orientation-axis-x"><span>0</span><strong>Exportquote · %</strong><span>100</span></div></div>
                    <div class="ev-row"><b>${esc(orientationTitle(active.p))}</b>
                    <small>${fmt(active.coords.x)} % Exportquote · ${fmt(active.coords.y)} % importierte Vorleistungen · ${active.coords.status}</small>
                    ${active.p.target_type==='industry'?button('data-evolution-industry',active.p.target_id,'Economic Impact Profile öffnen'):''}</div>
                    ${details('Kennzahlen und Quellen zur Auswahl',orientationView(active.p.target_type,active.p.target_id,y))}
                    `:'<p class="notice">Für diese Ebene und dieses Jahr sind keine gemeinsamen Achsenwerte erschlossen.</p>'}
                <h4>Qualitative Einordnungen</h4>
                ${qualitative.map(([,p])=>details(orientationTitle(p),orientationView(p.target_type,p.target_id,y))).join('') ||
                    '<p class="scope">Für die Auswahl liegen keine qualitativen Einordnungen vor.</p>'}</section>`;
        }

        function render() {
            const family=families[familyId];
            const rows=family.members.map(m=>members[m.model_id]).sort((a,b)=>a.from-b.from);
            const years={from:Math.min(...rows.map(m=>m.from)),to:Math.max(...rows.map(m=>m.to))};
            const y=year();
            const content=shown==='timeline'?timeline(rows.filter(m=>matchesFilter(m,y)),years)
                :shown==='compare'?renderCompare(rows):renderMap();
            element.innerHTML=`<section class="panel evolution-panel">
                <label class="impact-field evolution-filter">Geschäftsmodellfamilie<select id="family-choice">
                ${Object.values(families).map(f=>opt(f.id,f.title,f.id===familyId)).join('')}</select></label>
                <h2 tabindex="-1">${esc(family.title)}</h2><p>${esc(family.description)}</p>
                <nav aria-label="Ansichten der Geschäftsmodellfamilie" class="model-tabs evolution-tabs">
                    ${[['timeline','Zeitstrahl'],['compare','Canvas vergleichen'],['map','Marktorientierung']].map(([id,label])=>
                        `<button data-family-tab="${id}" aria-pressed="${shown===id}">${label}</button>`).join('')}</nav>
                ${content}</section>`;
            bind(element);
            const recalc = (selector,update) => {
                const control=element.querySelector(selector);
                if (control) control.onchange=()=>{
                    update(control.value);
                    render();
                    element.querySelector(selector)?.focus({preventScroll:true});
                };
            };
            recalc('#family-choice',id=>{familyId=id;comparison={};filter='all';});
            recalc('#family-filter',value=>{filter=value;});
            recalc('#compare-canvas-left',id=>{comparison.left=id;if(comparison.right===id)comparison.right=null;});
            recalc('#compare-canvas-right',id=>{comparison.right=id;});
            recalc('#orientation-level',level=>{mapLevel=level;mapTarget='';});
            const slider=element.querySelector('#family-year');
            if (slider) {
                slider.oninput=()=>{element.querySelector('#family-year-out').textContent=slider.value;};
                slider.onchange=()=>{
                    chooseYear(Number(slider.value));
                    element.querySelector('#family-year')?.focus({preventScroll:true});
                };
            }
            element.querySelectorAll('[data-family-tab]').forEach(button=>{
                button.onclick=()=>{
                    shown=button.dataset.familyTab;
                    render();
                    element.querySelector(`[data-family-tab="${shown}"]`).focus({preventScroll:true});
                };
            });
            element.querySelectorAll('[data-map-target]').forEach(button=>{
                button.onclick=()=>{
                    mapTarget=button.dataset.mapTarget;
                    render();
                    [...element.querySelectorAll('[data-map-target]')].find(item=>item.dataset.mapTarget===mapTarget)?.focus({preventScroll:true});
                };
            });
            if (requestFocus) {
                requestFocus=false;
                element.querySelector('h2').focus({preventScroll:true});
                element.scrollIntoView({block:'nearest'});
            }
        }
        return {render,modelEvolution,orientationView,bind};
    }

    return {create,canvasDifference,comparable,coordinates};
})();
if (typeof module !== 'undefined' && module.exports) module.exports = AtlasEvolution;

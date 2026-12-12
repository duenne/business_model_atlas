'use strict';

const AtlasImpact = (() => {
    const tabs = {
        overview: 'Übersicht',
        employment: 'Beschäftigung',
        value: 'Wertschöpfung',
        fiscal: 'Staatsfinanzen und Sozialversicherung',
        capital: 'Investitionen und Innovation',
        environment: 'Umwelt',
        orientation: 'Marktorientierung',
        sources: 'Quellen',
    };
    const states = {
        documented: 'Dokumentiert', calculated: 'Berechnet', reconstructed: 'Rekonstruiert',
        estimated: 'Geschätzt', hypothetical: 'Hypothetisch', unknown: 'Unbekannt',
    };
    const themes = {
        prevalence: 'Wirtschaftliche Verbreitung', innovation: 'Innovationswirkung', capital: 'Kapitaldynamik',
    };
    const inPeriod = (profile, year) => year >= profile.from && year <= profile.to;
    const clampYear = (year, from, to) => Math.max(from, Math.min(year, to));
    const decadeOf = year => Math.floor(year / 10) * 10;
    const decadeLabel = decade => `${decade}–${Number(decade) + 9}`;
    const compatible = (a, b) => a && b &&
        ['geography', 'comparison', 'concept', 'unit', 'kind', 'price_basis'].every(field => a[field] === b[field]) &&
        Boolean(a.comparison);

    function calculateFiscal(values, contributionKeys, evaluate) {
        const valid = Object.fromEntries(['payroll', 'wage_tax', ...contributionKeys].map(key => {
            const value = values[key];
            const allowed = Number.isFinite(value) && value >= 0 && (key === 'payroll' || value <= 100);
            return [key, allowed ? value : null];
        }));
        const ratio = key => ['mul', 'payroll', ['div', key, 100]];
        const employer = contributionKeys.filter(key => key.startsWith('employer_'));
        const employee = contributionKeys.filter(key => key.startsWith('employee_'));
        const total = keys => ['add', ...keys.map(ratio)];
        return {
            ...Object.fromEntries(['wage_tax', ...contributionKeys].map(key => [key, evaluate(ratio(key), valid)])),
            employer_total: evaluate(total(employer), valid),
            employee_total: evaluate(total(employee), valid),
            total: evaluate(total(['wage_tax', ...contributionKeys]), valid),
        };
    }

    function create(data, options) {
        const {element, models, year, chooseYear, chooseModel, setMode, esc, safeUrl, fmt, opt, valuation, orientationView} = options;
        const profiles = [...data.industries, ...data.economies];
        const profileIndex = new Map(profiles.map(profile => [profile.id, profile]));
        const modelIndex = new Map(models.map(model => [model.id, model]));
        const {metrics, series, sources} = data;
        let view = 'industry';
        let selected = 'de-auto-2010';
        let tab = 'overview';
        let comparison = {};
        const scenario = {};
        const seriesFor = profile => profile.series_ids.map(id => series[id]);
        const metricSeries = (profile, metric) => seriesFor(profile).find(s => s.metric === metric);
        const fold = (label, body) => `<details class="fold"><summary>${esc(label)}</summary>${body}</details>`;
        const format = (value, unit) => value == null ? '—' : `${fmt(value)} ${esc(unit)}`;
        const period = profile => `${profile.from}–${profile.to}`;
        const available = (kind, y) => kind === 'industry'
            ? data.industries.filter(profile => inPeriod(profile, y))
            : data.economies.filter(profile => profile.decades[decadeOf(y)]);
        const sourceLink = id => {
            const source = sources[id];
            return source ? `<a href="${esc(safeUrl(source.url))}" target="_blank" rel="noopener noreferrer">${esc(source.title)} ↗</a>` : '';
        };

        function profileLink(id, label, y) {
            return `<button class="secondary-button" data-impact-profile="${esc(id)}" data-impact-year="${y}">${esc(label)} ↗</button>`;
        }

        function openProfile(id, y) {
            const profile = profileIndex.get(id);
            if (!profile) return;
            view = profile.economy_id ? 'industry' : 'economy';
            selected = id;
            tab = 'overview';
            chooseYear(clampYear(y, profile.from, profile.to));
            setMode('impact');
            focusHeading();
        }

        function focusHeading() {
            element.querySelector('h2')?.focus({preventScroll: true});
            element.scrollIntoView({block: 'nearest'});
        }

        function modelLinks(id) {
            const links = data.industries.flatMap(profile => profile.model_links.filter(link => link.id === id)
                .map(link => ({profile, link})));
            if (!links.length) return '';
            return fold('Branchenprofil im Wirtschaftskontext', links.map(({profile, link}) =>
                `<div class="ev-row">${profileLink(profile.id, profile.title, year())}<small>${esc(link.note)}</small></div>`).join(''));
        }

        function decadeLinks(decade) {
            const economies = data.economies.filter(profile => profile.decades[decade]);
            if (!economies.length) return '';
            const links = countries => countries.map(p => profileLink(p.id, p.title, Math.min(p.to, decade + 9))).join('');
            const industries = data.industries.filter(profile => profile.decades[decade]);
            return `<section class="impact-links" aria-label="Wirtschaftsprofile der Dekade">
                <div class="quick">${links(economies)}${links(industries)}</div></section>`;
        }

        function bindLinks(container) {
            container.querySelectorAll('[data-impact-profile]').forEach(button => {
                button.onclick = () => openProfile(button.dataset.impactProfile, Number(button.dataset.impactYear));
            });
            container.querySelectorAll('[data-impact-model]').forEach(button => {
                button.onclick = () => {
                    const model = modelIndex.get(button.dataset.impactModel);
                    chooseModel(model.id, clampYear(year(), model.from, model.to));
                    document.querySelector('#modelView .model-head, #modelView .selection')?.scrollIntoView({block: 'nearest'});
                };
            });
        }

        function point(profile, metric, y) {
            const raw = metricSeries(profile, metric);
            if (raw) return {raw, row: raw.observations[y]};
            return {row: profile.derived[y]?.[metric]};
        }

        function card(profile, metric, y) {
            const spec = metrics[metric];
            const {row} = point(profile, metric, y);
            return `<div class="metric impact-card"><small>${esc(spec.label)}</small>
                <strong>${format(row?.value, spec.unit)}</strong>
                <small>${row?.value == null ? 'Unbekannt' : states[row.status]} · ${y}</small></div>`;
        }

        function definition(raw, row, y) {
            if (!raw) return '';
            const note = [row?.flag && `Quellkennzeichen ${row.flag}`, row?.note, row?.assumptions, row?.range_note]
                .filter(Boolean).map(s => `<small>${esc(s)}</small>`).join('');
            const bounds = row?.range ? `<small>Bandbreite ${format(row.range[0], raw.unit)} bis ${format(row.range[1], raw.unit)}</small>` : '';
            const method = row?.method_sources?.map(id => sourceLink(id)).join(' · ') || '';
            return `<div class="impact-definition"><small>${esc(raw.definition)}</small>
                <small>${esc(raw.geography)} · ${y} · ${esc(raw.unit)}</small>
                <small>${esc(row?.locator || raw.locator)}</small>${note}${bounds}
                ${sourceLink(row?.source_id || raw.source_id)}${method ? `<small>${method}</small>` : ''}</div>`;
        }

        function derivedEvidence(metric, row) {
            const spec = metrics[metric].derived;
            if (!spec) return '';
            const evidence = row?.evidence_ids?.map(id => {
                const [seriesId, referenceYear] = id.split(':');
                const raw = series[seriesId];
                return `<div class="ev-row"><b>${esc(metrics[raw.metric].label)}</b>${definition(raw, raw.observations[referenceYear], referenceYear)}</div>`;
            }).join('') || '';
            return `<p>${esc(spec.formula)}</p>${row?.reason ? `<p class="scope">${esc(row.reason)}</p>` : ''}${evidence}`;
        }

        function metricDetail(profile, metric, y) {
            const spec = metrics[metric];
            const {raw, row} = point(profile, metric, y);
            const value = row?.value == null ? 'Unbekannt' : format(row.value, spec.unit);
            return `<details class="impact-row"><summary><span>${esc(spec.label)}</span><strong>${value}</strong></summary>
                ${raw ? definition(raw, row, y) : derivedEvidence(metric, row) || '<p class="scope">Für diese Abgrenzung wurde noch keine Reihe erschlossen.</p>'}
                ${raw ? valuation?.(row, row?.value, raw.unit, y) ?? '' : ''}
                ${row?.status && row.value != null ? `<small class="scope">${states[row.status]}</small>` : ''}
            </details>`;
        }

        function chart(points, unit) {
            const values = points.map(p => p.value).filter(Number.isFinite);
            if (!values.length) return '<p class="scope">Keine Werte für dieses Diagramm verfügbar.</p>';
            const min = Math.min(0, ...values), max = Math.max(0, ...values), span = max - min || 1;
            return `<ul class="impact-chart" aria-label="Balkendiagramm in ${esc(unit)}">${points.map(p => {
                const width = p.value == null ? 0 : Math.abs(p.value) / span * 100;
                const start = p.value < 0 ? (p.value - min) / span : -min / span;
                const estimate = p.status === 'estimated' ? ' · geschätzt' : '';
                return `<li><span>${esc(p.label)}</span><span class="impact-bar-track" aria-hidden="true">
                    <span class="impact-bar" style="inset-inline-start:${start * 100}%;width:${width}%"></span></span>
                    <strong>${p.value == null ? 'Unbekannt' : format(p.value, unit)}${estimate}</strong></li>`;
            }).join('')}</ul>`;
        }

        function trend(profile, y) {
            const raw = profile.highlights.map(metric => metricSeries(profile, metric)).find(s => s &&
                (view !== 'economy' || Object.keys(s.observations).some(year => decadeOf(year) === decadeOf(y))));
            if (!raw) return '';
            const points = Object.entries(raw.observations).filter(([yr]) => view !== 'economy' || decadeOf(yr) === decadeOf(y))
                .map(([label, row]) => ({label, ...row}));
            return fold(`Jahresverlauf · ${metrics[raw.metric].label}`, chart(points, raw.unit));
        }

        function summaryRows(profile, decade) {
            const summaries = profile.decades[decade];
            if (!summaries) return '';
            return seriesFor(profile).map(raw => {
                const s = summaries[raw.metric];
                if (!s.annual_count) return '';
                const status = s.includes_estimates ? ' · enthält Schätzwerte' : '';
                const totals = [
                    ['Jahresdurchschnitt', s.average, raw.unit],
                    ['Beschäftigungsjahre', s.employment_years, 'Personenjahre'],
                    ['Kumuliert für erfasste Jahre', s.total, raw.unit],
                    ['Bestand zum Ende der Dekade', s.end_stock, raw.unit],
                ].filter(([, value]) => value != null);
                if (!totals.length) return `<div class="ev-row"><b>${esc(metrics[raw.metric].label)}</b>
                    <small>${s.official_volume ? 'Amtlich verkettete Jahreswerte' : 'Stichtagswerte'} in ${s.years.join(', ')} · keine Hochrechnung auf die Dekade</small></div>`;
                return `<div class="ev-row"><b>${esc(metrics[raw.metric].label)}</b>
                    <small>${s.annual_count}/10 Jahre · ${esc(s.years.join(', '))}${status}</small>
                    ${totals.map(([label, value, unit]) => `<small>${label} · ${format(value, unit)}</small>`).join('')}
                </div>`;
            }).join('');
        }

        function overview(profile, y) {
            const macro = Boolean(profile.themes);
            const related = macro
                ? data.industries.filter(p => p.economy_id === profile.id && p.decades[decadeOf(y)])
                    .map(p => profileLink(p.id, p.title, y)).join('')
                : profile.model_links.map(link => {
                    const m = modelIndex.get(link.id);
                    return `<div class="ev-row"><button class="secondary-button" data-impact-model="${esc(m.id)}">
                        ${esc(m.company)} · ${m.from}–${m.to} ↗</button><small>${esc(link.note)}</small></div>`;
                }).join('');
            const topicRows = macro ? Object.entries(profile.themes).map(([key, text]) =>
                `<div class="ev-row"><b>${themes[key]}</b><small>${esc(text)}</small></div>`).join('') : '';
            return `<div class="impact-cards">${profile.highlights.map(metric => card(profile, metric, y)).join('')}</div>
                ${trend(profile, y)}
                ${fold(`Verdichtung ${decadeLabel(decadeOf(y))}`, summaryRows(profile, decadeOf(y)) ||
                    '<p class="scope">Für diese Dekade sind keine aggregierbaren Beobachtungen erfasst.</p>')}
                ${topicRows ? fold('Verbreitung, Innovation und Kapitaldynamik', topicRows) : ''}
                ${related ? `<section class="impact-related"><h3>${macro ? 'Erschlossene Branchen' : 'Geschäftsmodelle'}</h3>
                    <div class="${macro ? 'quick' : 'impact-model-links'}">${related}</div></section>` : ''}`;
        }

        function sourcePanel(profile, y) {
            return `<h3>Evidenzbibliothek · ${y}</h3>${seriesFor(profile).map(raw => metricDetail(profile, raw.metric, y)).join('')}
                ${fold('Quellen für offene Fragen', profile.research_sources.map(id =>
                    `<div class="ev-row">${sourceLink(id)}<small>${esc(sources[id].publisher)}</small></div>`).join(''))}
                ${fold('Offene Forschungsfragen', `<ul>${profile.questions.map(q => `<li>${esc(q)}</li>`).join('')}</ul>`)}`;
        }

        function fiscalCalculator(profile, y) {
            const fields = [['payroll', 'Bruttoentgeltsumme (Mio. EUR)'], ['wage_tax', 'Effektive Lohnsteuerquote (%)'],
                ...data.fiscal_scenario.contributions.map(key => [key, `${metrics[key].label} (%)`])];
            const resultLabels = {
                wage_tax: 'Lohnsteuer', employer_total: 'Sozialversicherung · Arbeitgeber',
                employee_total: 'Sozialversicherung · Arbeitnehmer', total: 'Lohnsteuer und Beiträge gesamt',
            };
            const input = ([key, label]) => `<label class="impact-field">${esc(label)}
                <input type="number" step="any" min="0" ${key === 'payroll' ? '' : 'max="100"'}
                    data-fiscal-input="${key}" value="${scenario[key] ?? ''}" placeholder="Unbekannt"></label>`;
            const wages = point(profile, 'gross_wages', y).row?.value;
            return `<details class="fold" id="fiscal-scenario"><summary>Fiskalisches Szenario berechnen</summary>
                <p class="scope">Alle eingegebenen Quoten sind hypothetische effektive Quoten auf die gesamte Bruttoentgeltsumme. Für empirische Schätzungen müssen Entgeltverteilung, Beitragsbemessungsgrenzen, Versicherungsstatus, Arbeitgeberanteile und Steuerrecht des Bezugsjahrs belegt werden.</p>
                <div class="impact-inputs">${fields.slice(0, 2).map(input).join('')}</div>
                ${wages == null ? '' : `<button class="secondary-button" data-use-payroll="${wages}">Bruttoentgeltsumme ${y} einsetzen</button>`}
                ${fold('Effektive Sozialversicherungsquoten nach Versicherungszweig', `<div class="impact-inputs">${fields.slice(2).map(input).join('')}</div>`)}
                <div class="impact-cards" aria-live="polite">${Object.entries(resultLabels).map(([key, label]) =>
                    `<div class="metric impact-card"><small>${label}</small><strong data-fiscal-output="${key}">—</strong><small>Hypothetisches Szenario</small></div>`).join('')}</div>
                ${fold('Einzelbeiträge', data.fiscal_scenario.contributions.map(key =>
                    `<div class="ev-row"><b>${esc(metrics[key].label)}</b><span data-fiscal-output="${key}">—</span></div>`).join(''))}
            </details>`;
        }

        function bindScenario() {
            const update = () => {
                const results = calculateFiscal(scenario, data.fiscal_scenario.contributions, AtlasUnit.evaluate);
                element.querySelectorAll('[data-fiscal-output]').forEach(output => {
                    output.innerHTML = format(results[output.dataset.fiscalOutput], 'Mio. EUR');
                });
            };
            element.querySelectorAll('[data-fiscal-input]').forEach(input => {
                input.oninput = () => {
                    scenario[input.dataset.fiscalInput] = input.validity.valid && Number.isFinite(input.valueAsNumber)
                        ? input.valueAsNumber : null;
                    update();
                };
            });
            const payroll = element.querySelector('[data-use-payroll]');
            if (payroll) payroll.onclick = () => {
                const input = element.querySelector('[data-fiscal-input="payroll"]');
                input.value = payroll.dataset.usePayroll;
                input.oninput();
                input.focus();
            };
            update();
        }

        function renderComparison(y) {
            const temporal = comparison.type === 'decades';
            const annual = available('industry', y);
            const optionsForLeft = temporal ? data.industries.filter(p => inPeriod(p, y) ||
                data.industries.some(q => q.family === p.family && inPeriod(q, y))) : annual;
            const left = optionsForLeft.find(p => p.id === comparison.left) || optionsForLeft[0];
            const firstDecade = left?.decades[decadeOf(y)] ? decadeOf(y) : Number(Object.keys(left?.decades || {})[0]);
            const rightOptions = !left ? [] : temporal
                ? data.industries.filter(p => p.family === left.family)
                    .flatMap(p => Object.keys(p.decades).map(d => ({profile: p, decade: Number(d), id: `${p.id}:${d}`})))
                    .filter(p => p.id !== `${left.id}:${firstDecade}`)
                : annual.filter(p => p.id !== left.id).map(p => ({profile: p, id: p.id}));
            const right = rightOptions.find(p => p.id === comparison.right) || rightOptions[0];
            const metricIds = [...new Set([left, right?.profile].filter(Boolean).flatMap(p => seriesFor(p).map(s => s.metric)))];
            const metric = metricIds.includes(comparison.metric) ? comparison.metric
                : metricIds.find(k => k === 'employment') || metricIds[0];

            let results = '<p class="scope">Wähle im Zeitstrahl ein Jahr mit zwei Branchenprofilen oder verfügbaren Dekaden derselben Branche.</p>';
            if (left && right && metric) {
                const a = metricSeries(left, metric), b = metricSeries(right.profile, metric);
                const firstName = temporal ? `${left.title} · ${decadeLabel(firstDecade)}` : left.title;
                const secondName = temporal ? `${right.profile.title} · ${decadeLabel(right.decade)}` : right.profile.title;
                const pick = (profile, raw, d, label) => {
                    const row = raw?.observations[y];
                    if (!temporal) return {label, value: row?.value, status: row?.status, details: raw?.definition, row};
                    const s = profile.decades[d]?.[metric];
                    const snapshotYear = raw?.kind === 'point' && s?.annual_count === 1 ? s.years[0] : null;
                    const snapshot = snapshotYear ? raw.observations[snapshotYear].value : null;
                    const value = s?.average ?? s?.total ?? s?.end_stock ?? snapshot;
                    const coverage = snapshotYear ? `Stichtag ${snapshotYear}` : `${s?.annual_count ?? 0}/10 Jahre`;
                    return {label, value, status: s?.includes_estimates ? 'estimated' : undefined,
                        details: s ? `${coverage} · ${raw?.definition || ''}` : raw?.definition};
                };
                const points = [pick(left, a, firstDecade, firstName), pick(right.profile, b, right.decade, secondName)];
                const commensurate = compatible(a, b) &&
                    (!temporal || [left.decades[firstDecade]?.[metric], right.profile.decades[right.decade]?.[metric]]
                        .every(s => s?.annual_count === 10)) &&
                    !(temporal && a.price_basis === 'current');
                results = `<div class="impact-compare-results">${points.map(p =>
                    `<div class="metric"><small>${esc(p.label)}</small><strong>${format(p.value, metrics[metric].unit)}</strong>
                    <small>${esc(p.details || 'Keine vergleichbare Beobachtung erschlossen.')}</small>
                    ${p.status === 'estimated' ? '<small>Enthält Schätzwerte</small>' : ''}${valuation?.(p.row,p.value,metrics[metric].unit,y) ?? ''}</div>`).join('')}</div>
                    ${commensurate ? chart(points, metrics[metric].unit)
                        : '<p class="notice">Eingeschränkte Vergleichbarkeit durch Gebietsstand, Erhebungskonzept, Preisbasis oder Jahresabdeckung. Die Einzelwerte stehen zur Einordnung nebeneinander.</p>'}`;
            }
            return `<h2 tabindex="-1">Branchen vergleichen</h2><p class="scope">Referenz ${temporal ? decadeLabel(decadeOf(y)) : y} · steuerbar über den Zeitstrahl</p>
                <div class="impact-inputs">
                    <label class="impact-field">Vergleichstyp<select data-compare="type">
                        <option value="annual" ${temporal ? '' : 'selected'}>Zwei Branchen im selben Jahr</option>
                        <option value="decades" ${temporal ? 'selected' : ''}>Dieselbe Branche über Dekaden</option></select></label>
                    <label class="impact-field">Erstes Profil<select data-compare="left">${optionsForLeft.map(p => opt(p.id, p.title, p === left)).join('')}</select></label>
                    <label class="impact-field">Vergleichsprofil<select data-compare="right">${rightOptions.map(p =>
                        opt(p.id, temporal ? `${p.profile.title} · ${decadeLabel(p.decade)}` : p.profile.title, p === right)).join('')}</select></label>
                    <label class="impact-field">Kennzahl<select data-compare="metric">${metricIds.map(k => opt(k, metrics[k].label, k === metric)).join('')}</select></label>
                </div>${results}`;
        }

        function render() {
            const y = year();
            const profilesForYear = available(view, y);
            const profile = profilesForYear.find(p => p.id === selected) || profilesForYear[0];
            if (profile) selected = profile.id;
            const current = view === 'compare' ? renderComparison(y) : profile ? renderProfile(profile, y) : renderEmpty(y);
            element.innerHTML = `<nav class="model-tabs impact-nav" aria-label="Wirtschaftliche Analyseebene">
                ${[['industry','Branchen'],['economy','Volkswirtschaft'],['compare','Vergleich']].map(([key, label]) =>
                    `<button data-impact-view="${key}" aria-pressed="${view === key}">${label}</button>`).join('')}
                </nav><section class="panel impact-panel">${current}</section>`;
            element.querySelectorAll('[data-impact-view]').forEach(button => {
                button.onclick = () => {
                    if (button.dataset.impactView === 'compare' && view === 'industry') comparison.left = selected;
                    view = button.dataset.impactView;
                    tab = 'overview';
                    render();
                    element.querySelector(`[data-impact-view="${view}"]`).focus();
                };
            });
            if (view === 'compare') bindComparison(y);
            if (profile && view !== 'compare') {
                const select = element.querySelector('#impact-profile');
                select.value = profile.id;
                select.onchange = () => {
                    selected = select.value;
                    tab = 'overview';
                    render();
                    element.querySelector('#impact-profile').focus();
                };
                element.querySelectorAll('[data-impact-tab]').forEach(button => {
                    button.onclick = () => {
                        tab = button.dataset.impactTab;
                        render();
                        element.querySelector(`[data-impact-tab="${tab}"]`).focus();
                    };
                });
                bindScenario();
            }
            bindLinks(element);
        }

        function bindComparison(y) {
            const controls = Object.fromEntries([...element.querySelectorAll('[data-compare]')]
                .map(control => [control.dataset.compare, control]));
            const temporal = controls.type.value === 'decades';
            for (const [key, control] of Object.entries(controls)) {
                control.disabled = control.options.length === 0;
                control.onchange = () => {
                    comparison = Object.fromEntries(Object.entries(controls).map(([name, select]) => [name, select.value]));
                    if (key === 'left' || key === 'type') delete comparison.right;
                    const left = profileIndex.get(comparison.left);
                    if (temporal && key === 'left' && left && !inPeriod(left, y)) chooseYear(left.to);
                    render();
                    element.querySelector(`[data-compare="${key}"]`)?.focus();
                };
            }
        }

        function renderEmpty(y) {
            const pool = view === 'economy' ? data.economies : data.industries;
            return `<h2 tabindex="-1">Keine Profile für ${y}</h2><p class="scope">Im Zeitstrahl ein erfasstes Jahr wählen oder zu einem Profil springen.</p>
                <div class="quick">${pool.map(p => profileLink(p.id, `${p.title} · ${period(p)}`, p.to)).join('')}</div>`;
        }

        function renderProfile(profile, y) {
            const macro = Boolean(profile.themes);
            const economy = profileIndex.get(profile.economy_id);
            const tabsForProfile = macro
                ? ['overview','employment','value','sources']
                : Object.keys(tabs);
            const details = tab === 'overview' ? overview(profile, y) : tab === 'sources' ? sourcePanel(profile, y)
                : tab === 'orientation' ? orientationView?.(profile.id,y)
                : Object.entries(metrics).filter(([key, m]) => m.tab === tab &&
                    (!macro || metricSeries(profile, m.derived?.inputs[0] || key)))
                    .map(([key]) => metricDetail(profile, key, y)).join('');
            return `<div class="impact-toolbar"><label class="impact-field" for="impact-profile">${macro ? 'Volkswirtschaft' : 'Branchenprofil'}
                <select id="impact-profile">${available(view, y).map(p => opt(p.id, p.title)).join('')}</select></label>
                ${economy ? profileLink(economy.id, `${economy.title} · ${decadeLabel(decadeOf(y))}`, y) : ''}</div>
                <div class="impact-profile-head"><div class="eyebrow">${esc(profile.geography)} · ${macro ? decadeLabel(decadeOf(y)) : period(profile)}</div>
                <h2 tabindex="-1">${esc(profile.title)}</h2><p>${esc(profile.description)}</p></div>
                ${fold('Gebietsstand, statistische Abgrenzung und Vergleichbarkeit',
                    `<p><b>${esc(profile.territory)}</b> · ${esc(profile.classification)}</p>${profile.notes.map(note =>
                        `<p class="scope">${esc(note)}</p>`).join('')}`)}
                <nav class="model-tabs impact-tabs" aria-label="Wirtschaftsprofil-Register">${tabsForProfile.map(key =>
                    `<button data-impact-tab="${key}" aria-pressed="${tab === key}">${tabs[key]}</button>`).join('')}</nav>
                <div class="impact-tab-body">${tab === 'fiscal' ? fiscalCalculator(profile, y) : ''}
                ${details || '<p class="scope">Für dieses Register sind keine Reihen erschlossen.</p>'}</div>`;
        }

        return {render, modelLinks, decadeLinks, bindLinks, openProfile};
    }

    return {create, calculateFiscal, compatible};
})();

if (typeof module !== 'undefined' && module.exports) module.exports = AtlasImpact;

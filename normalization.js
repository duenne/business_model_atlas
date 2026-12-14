'use strict';

const AtlasNormalization = (() => {
    const bases = {
        nominal: 'Nominaler Originalwert', unspecified: 'Preisbasis unbekannt', official_volume: 'Amtlich verkettetes Volumen',
        'current-basic-prices': 'Jeweilige Herstellungspreise', 'current-customs-cif-fob': 'Jeweilige Zollwerte (CIF/FOB)',
        'current-replacement': 'Jeweilige Wiederbeschaffungspreise',
    };
    const states = {
        documented: 'Dokumentiert', calculated: 'Berechnet', estimated: 'Geschätzt',
        reconstructed: 'Rekonstruiert', hypothetical: 'Szenario', unknown: 'Unbekannt',
    };

    function displayDecimal(value, precision) {
        if (value == null) return 'Unbekannt';
        const number = Number(value);
        if (!Number.isFinite(number)) return value;
        return new Intl.NumberFormat('de-DE', precision ? {maximumSignificantDigits: precision} : {maximumFractionDigits: 3}).format(number);
    }

    function panel(record, {value, unit, year, esc, safeUrl}) {
        if (!record?.methods.length) return '';
        const methods = record.methods.filter(mode => mode.method !== 'official_volume');
        const base = bases[record.basis] ?? record.basis;
        const buttons = methods.map((mode, i) =>
            `<option value="${i}"${mode.value == null ? ' disabled' : ''}>${esc(mode.label)}${mode.targetYear ? ' · ' + mode.targetYear : ''}</option>`).join('');
        const restriction = methods.filter(mode => mode.value == null).map(mode =>
            `<small class="scope">${esc(mode.reason)}</small>`).join('');
        const outputs = methods.map((mode, i) => mode.value == null ? '' :
            `<div data-valuation-result="${i}" hidden><strong>${displayDecimal(mode.value, mode.precision)} ${esc(mode.unit)}</strong>
            <small>${esc(states[mode.status])} · Preisstand ${mode.targetYear ?? 'am Umstellungstag'}</small>
            ${mode.range ? `<small>Bandbreite ${displayDecimal(mode.range[0], mode.precision)}–${displayDecimal(mode.range[1], mode.precision)} ${esc(mode.unit)}</small>` : ''}
            ${mode.uncertainty ? `<small>${esc(mode.uncertainty)}</small>` : ''}
            ${mode.sources.map(s => `<small><a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.label)} ↗</a> · ${esc(s.edition)} · ${esc(s.locator)}</small>`).join('')}</div>`).join('');
        return `<details class="fold atlas-valuation"><summary>Originalwert und Vergleichswert</summary>
            ${methods.length ? `<label class="impact-field">Bewertungsmethode <select data-valuation-select>
                <option value="original">Originalwert</option>${buttons}</select></label>` : ''}
            <div class="atlas-valuation-values" aria-live="polite">
                <div data-valuation-result="original"><strong>${value == null ? 'Unbekannt' : displayDecimal(value) + ' ' + esc(unit)}</strong>
                    <small>${esc(base)} · ${esc(year)}${record.methods[0].method === 'official_volume' ? ` · Referenzjahr ${record.methods[0].targetYear}` : ''}
                    · ${esc(record.legacyStatus === 'legacy_unreviewed' ? 'Altbestand · Prüfung offen' : states[record.status])}</small></div>
                ${outputs}
            </div>${restriction}</details>`;
    }

    if (typeof document !== 'undefined') {
        document.addEventListener('change', event => {
            if (!event.target.matches('[data-valuation-select]')) return;
            const selected = event.target.value;
            event.target.closest('.atlas-valuation').querySelectorAll('[data-valuation-result]').forEach(row => {
                row.hidden = row.dataset.valuationResult !== selected;
            });
        });
    }
    return {panel, displayDecimal};
})();

if (typeof module !== 'undefined' && module.exports) module.exports = AtlasNormalization;

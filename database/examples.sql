-- 1. Originalpreis, Fundstelle und Kaufkraft des Beobachtungsjahrs 1901.
SELECT DISTINCT o.start_year, o.value_decimal AS original, o.currency_id, p.locator,
       n.value_decimal AS purchasing_power_eur_per_tonne, n.target_year, rv.year AS reference_factor_year,
       rv.value_decimal AS reference_factor, rv.locator AS reference_locator
FROM profile_observation_links l JOIN v_current_observations o ON o.id=l.observation_id
JOIN v_observation_provenance p ON p.revision_id=o.revision_id
JOIN v_normalized_values n ON n.input_revision_id=o.revision_id
JOIN normalization_inputs ni ON ni.normalization_id=n.id JOIN reference_values rv ON rv.id=ni.reference_value_id
WHERE l.profile_subject_id='sub:model:kleinbauer-1900' AND o.metric_id='metric:commodity_wholesale_price';

-- 2. Die Quoten verwenden REAL zur Exploration. Die Abgrenzung der Kulturen,
-- Feuchtigkeit und Gebietsstände lässt keine belastbare historische Differenz zu.
SELECT geography_id, start_year, value_decimal AS published_yield, 'Roggen im Deutschen Reich' AS scope,
       'Abweichender Gebietsstand und Kulturumfang' AS comparison_warning
FROM v_current_observations
WHERE id='obs:kleinbauer-1900:e2'
UNION ALL
SELECT h.geography_id, h.start_year, printf('%.4f',CAST(h.value_decimal AS REAL)/CAST(a.value_decimal AS REAL)),
       'Roggen und Wintermenggetreide, EU-Standardfeuchtigkeit · approximativ',
       'Abweichender Gebietsstand und Kulturumfang'
FROM v_industry_annual_metrics h JOIN v_industry_annual_metrics a
ON a.subject_id=h.subject_id AND a.period_id=h.period_id AND a.reporting_basis=h.reporting_basis
WHERE h.metric_id='metric:rye_harvest' AND a.metric_id='metric:rye_area' AND CAST(a.value_decimal AS REAL)>0
AND h.subject_id='sub:industry:de-agrar-2010' AND h.start_year=2010 AND h.value_decimal IS NOT NULL;

-- 3. Jahreswerte und Dekadenbeschäftigung, mit getrennten Preisbasen.
SELECT start_year, metric_id, value_decimal, unit_id, price_basis, reference_year
FROM v_industry_annual_metrics
WHERE subject_id='sub:industry:de-auto-2010' AND start_year BETWEEN 2010 AND 2019
AND metric_id IN ('metric:employment_persons','metric:gross_value_added','metric:real_gva')
ORDER BY start_year,metric_id;

SELECT * FROM v_industry_decade_employment_approximate
WHERE subject_id='sub:industry:de-auto-2010' AND decade=2010;

-- 4. Die Exportquote nutzt AAMNE-Zellen desselben Berichtskreises und Jahres.
SELECT n.value_decimal AS export_quota, d.input_position, o.metric_id, o.value_decimal AS component, o.reporting_basis
FROM v_current_observations n JOIN derivation_inputs d ON d.output_revision_id=n.revision_id
JOIN v_current_observations o ON o.revision_id=d.input_revision_id
WHERE n.id='obs:derived:orientation:de-auto-orientation:export-quota:2019'
ORDER BY d.input_position;

-- 5. Alle Versionen und ihre Originalfundstellen, auch nach Ablösung.
SELECT p.* FROM v_observation_provenance p WHERE release_id='rel:kleinbauer-1900:handbuch:v6'
ORDER BY observation_id, revision_no, evidence_id;

-- 6. Offene Werte und Referenzfaktoren nach Modellfamilie bzw. Branchenkontext.
SELECT f.family_id, m.subject_id, m.start_year, m.metric_id, m.kind, m.reason
FROM v_missing_data m LEFT JOIN v_family_evolution f ON f.model_id=m.subject_id
ORDER BY f.family_id, m.subject_id, m.start_year, m.metric_id;

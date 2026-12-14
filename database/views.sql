CREATE VIEW v_current_observations AS
SELECT o.*, p.start_year, p.end_year_exclusive, p.granularity, s.label AS subject_label,
       m.label AS metric_label, sc.basis AS reporting_basis, sc.definition AS scope_definition,
       r.id AS revision_id, r.value_decimal, r.unit_id, r.currency_id, r.price_basis, r.reference_year, r.status,
       r.range_low, r.range_high, r.legacy_status, r.review_status, r.method_note
FROM observations o
JOIN observation_revisions r ON r.observation_id = o.id AND r.superseded_at IS NULL
JOIN periods p ON p.id=o.period_id JOIN subjects s ON s.id=o.subject_id
JOIN scopes sc ON sc.id=o.scope_id JOIN metrics m ON m.id=o.metric_id;

CREATE VIEW v_observation_provenance AS
SELECT o.id AS observation_id, r.id AS revision_id, r.revision_no, r.value_decimal, oe.role, e.id AS evidence_id,
       e.locator, e.claim, e.review_status AS evidence_review_status, sr.id AS release_id, sr.edition, sr.retrieved_at,
       s.id AS source_id, s.title, sr.url
FROM observations o JOIN observation_revisions r ON r.observation_id=o.id
JOIN observation_evidence oe ON oe.revision_id=r.id JOIN evidence e ON e.id=oe.evidence_id
JOIN source_releases sr ON sr.id=e.release_id JOIN sources s ON s.id=sr.source_id;

CREATE VIEW v_normalized_values AS
SELECT r.observation_id, n.*, m.label AS method_label, m.formula
FROM normalizations n JOIN observation_revisions r ON r.id=n.input_revision_id JOIN methods m ON m.id=n.method_id;

CREATE VIEW v_family_evolution AS
SELECT f.id AS family_id, f.title AS family_title, b.subject_id AS model_id, b.legacy_id, s.label,
       fm.research_stage, b.kind, p.start_year, p.end_year_exclusive, b.reference_year, b.geography_id
FROM family_members fm JOIN business_model_families f ON f.id=fm.family_id
JOIN business_model_versions b ON b.subject_id=fm.model_id JOIN subjects s ON s.id=b.subject_id
JOIN periods p ON p.id=b.period_id;

CREATE VIEW v_industry_annual_metrics AS
SELECT o.*, i.economy_id, i.classification_id
FROM v_current_observations o JOIN industry_profiles i ON i.subject_id=o.subject_id
WHERE o.granularity='year' AND o.end_year_exclusive=o.start_year+1;

CREATE VIEW v_missing_data AS
SELECT o.id AS observation_id, o.subject_id, o.metric_id, o.start_year, o.geography_id,
       CASE WHEN o.value_decimal IS NULL THEN 'missing_observation' ELSE 'migration' END AS kind,
       COALESCE(o.migration_note, o.method_note, 'Originalwert unbekannt') AS reason
FROM v_current_observations o WHERE o.value_decimal IS NULL OR o.migration_note IS NOT NULL
UNION ALL
SELECT o.id, o.subject_id, o.metric_id, o.start_year, o.geography_id, n.method_id, n.reason
FROM v_current_observations o JOIN normalizations n ON n.input_revision_id=o.revision_id
WHERE n.value_decimal IS NULL AND o.value_decimal IS NOT NULL;

CREATE VIEW v_comparison_eligible AS
SELECT o.*, CASE WHEN status IN ('estimated','reconstructed') THEN 'qualified'
                 WHEN price_basis IN ('nominal','current-basic-prices','current-customs-cif-fob','current-replacement')
                 THEN 'qualified_nominal' ELSE 'comparable_with_matching_dimensions' END AS comparison_status
FROM v_current_observations o
WHERE value_decimal IS NOT NULL AND start_year IS NOT NULL AND price_basis <> 'unspecified'
  AND status <> 'hypothetical' AND review_status <> 'rejected' AND COALESCE(legacy_status,'') <> 'legacy_unreviewed';

-- This optional view uses REAL for exploratory averages only. Decimal values remain available above.
CREATE VIEW v_industry_decade_employment_approximate AS
SELECT subject_id, geography_id, scope_id, (start_year / 10) * 10 AS decade, count(*) AS annual_count, 10 AS expected_years,
       avg(CAST(value_decimal AS REAL)) AS employment_average_approx, sum(CAST(value_decimal AS REAL)) AS person_years_approx
FROM v_industry_annual_metrics JOIN scopes ON scopes.id=v_industry_annual_metrics.scope_id
WHERE metric_id='metric:employment_persons' AND measurement_kind='annual_average' AND value_decimal IS NOT NULL
  AND status <> 'hypothetical' AND review_status <> 'rejected'
GROUP BY subject_id, geography_id, scope_id, (start_year / 10) * 10;

-- Published Unit Economics specifications carry this gap without a synthetic zero or metric classification.
CREATE VIEW v_unit_economics_gaps AS
SELECT model_id AS subject_id, id AS input_id, label, unit, note
FROM unit_economics_inputs WHERE status='unknown' AND observation_id IS NULL AND scenario_value_decimal IS NULL;

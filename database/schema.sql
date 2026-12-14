PRAGMA foreign_keys = ON;
PRAGMA user_version = 7;

CREATE TABLE geographies (id TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL);
CREATE TABLE periods (
    id TEXT PRIMARY KEY NOT NULL, start_year INTEGER, end_year_exclusive INTEGER, granularity TEXT NOT NULL,
    CHECK ((start_year IS NULL AND end_year_exclusive IS NULL) OR
           (start_year IS NOT NULL AND end_year_exclusive IS NOT NULL AND start_year < end_year_exclusive))
);
CREATE TABLE industry_classifications (id TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL, system TEXT, version TEXT, code TEXT);
CREATE TABLE scopes (
    id TEXT PRIMARY KEY NOT NULL, basis TEXT, definition TEXT NOT NULL, measurement_kind TEXT,
    product TEXT, classification_id TEXT REFERENCES industry_classifications(id), details_json TEXT NOT NULL
);
CREATE TABLE currencies (
    id TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL, iso_code TEXT, area TEXT NOT NULL, valid_from TEXT, valid_to TEXT
);
CREATE TABLE units (id TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL, dimension TEXT NOT NULL, scale_decimal TEXT NOT NULL, denominator TEXT);
CREATE TABLE subjects (
    id TEXT PRIMARY KEY NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('organization','model','industry','economy','market','context')),
    label TEXT NOT NULL
);
CREATE TABLE metrics (
    id TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL, definition TEXT NOT NULL, dimension TEXT NOT NULL,
    measurement_kind TEXT NOT NULL, aggregation_rule TEXT NOT NULL, normalization_policy TEXT NOT NULL,
    comparison_requirements_json TEXT NOT NULL, definition_version INTEGER NOT NULL
);
CREATE TABLE metric_units (
    metric_id TEXT NOT NULL REFERENCES metrics(id), unit_id TEXT NOT NULL REFERENCES units(id), PRIMARY KEY (metric_id, unit_id)
);
CREATE TABLE sources (id TEXT PRIMARY KEY NOT NULL, title TEXT NOT NULL, publisher TEXT, type TEXT, url TEXT NOT NULL);
CREATE TABLE source_releases (
    id TEXT PRIMARY KEY NOT NULL, source_id TEXT NOT NULL REFERENCES sources(id), edition TEXT, published_at TEXT,
    retrieved_at TEXT, url TEXT NOT NULL, license TEXT, content_hash TEXT
);
CREATE INDEX source_releases_source ON source_releases(source_id);
CREATE TABLE evidence (
    id TEXT PRIMARY KEY NOT NULL, release_id TEXT NOT NULL REFERENCES source_releases(id),
    locator TEXT NOT NULL, claim TEXT NOT NULL, status TEXT NOT NULL, review_status TEXT NOT NULL, original_json TEXT NOT NULL
);
CREATE INDEX evidence_release ON evidence(release_id);
CREATE TABLE observations (
    id TEXT PRIMARY KEY NOT NULL, subject_id TEXT NOT NULL REFERENCES subjects(id), metric_id TEXT NOT NULL REFERENCES metrics(id),
    period_id TEXT NOT NULL REFERENCES periods(id), geography_id TEXT NOT NULL REFERENCES geographies(id),
    scope_id TEXT NOT NULL REFERENCES scopes(id), migration_note TEXT
);
CREATE INDEX observations_lookup ON observations(subject_id, metric_id, period_id, geography_id);
CREATE TABLE observation_revisions (
    id TEXT PRIMARY KEY NOT NULL, observation_id TEXT NOT NULL REFERENCES observations(id), revision_no INTEGER NOT NULL CHECK (revision_no > 0),
    value_decimal TEXT, unit_id TEXT NOT NULL REFERENCES units(id), currency_id TEXT REFERENCES currencies(id), price_basis TEXT NOT NULL,
    reference_year INTEGER, status TEXT NOT NULL CHECK (status IN ('documented','calculated','reconstructed','estimated','hypothetical','unknown')),
    legacy_status TEXT, range_low TEXT, range_high TEXT, method_note TEXT,
    review_status TEXT NOT NULL CHECK (review_status IN ('pending','verified','rejected','superseded')),
    recorded_at TEXT, superseded_at TEXT, UNIQUE (observation_id, revision_no),
    CHECK ((status = 'unknown') = (value_decimal IS NULL)),
    CHECK ((range_low IS NULL) = (range_high IS NULL)),
    CHECK (superseded_at IS NULL OR recorded_at IS NULL OR recorded_at < superseded_at)
);
CREATE UNIQUE INDEX one_active_revision ON observation_revisions(observation_id) WHERE superseded_at IS NULL;
CREATE TABLE observation_evidence (
    revision_id TEXT NOT NULL REFERENCES observation_revisions(id), evidence_id TEXT NOT NULL REFERENCES evidence(id),
    role TEXT NOT NULL CHECK (role IN ('supports','contradicts','context')), PRIMARY KEY (revision_id,evidence_id,role)
);
CREATE INDEX observation_evidence_reverse ON observation_evidence(evidence_id, revision_id);
CREATE TABLE derivation_inputs (
    output_revision_id TEXT NOT NULL REFERENCES observation_revisions(id), input_revision_id TEXT NOT NULL REFERENCES observation_revisions(id),
    input_position INTEGER NOT NULL CHECK (input_position >= 0), PRIMARY KEY (output_revision_id,input_position),
    CHECK (output_revision_id <> input_revision_id)
);

CREATE TABLE organizations (subject_id TEXT PRIMARY KEY NOT NULL REFERENCES subjects(id), name TEXT NOT NULL);
CREATE TABLE markets (subject_id TEXT PRIMARY KEY NOT NULL REFERENCES subjects(id), definition TEXT NOT NULL);
CREATE TABLE economy_profiles (
    subject_id TEXT PRIMARY KEY NOT NULL REFERENCES subjects(id), geography_id TEXT NOT NULL REFERENCES geographies(id),
    period_id TEXT NOT NULL REFERENCES periods(id), classification_id TEXT NOT NULL REFERENCES industry_classifications(id)
);
CREATE TABLE industry_profiles (
    subject_id TEXT PRIMARY KEY NOT NULL REFERENCES subjects(id), geography_id TEXT NOT NULL REFERENCES geographies(id),
    period_id TEXT NOT NULL REFERENCES periods(id), classification_id TEXT NOT NULL REFERENCES industry_classifications(id),
    economy_id TEXT REFERENCES economy_profiles(subject_id)
);
CREATE TABLE business_model_families (id TEXT PRIMARY KEY NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL);
CREATE TABLE business_model_versions (
    subject_id TEXT PRIMARY KEY NOT NULL REFERENCES subjects(id), legacy_id TEXT NOT NULL UNIQUE,
    organization_id TEXT REFERENCES organizations(subject_id), kind TEXT CHECK (kind IN ('case','typology')),
    period_id TEXT NOT NULL REFERENCES periods(id), geography_id TEXT NOT NULL REFERENCES geographies(id),
    reference_year INTEGER NOT NULL, description TEXT NOT NULL
);
CREATE TABLE family_members (
    family_id TEXT NOT NULL REFERENCES business_model_families(id), model_id TEXT NOT NULL REFERENCES business_model_versions(subject_id),
    research_stage TEXT NOT NULL, PRIMARY KEY (family_id,model_id)
);
CREATE TABLE model_industry_links (
    id TEXT PRIMARY KEY NOT NULL, model_id TEXT NOT NULL REFERENCES business_model_versions(subject_id),
    industry_id TEXT NOT NULL REFERENCES industry_profiles(subject_id), relationship TEXT NOT NULL, note TEXT NOT NULL
);
CREATE TABLE bmc_blocks (
    id TEXT PRIMARY KEY NOT NULL, model_id TEXT NOT NULL REFERENCES business_model_versions(subject_id), block_type TEXT NOT NULL,
    summary_json TEXT NOT NULL, detail TEXT NOT NULL, status TEXT NOT NULL, UNIQUE (model_id,block_type)
);
CREATE TABLE bmc_evidence (
    block_id TEXT NOT NULL REFERENCES bmc_blocks(id), evidence_id TEXT NOT NULL REFERENCES evidence(id), PRIMARY KEY (block_id,evidence_id)
);
CREATE TABLE transitions (
    id TEXT PRIMARY KEY NOT NULL, source_model_id TEXT NOT NULL REFERENCES business_model_versions(subject_id),
    target_model_id TEXT NOT NULL REFERENCES business_model_versions(subject_id), relationship TEXT NOT NULL,
    period_id TEXT NOT NULL REFERENCES periods(id), geography_id TEXT NOT NULL REFERENCES geographies(id),
    status TEXT NOT NULL, drivers_json TEXT NOT NULL, note TEXT NOT NULL, CHECK (source_model_id <> target_model_id)
);
CREATE TABLE transition_evidence (
    transition_id TEXT NOT NULL REFERENCES transitions(id), evidence_id TEXT NOT NULL REFERENCES evidence(id), PRIMARY KEY (transition_id,evidence_id)
);
CREATE TABLE lifecycle_assessments (
    id TEXT PRIMARY KEY NOT NULL, model_id TEXT NOT NULL REFERENCES business_model_versions(subject_id),
    period_id TEXT NOT NULL REFERENCES periods(id), geography_id TEXT NOT NULL REFERENCES geographies(id), status TEXT NOT NULL, reason TEXT NOT NULL
);
CREATE TABLE lifecycle_evidence (
    assessment_id TEXT NOT NULL REFERENCES lifecycle_assessments(id), evidence_id TEXT NOT NULL REFERENCES evidence(id),
    PRIMARY KEY (assessment_id,evidence_id)
);
CREATE TABLE unit_economics_specs (
    model_id TEXT PRIMARY KEY NOT NULL REFERENCES business_model_versions(subject_id), unit TEXT NOT NULL,
    currency_label TEXT NOT NULL, period_label TEXT NOT NULL, description TEXT NOT NULL, formulas_json TEXT NOT NULL, extra_json TEXT NOT NULL
);
CREATE TABLE unit_economics_inputs (
    id TEXT PRIMARY KEY NOT NULL, model_id TEXT NOT NULL REFERENCES unit_economics_specs(model_id),
    observation_id TEXT REFERENCES observations(id), label TEXT NOT NULL, unit TEXT NOT NULL, status TEXT NOT NULL,
    scenario_value_decimal TEXT, note TEXT, CHECK (observation_id IS NULL OR scenario_value_decimal IS NULL)
);
CREATE TABLE profile_observation_links (
    profile_subject_id TEXT NOT NULL REFERENCES subjects(id), observation_id TEXT NOT NULL REFERENCES observations(id),
    role TEXT NOT NULL, PRIMARY KEY (profile_subject_id,observation_id,role)
);
CREATE TABLE orientation_profiles (
    id TEXT PRIMARY KEY NOT NULL, subject_id TEXT NOT NULL UNIQUE REFERENCES subjects(id), definition TEXT NOT NULL,
    period_id TEXT NOT NULL REFERENCES periods(id), geography_id TEXT NOT NULL REFERENCES geographies(id)
);
CREATE TABLE orientation_assessments (
    id TEXT PRIMARY KEY NOT NULL, profile_id TEXT NOT NULL REFERENCES orientation_profiles(id), metric_id TEXT NOT NULL REFERENCES metrics(id),
    period_id TEXT NOT NULL REFERENCES periods(id), status TEXT NOT NULL, text TEXT NOT NULL, category TEXT
);
CREATE TABLE orientation_evidence (
    assessment_id TEXT NOT NULL REFERENCES orientation_assessments(id), evidence_id TEXT NOT NULL REFERENCES evidence(id),
    PRIMARY KEY (assessment_id,evidence_id)
);

CREATE TABLE methods (
    id TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL, version INTEGER NOT NULL, formula TEXT NOT NULL
);
CREATE TABLE reference_series (
    id TEXT PRIMARY KEY NOT NULL, method_id TEXT NOT NULL REFERENCES methods(id), geography_id TEXT NOT NULL REFERENCES geographies(id),
    release_id TEXT NOT NULL REFERENCES source_releases(id), source_currency_id TEXT REFERENCES currencies(id),
    target_currency_id TEXT REFERENCES currencies(id), index_base_year INTEGER, target_year INTEGER, frequency TEXT NOT NULL,
    direction TEXT NOT NULL, definition TEXT NOT NULL, coverage_json TEXT NOT NULL, uncertainty TEXT
);
CREATE TABLE reference_values (
    id TEXT PRIMARY KEY NOT NULL, series_id TEXT NOT NULL REFERENCES reference_series(id), year INTEGER NOT NULL,
    value_decimal TEXT NOT NULL, locator TEXT NOT NULL, quality TEXT NOT NULL, UNIQUE (series_id,year)
);
CREATE TABLE normalizations (
    id TEXT PRIMARY KEY NOT NULL, input_revision_id TEXT NOT NULL REFERENCES observation_revisions(id), method_id TEXT NOT NULL REFERENCES methods(id),
    reference_series_id TEXT REFERENCES reference_series(id), target_currency_id TEXT REFERENCES currencies(id), target_year INTEGER,
    target_geography_id TEXT NOT NULL REFERENCES geographies(id), unit_id TEXT NOT NULL REFERENCES units(id),
    value_decimal TEXT, range_low TEXT, range_high TEXT, status TEXT NOT NULL, input_status TEXT NOT NULL, precision INTEGER, uncertainty TEXT, reason TEXT,
    CHECK ((status = 'unknown') = (value_decimal IS NULL)),
    CHECK ((range_low IS NULL) = (range_high IS NULL))
);
CREATE INDEX normalization_by_revision ON normalizations(input_revision_id);
CREATE TABLE normalization_inputs (
    normalization_id TEXT NOT NULL REFERENCES normalizations(id), reference_value_id TEXT NOT NULL REFERENCES reference_values(id),
    input_position INTEGER NOT NULL CHECK (input_position >= 0), PRIMARY KEY (normalization_id,input_position)
);
CREATE TABLE legacy_id_map (
    namespace TEXT NOT NULL, legacy_id TEXT NOT NULL, target_id TEXT NOT NULL, PRIMARY KEY (namespace,legacy_id)
);

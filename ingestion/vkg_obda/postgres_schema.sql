-- PostgreSQL 16 + pgvector schema for Ontop OBDA / VKG and Hybrid GraphRAG embeddings
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS facility_sites (
    site_code           VARCHAR(16) PRIMARY KEY,
    label               VARCHAR(120) NOT NULL,
    country_iso         CHAR(2) NOT NULL,
    data_classification VARCHAR(16) NOT NULL CHECK (data_classification IN ('PUBLIC', 'INTERNAL', 'PARTNER', 'CLASSIFIED')),
    energy_mwh          NUMERIC(12, 2) NOT NULL CHECK (energy_mwh >= 0),
    freshness_ts        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS industrial_assets (
    canonical_asset_id  VARCHAR(48) PRIMARY KEY,
    asset_class         VARCHAR(64) NOT NULL,
    label               VARCHAR(120) NOT NULL,
    site_code           VARCHAR(16) NOT NULL REFERENCES facility_sites(site_code),
    erp_bom_code        VARCHAR(32) NOT NULL,
    scada_tag_id        VARCHAR(48) NOT NULL UNIQUE,
    cad_model_id        VARCHAR(48),
    lifecycle_phase     VARCHAR(16) NOT NULL CHECK (lifecycle_phase IN ('Design', 'Build', 'Operate', 'Protect')),
    criticality_band    VARCHAR(16) NOT NULL CHECK (criticality_band IN ('Critical', 'High', 'Standard')),
    criticality_score   NUMERIC(5, 4) NOT NULL CHECK (criticality_score BETWEEN 0.0 AND 1.0),
    mtbf_hours          NUMERIC(10, 2) NOT NULL,
    mttr_hours          NUMERIC(10, 2) NOT NULL,
    installation_year   INTEGER NOT NULL,
    data_classification VARCHAR(16) NOT NULL CHECK (data_classification IN ('PUBLIC', 'INTERNAL', 'PARTNER', 'CLASSIFIED')),
    freshness_ts        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    schema_version      VARCHAR(16) NOT NULL DEFAULT '1.1.0',
    CONSTRAINT chk_mtbf_gt_mttr CHECK (mtbf_hours > mttr_hours)
);

CREATE TABLE IF NOT EXISTS sensors (
    sensor_id           VARCHAR(48) PRIMARY KEY,
    canonical_asset_id  VARCHAR(48) NOT NULL REFERENCES industrial_assets(canonical_asset_id),
    observable_property VARCHAR(64) NOT NULL,
    unit_label          VARCHAR(16) NOT NULL,
    scada_tag_id        VARCHAR(48) NOT NULL
);

CREATE TABLE IF NOT EXISTS telemetry_observations (
    obs_id              VARCHAR(64) PRIMARY KEY,
    sensor_id           VARCHAR(48) NOT NULL REFERENCES sensors(sensor_id),
    canonical_asset_id  VARCHAR(48) NOT NULL REFERENCES industrial_assets(canonical_asset_id),
    observable_property VARCHAR(64) NOT NULL,
    numeric_value       NUMERIC(12, 4) NOT NULL,
    unit_label          VARCHAR(16) NOT NULL,
    result_time         TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id         VARCHAR(32) PRIMARY KEY,
    label               VARCHAR(140) NOT NULL,
    lei                 CHAR(20) NOT NULL UNIQUE,
    country_iso         CHAR(2) NOT NULL,
    data_classification VARCHAR(16) NOT NULL CHECK (data_classification IN ('PUBLIC', 'INTERNAL', 'PARTNER', 'CLASSIFIED'))
);

CREATE TABLE IF NOT EXISTS emissions_records (
    emission_id         VARCHAR(48) PRIMARY KEY,
    site_code           VARCHAR(16) NOT NULL REFERENCES facility_sites(site_code),
    scope               VARCHAR(16) NOT NULL CHECK (scope IN ('Scope1', 'Scope2', 'Scope3')),
    co2e_tonnes         NUMERIC(12, 3) NOT NULL CHECK (co2e_tonnes >= 0),
    reporting_period    VARCHAR(7) NOT NULL CHECK (reporting_period ~ '^[0-9]{4}-Q[1-4]$')
);

CREATE TABLE IF NOT EXISTS fault_events (
    fault_id            VARCHAR(32) PRIMARY KEY,
    fault_type          VARCHAR(64) NOT NULL,
    label               VARCHAR(160) NOT NULL,
    canonical_asset_id  VARCHAR(48) NOT NULL REFERENCES industrial_assets(canonical_asset_id),
    causal_probability  NUMERIC(5, 4) NOT NULL CHECK (causal_probability BETWEEN 0.0 AND 1.0),
    severity            VARCHAR(16) NOT NULL CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    occurred_at         TIMESTAMPTZ NOT NULL,
    data_classification VARCHAR(16) NOT NULL
);

-- pgvector table for Hybrid GraphRAG manual & incident embeddings
CREATE TABLE IF NOT EXISTS manual_chunks (
    chunk_id            VARCHAR(64) PRIMARY KEY,
    doc_id              VARCHAR(48) NOT NULL,
    canonical_asset_id  VARCHAR(48),
    chunk_text          TEXT NOT NULL,
    data_classification VARCHAR(16) NOT NULL DEFAULT 'INTERNAL',
    embedding           vector(384)
);

CREATE INDEX IF NOT EXISTS idx_assets_site ON industrial_assets(site_code);
CREATE INDEX IF NOT EXISTS idx_obs_asset_time ON telemetry_observations(canonical_asset_id, result_time DESC);
CREATE INDEX IF NOT EXISTS idx_manual_chunks_embedding ON manual_chunks USING hnsw (embedding vector_cosine_ops);

-- Idempotent seed rows aligned with canonical ER & federation fixtures
INSERT INTO facility_sites (site_code, label, country_iso, data_classification, energy_mwh) VALUES
  ('SITE-DE-01', 'Munich Automated Assembly Plant', 'DE', 'INTERNAL', 1420.50),
  ('SITE-CN-01', 'Suzhou Robotics Fulfillment Hub', 'CN', 'PARTNER', 2860.00),
  ('SITE-CZ-01', 'Brno Energy & Drive Plant', 'CZ', 'CLASSIFIED', 1980.25)
ON CONFLICT (site_code) DO NOTHING;

INSERT INTO suppliers (supplier_id, label, lei, country_iso, data_classification) VALUES
  ('SUP-DE-01', 'Bavaria Precision Bearings GmbH', '529900T8BM49AURSDO55', 'DE', 'PARTNER'),
  ('SUP-DE-02', 'Rhine Industrial Seals AG', '529900HNOAA1KXQJUQ27', 'DE', 'PUBLIC'),
  ('SUP-CN-01', 'Yangtze Mechatronics Ltd', '300300G1X9M4L2Q8K142', 'CN', 'PARTNER'),
  ('SUP-CZ-01', 'Moravia Alloy Components s.r.o.', '3157002J7P9K4R8M6N35', 'CZ', 'CLASSIFIED')
ON CONFLICT (supplier_id) DO NOTHING;
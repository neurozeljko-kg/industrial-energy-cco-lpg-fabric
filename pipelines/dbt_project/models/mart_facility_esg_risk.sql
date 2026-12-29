{{ config(materialized='table') }}

WITH asset_stats AS (
    SELECT
        site_code,
        COUNT(DISTINCT canonical_asset_id) AS asset_count,
        SUM(CASE WHEN criticality_band = 'Critical' THEN 1 ELSE 0 END) AS critical_asset_count,
        ROUND(AVG(inherent_availability), 6) AS avg_inherent_availability,
        ROUND(MAX(criticality_score), 4) AS max_criticality_score
    FROM {{ ref('stg_assets_sensors') }}
    GROUP BY site_code
),
emission_stats AS (
    SELECT
        site_code,
        SUM(CASE WHEN scope = 'Scope1' THEN CAST(co2e_tonnes AS DOUBLE PRECISION) ELSE 0.0 END) AS scope1_co2e_tonnes,
        SUM(CASE WHEN scope = 'Scope2' THEN CAST(co2e_tonnes AS DOUBLE PRECISION) ELSE 0.0 END) AS scope2_co2e_tonnes,
        SUM(CASE WHEN scope = 'Scope3' THEN CAST(co2e_tonnes AS DOUBLE PRECISION) ELSE 0.0 END) AS scope3_co2e_tonnes,
        SUM(CAST(co2e_tonnes AS DOUBLE PRECISION)) AS total_co2e_tonnes
    FROM {{ source('industrial_vkg', 'emissions_records') }}
    GROUP BY site_code
),
fault_stats AS (
    SELECT
        a.site_code,
        COUNT(f.fault_id) AS fault_event_count,
        SUM(CASE WHEN f.severity IN ('HIGH', 'CRITICAL') THEN 1 ELSE 0 END) AS high_severity_faults
    FROM {{ source('industrial_vkg', 'fault_events') }} AS f
    INNER JOIN {{ source('industrial_vkg', 'industrial_assets') }} AS a
        ON f.canonical_asset_id = a.canonical_asset_id
    GROUP BY a.site_code
)
SELECT
    fs.site_code,
    fs.label AS site_label,
    fs.country_iso,
    fs.data_classification,
    COALESCE(ast.asset_count, 0) AS asset_count,
    COALESCE(ast.critical_asset_count, 0) AS critical_asset_count,
    COALESCE(ast.avg_inherent_availability, 0.0) AS avg_inherent_availability,
    CAST(fs.energy_mwh AS DOUBLE PRECISION) AS energy_mwh,
    ROUND(COALESCE(em.scope1_co2e_tonnes, 0.0), 3) AS scope1_co2e_tonnes,
    ROUND(COALESCE(em.scope2_co2e_tonnes, 0.0), 3) AS scope2_co2e_tonnes,
    ROUND(COALESCE(em.scope3_co2e_tonnes, 0.0), 3) AS scope3_co2e_tonnes,
    ROUND(COALESCE(em.total_co2e_tonnes, 0.0), 3) AS total_co2e_tonnes,
    ROUND(
        COALESCE(em.total_co2e_tonnes, 0.0) / NULLIF(CAST(fs.energy_mwh AS DOUBLE PRECISION), 0.0),
        4
    ) AS co2e_tonnes_per_mwh,
    COALESCE(fl.fault_event_count, 0) AS fault_event_count,
    COALESCE(fl.high_severity_faults, 0) AS high_severity_faults
FROM {{ source('industrial_vkg', 'facility_sites') }} AS fs
LEFT JOIN asset_stats AS ast ON fs.site_code = ast.site_code
LEFT JOIN emission_stats AS em ON fs.site_code = em.site_code
LEFT JOIN fault_stats AS fl ON fs.site_code = fl.site_code
ORDER BY fs.site_code
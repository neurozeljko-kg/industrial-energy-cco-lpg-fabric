{{ config(materialized='view') }}

SELECT
    a.canonical_asset_id,
    a.asset_class,
    a.label AS asset_label,
    a.site_code,
    a.lifecycle_phase,
    a.criticality_band,
    CAST(a.criticality_score AS DOUBLE PRECISION) AS criticality_score,
    CAST(a.mtbf_hours AS DOUBLE PRECISION) AS mtbf_hours,
    CAST(a.mttr_hours AS DOUBLE PRECISION) AS mttr_hours,
    ROUND(
        CAST(a.mtbf_hours AS DOUBLE PRECISION)
        / NULLIF(CAST(a.mtbf_hours AS DOUBLE PRECISION) + CAST(a.mttr_hours AS DOUBLE PRECISION), 0.0),
        6
    ) AS inherent_availability,
    a.data_classification,
    s.sensor_id,
    s.observable_property,
    CAST(o.numeric_value AS DOUBLE PRECISION) AS latest_reading,
    s.unit_label
FROM {{ source('industrial_vkg', 'industrial_assets') }} AS a
LEFT JOIN {{ source('industrial_vkg', 'sensors') }} AS s
    ON a.canonical_asset_id = s.canonical_asset_id
LEFT JOIN {{ source('industrial_vkg', 'telemetry_observations') }} AS o
    ON s.sensor_id = o.sensor_id
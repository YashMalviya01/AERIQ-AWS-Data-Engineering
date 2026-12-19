WITH typed AS (
    SELECT
        TRY_CAST(aircraft_count AS BIGINT)
            AS aircraft_count,

        TRY_CAST(beast_count AS BIGINT)
            AS beast_count,

        TRY_CAST(mlat_count AS BIGINT)
            AS mlat_count,

        
    source_file,
    TRY_CAST(ingestion_date AS DATE) AS ingestion_date,
    run_id,
    event_id,
    parent_run_id,
    provider,
    region_id,
    CAST(
        TRY(from_iso8601_timestamp(ingested_at))
        AT TIME ZONE 'UTC' AS TIMESTAMP
    ) AS ingested_at,
    sha256


    FROM {bronze}.network_statistics
),

validated AS (
    SELECT *,
        CASE
            WHEN 
    run_id IS NULL
    OR ingested_at IS NULL
    OR ingestion_date IS NULL
    OR source_file IS NULL
    OR provider IS NULL

                THEN 'missing_lineage'

            WHEN aircraft_count IS NULL
                OR beast_count IS NULL
                OR mlat_count IS NULL
                OR aircraft_count < 0
                OR beast_count < 0
                OR mlat_count < 0
                THEN 'invalid_network_counts'

        END AS rejection_reason

    FROM typed
)

SELECT *,
    ingested_at AS snapshot_at,
    'ingestion_metadata' AS timestamp_source,

    CASE WHEN rejection_reason IS NULL THEN
        
        LOWER(
            TO_HEX(
                SHA256(
                    TO_UTF8(
                        CONCAT_WS('|', CAST(provider AS VARCHAR), CAST(run_id AS VARCHAR), CAST(
    CAST(
        ROUND(
            to_unixtime(
                with_timezone(ingested_at, 'UTC')
            ) * 1000000
        ) AS BIGINT
    )
 AS VARCHAR))
                    )
                )
            )
        )
    
    END AS snapshot_id

FROM validated

SELECT
    snapshot_id AS network_key,

    CAST(date_format(snapshot_at, '%Y%m%d') AS INTEGER) AS date_key,

    CAST(hour(snapshot_at) * 100 + minute(snapshot_at) AS INTEGER) AS time_key,

    snapshot_at,
    aircraft_count,
    beast_count,
    mlat_count,
    timestamp_source,
    provider,
    source_file,
    run_id,
    ingested_at

FROM {silver}.network_statistics

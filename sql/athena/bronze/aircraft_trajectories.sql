CREATE EXTERNAL TABLE IF NOT EXISTS {database}.aircraft_trajectories (
    `icao24` STRING,
    `registration` STRING,
    `aircraft_type` STRING,
    `aircraft_description` STRING,
    `base_timestamp` STRING,
    `offset_seconds` STRING,
    `latitude` STRING,
    `longitude` STRING,
    `altitude_raw` STRING,
    `ground_speed_knots` STRING,
    `track_degrees` STRING,
    `trace_flags` STRING,
    `vertical_rate_fpm` STRING,
    `trace_metadata` STRING,
    `source_type` STRING,
    `geometric_altitude_ft` STRING,
    `geometric_vertical_rate_fpm` STRING,
    `indicated_airspeed_knots` STRING,
    `roll_degrees` STRING,
    `source_file` STRING,
    `ingestion_date` STRING,
    `run_id` STRING,
    `event_id` STRING,
    `parent_run_id` STRING,
    `provider` STRING,
    `region_id` STRING,
    `ingested_at` STRING,
    `sha256` STRING
)
ROW FORMAT SERDE
    'org.openx.data.jsonserde.JsonSerDe'
WITH SERDEPROPERTIES (
    'ignore.malformed.json' = 'false'
)
STORED AS TEXTFILE
LOCATION 's3://{bucket}/bronze-normalized/aircraft_trajectories/'

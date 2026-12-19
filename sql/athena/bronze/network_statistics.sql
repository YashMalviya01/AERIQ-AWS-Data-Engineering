CREATE EXTERNAL TABLE IF NOT EXISTS {database}.network_statistics (
    `aircraft_count` STRING,
    `beast_count` STRING,
    `mlat_count` STRING,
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
LOCATION 's3://{bucket}/bronze-normalized/network_statistics/'

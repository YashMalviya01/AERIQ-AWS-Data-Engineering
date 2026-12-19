CREATE EXTERNAL TABLE IF NOT EXISTS
{database}.source_inventory (
    dataset STRING,
    bucket STRING,
    key STRING,
    source_file STRING,
    ingestion_date STRING,
    run_id STRING,
    event_id STRING,
    parent_run_id STRING,
    provider STRING,
    region_id STRING,
    ingested_at STRING,
    size_bytes BIGINT,
    sha256 STRING,
    inventory_generated_at STRING
)
ROW FORMAT SERDE
    'org.openx.data.jsonserde.JsonSerDe'
STORED AS TEXTFILE
LOCATION
    's3://{bucket}/reference/athena/source_inventory/'
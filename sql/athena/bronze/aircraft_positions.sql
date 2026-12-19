CREATE EXTERNAL TABLE IF NOT EXISTS {database}.aircraft_positions (
    `hex` STRING,
    `type` STRING,
    `flight` STRING,
    `r` STRING,
    `t` STRING,
    `alt_baro` STRING,
    `alt_geom` STRING,
    `gs` STRING,
    `ias` STRING,
    `tas` STRING,
    `mach` STRING,
    `lat` STRING,
    `lon` STRING,
    `track` STRING,
    `baro_rate` STRING,
    `geom_rate` STRING,
    `wd` STRING,
    `ws` STRING,
    `oat` STRING,
    `tat` STRING,
    `squawk` STRING,
    `emergency` STRING,
    `category` STRING,
    `seen` STRING,
    `seen_pos` STRING,
    `messages` STRING,
    `rssi` STRING,
    `nic` STRING,
    `nac_p` STRING,
    `nac_v` STRING,
    `dst` STRING,
    `dir` STRING,
    `snapshot_epoch` STRING,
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
LOCATION 's3://{bucket}/bronze-normalized/aircraft_positions/'

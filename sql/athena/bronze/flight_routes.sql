CREATE EXTERNAL TABLE IF NOT EXISTS {database}.flight_routes (
    `hex` STRING,
    `reg_number` STRING,
    `flight_icao` STRING,
    `flight_iata` STRING,
    `dep_icao` STRING,
    `dep_iata` STRING,
    `arr_icao` STRING,
    `arr_iata` STRING,
    `airline_icao` STRING,
    `aircraft_icao` STRING,
    `lat` STRING,
    `lng` STRING,
    `updated` STRING,
    `status` STRING,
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
LOCATION 's3://{bucket}/bronze-normalized/flight_routes/'

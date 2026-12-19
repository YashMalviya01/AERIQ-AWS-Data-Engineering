CREATE EXTERNAL TABLE IF NOT EXISTS
{database}.airports (
    id STRING,
    ident STRING,
    type STRING,
    name STRING,
    latitude_deg STRING,
    longitude_deg STRING,
    elevation_ft STRING,
    continent STRING,
    iso_country STRING,
    iso_region STRING,
    municipality STRING,
    scheduled_service STRING,
    icao_code STRING,
    iata_code STRING,
    gps_code STRING,
    local_code STRING,
    home_link STRING,
    wikipedia_link STRING,
    keywords STRING
)
ROW FORMAT SERDE
    'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES (
    'separatorChar' = ',',
    'quoteChar' = '"'
)
STORED AS TEXTFILE
LOCATION 's3://{bucket}/bronze/airports/'
TBLPROPERTIES (
    'skip.header.line.count' = '1'
)
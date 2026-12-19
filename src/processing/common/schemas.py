from pyspark.sql.types import (
    ArrayType,
    DoubleType,
    LongType,
    StringType,
    StructField,
    StructType,
)

AIRCRAFT_SCHEMA = StructType([
    StructField("hex", StringType()),
    StructField("type", StringType()),
    StructField("flight", StringType()),
    StructField("r", StringType()),
    StructField("t", StringType()),
    StructField("alt_baro", StringType()),
    StructField("alt_geom", DoubleType()),
    StructField("gs", DoubleType()),
    StructField("ias", DoubleType()),
    StructField("tas", DoubleType()),
    StructField("mach", DoubleType()),
    StructField("lat", DoubleType()),
    StructField("lon", DoubleType()),
    StructField("track", DoubleType()),
    StructField("baro_rate", DoubleType()),
    StructField("geom_rate", DoubleType()),
    StructField("wd", DoubleType()),
    StructField("ws", DoubleType()),
    StructField("oat", DoubleType()),
    StructField("tat", DoubleType()),
    StructField("squawk", StringType()),
    StructField("emergency", StringType()),
    StructField("category", StringType()),
    StructField("seen", DoubleType()),
    StructField("seen_pos", DoubleType()),
    StructField("messages", LongType()),
    StructField("rssi", DoubleType()),
    StructField("nic", LongType()),
    StructField("nac_p", LongType()),
    StructField("nac_v", LongType()),
    StructField("dst", DoubleType()),
    StructField("dir", DoubleType()),
])


POSITIONS_SCHEMA = StructType([
    StructField("ac", ArrayType(AIRCRAFT_SCHEMA)),
    StructField("now", DoubleType()),
    StructField("total", LongType()),
    StructField("msg", StringType()),
    StructField("ctime", DoubleType()),
    StructField("ptime", DoubleType()),
])


TRAJECTORY_SCHEMA = StructType([
    StructField("icao24", StringType()),
    StructField("registration", StringType()),
    StructField("aircraft_type", StringType()),
    StructField("aircraft_description", StringType()),
    StructField("base_timestamp", DoubleType()),
    StructField("offset_seconds", DoubleType()),
    StructField("latitude", DoubleType()),
    StructField("longitude", DoubleType()),
    StructField("altitude_raw", StringType()),
    StructField("ground_speed_knots", DoubleType()),
    StructField("track_degrees", DoubleType()),
    StructField("trace_flags", LongType()),
    StructField("vertical_rate_fpm", DoubleType()),
    StructField("source_type", StringType()),
    StructField("geometric_altitude_ft", DoubleType()),
    StructField("geometric_vertical_rate_fpm", DoubleType()),
    StructField("indicated_airspeed_knots", DoubleType()),
    StructField("roll_degrees", DoubleType()),
    StructField("trace_metadata", StringType()),
    StructField("source_file", StringType()),
])


AIRPORTS_SCHEMA = StructType([
    StructField("id", StringType()),
    StructField("ident", StringType()),
    StructField("type", StringType()),
    StructField("name", StringType()),
    StructField("latitude_deg", StringType()),
    StructField("longitude_deg", StringType()),
    StructField("elevation_ft", StringType()),
    StructField("continent", StringType()),
    StructField("iso_country", StringType()),
    StructField("iso_region", StringType()),
    StructField("municipality", StringType()),
    StructField("scheduled_service", StringType()),
    StructField("icao_code", StringType()),
    StructField("iata_code", StringType()),
    StructField("gps_code", StringType()),
    StructField("local_code", StringType()),
    StructField("home_link", StringType()),
    StructField("wikipedia_link", StringType()),
    StructField("keywords", StringType()),
])


NETWORK_SCHEMA = StructType([
    StructField(
        "global",
        StructType([
            StructField("aircraft", LongType()),
            StructField("beast", LongType()),
            StructField("mlat", LongType()),
        ]),
    ),
])


LINEAGE_SCHEMA = StructType([
    StructField("dataset", StringType()),
    StructField("source_file", StringType()),
    StructField("ingestion_date", StringType()),
    StructField("run_id", StringType()),
    StructField("event_id", StringType()),
    StructField("parent_run_id", StringType()),
    StructField("provider", StringType()),
    StructField("region_id", StringType()),
    StructField("ingested_at", StringType()),
    StructField("size_bytes", LongType()),
    StructField("sha256", StringType()),
])


# AirLabs individual flight record schema
FLIGHT_ROUTE_SCHEMA = StructType([
    StructField("hex", StringType()),
    StructField("reg_number", StringType()),
    StructField("flight_icao", StringType()),
    StructField("flight_iata", StringType()),
    StructField("dep_icao", StringType()),
    StructField("dep_iata", StringType()),
    StructField("arr_icao", StringType()),
    StructField("arr_iata", StringType()),
    StructField("airline_icao", StringType()),
    StructField("aircraft_icao", StringType()),
    StructField("lat", DoubleType()),
    StructField("lng", DoubleType()),
    StructField("updated", LongType()),
    StructField("status", StringType()),
])


# AirLabs API response wrapper
FLIGHT_ROUTES_SCHEMA = StructType([
    StructField(
        "response",
        ArrayType(FLIGHT_ROUTE_SCHEMA),
    ),
])
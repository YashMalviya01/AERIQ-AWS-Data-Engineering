import json

import pytest

from src.processing.silver.trajectories import (
    get_value,
    parse_trace_file,
    safe_integer,
    safe_number,
    safe_string,
)

SOURCE_FILE = "s3://test-bucket/trace.json"


@pytest.fixture
def payload():
    return {
        "icao": "006042",
        "r": "C9-AMB",
        "t": "E190",
        "desc": "EMBRAER ERJ-190-100",
        "timestamp": 1797572201.068,
        "trace": [
            [
                0.0,
                -25.540878,
                30.442251,
                30000,
                426.9,
                255.4,
                1,
                64,
                {"type": "adsb_icao"},
                "adsb_icao",
                32000,
                None,
                None,
                0.2,
            ],
            [
                19.05,
                -25.550335,
                30.402124,
                30000,
                426.9,
                255.4,
                0,
                64,
            ],
        ],
    }


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (10, 10.0),
        (10.5, 10.5),
        (None, None),
        ("10", None),
        (True, None),
        (float("nan"), None),
        (float("inf"), None),
    ],
)
def test_safe_number(raw, expected):
    assert safe_number(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (1, 1),
        (0, 0),
        (1.5, None),
        (True, None),
        (None, None),
    ],
)
def test_safe_integer(raw, expected):
    assert safe_integer(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("E190", "E190"),
        (123, None),
        (None, None),
    ],
)
def test_safe_string(raw, expected):
    assert safe_string(raw) == expected


def test_get_value():
    assert get_value([1, 2], 0) == 1
    assert get_value([1, 2], 5) is None


def test_parse_trace(payload):
    records = parse_trace_file(
        SOURCE_FILE,
        json.dumps(payload),
    )

    assert len(records) == 2

    first = records[0]

    assert first["icao24"] == "006042"
    assert first["latitude"] == -25.540878
    assert first["altitude_raw"] == "30000"
    assert first["ground_speed_knots"] == 426.9
    assert first["source_file"] == SOURCE_FILE


def test_optional_trace_fields(payload):
    records = parse_trace_file(
        SOURCE_FILE,
        json.dumps(payload),
    )

    assert records[1]["source_type"] is None
    assert records[1]["roll_degrees"] is None


def test_nested_metadata(payload):
    records = parse_trace_file(
        SOURCE_FILE,
        json.dumps(payload),
    )

    metadata = json.loads(
        records[0]["trace_metadata"]
    )

    assert metadata["type"] == "adsb_icao"


def test_ground_altitude(payload):
    payload["trace"][0][3] = "ground"

    records = parse_trace_file(
        SOURCE_FILE,
        json.dumps(payload),
    )

    assert records[0]["altitude_raw"] == "ground"


def test_invalid_trace():
    with pytest.raises(TypeError):
        parse_trace_file(
            SOURCE_FILE,
            '{"trace": null}',
        )


def test_invalid_payload():
    with pytest.raises(TypeError):
        parse_trace_file(
            SOURCE_FILE,
            "[]",
        )


def test_empty_trace(payload):
    payload["trace"] = []

    assert parse_trace_file(
        SOURCE_FILE,
        json.dumps(payload),
    ) == []


def test_malformed_point(payload):
    payload["trace"] = [None]

    records = parse_trace_file(
        SOURCE_FILE,
        json.dumps(payload),
    )

    assert len(records) == 1
    assert records[0]["latitude"] is None
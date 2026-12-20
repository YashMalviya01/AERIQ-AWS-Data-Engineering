"""Tests for dynamic Silver SQL validation."""

import json

import pytest

from src.processing.athena import silver_etl


@pytest.fixture
def report():
    return {
        "status": "SUCCESS",
        "datasets_tested": 5,
        "datasets_passed": 5,
        "datasets_failed": 0,
        "baseline_verification": False,
        "results": {
            dataset: {
                "status": "SUCCESS",
                "valid_records": 100,
                "rejected_records": 5,
                "total_records": 105,
                "baseline_passed": None,
            }
            for dataset in silver_etl.DATASETS
        },
    }


@pytest.fixture
def report_path(tmp_path, monkeypatch):

    monkeypatch.setattr(
        silver_etl,
        "OUTPUT_DIR",
        tmp_path,
    )

    return tmp_path / "athena_silver_sql_test.json"


def test_dynamic_validation_passes(report, report_path):

    report_path.write_text(json.dumps(report))

    result = silver_etl.verify_previous_validation()

    assert result["status"] == "SUCCESS"


def test_baseline_validation_passes(report, report_path):

    report["baseline_verification"] = True

    for result in report["results"].values():
        result["baseline_passed"] = True

    report_path.write_text(json.dumps(report))

    assert silver_etl.verify_previous_validation()


def test_missing_report(report_path):

    with pytest.raises(RuntimeError):
        silver_etl.verify_previous_validation()


def test_failed_report(report, report_path):

    report["status"] = "FAILED"

    report_path.write_text(json.dumps(report))

    with pytest.raises(RuntimeError):
        silver_etl.verify_previous_validation()


def test_missing_dataset(report, report_path):

    del report["results"]["airports"]

    report_path.write_text(json.dumps(report))

    with pytest.raises(RuntimeError):
        silver_etl.verify_previous_validation()


def test_invalid_record_counts(report, report_path):

    report["results"]["airports"]["total_records"] = 999

    report_path.write_text(json.dumps(report))

    with pytest.raises(RuntimeError):
        silver_etl.verify_previous_validation()


def test_failed_baseline(report, report_path):

    report["baseline_verification"] = True

    for result in report["results"].values():
        result["baseline_passed"] = True

    report["results"]["airports"]["baseline_passed"] = False

    report_path.write_text(json.dumps(report))

    with pytest.raises(RuntimeError):
        silver_etl.verify_previous_validation()


def test_failed_dataset(report, report_path):

    report["results"]["airports"]["status"] = "FAILED"

    report_path.write_text(json.dumps(report))

    with pytest.raises(RuntimeError):
        silver_etl.verify_previous_validation()
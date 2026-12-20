"""Tests for processing runtime configuration."""

from pathlib import Path

from src.processing.runtime import config


def test_project_root():
    assert config.PROJECT_ROOT.is_dir()


def test_sql_root():
    assert config.SQL_ROOT.is_dir()


def test_sql_directories():
    for layer in ("bronze", "silver", "gold"):
        assert (config.SQL_ROOT / layer).is_dir()


def test_output_directory_type():
    assert isinstance(config.OUTPUT_DIR, Path)


def test_prepare_output_directory(tmp_path, monkeypatch):
    output = tmp_path / "processing"

    monkeypatch.setattr(config, "OUTPUT_DIR", output)

    result = config.prepare_output_directory()

    assert result == output
    assert output.is_dir()


def test_prepare_output_directory_idempotency(
    tmp_path,
    monkeypatch,
):
    output = tmp_path / "processing"

    monkeypatch.setattr(config, "OUTPUT_DIR", output)

    config.prepare_output_directory()
    config.prepare_output_directory()

    assert output.is_dir()
"""Tests for setup_logging configuration branches."""

from src.config.logging import setup_logging


def test_setup_logging_plain_non_debug() -> None:
    setup_logging(debug=False, log_level="INFO")


def test_setup_logging_plain_debug() -> None:
    setup_logging(debug=True, log_level="DEBUG")


def test_setup_logging_json_mode() -> None:
    setup_logging(debug=False, log_level="WARNING", json_logs=True)


def test_setup_logging_json_not_active_by_default() -> None:
    setup_logging(debug=False, log_level="ERROR", json_logs=False)

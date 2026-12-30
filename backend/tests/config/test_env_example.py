"""Every setting must be listed in .env.example, and nothing that does not exist."""

import json
import re
from pathlib import Path

from pydantic import TypeAdapter

from src.config.settings import AppConfig

EXAMPLE = Path(__file__).resolve().parents[3] / ".env.example"


def documented_settings() -> set[str]:
    names = re.findall(r"^#? ?AGENTIC_HIRE_([A-Z0-9_]+)=", EXAMPLE.read_text(), re.M)
    return {name.lower() for name in names}


def test_env_example_lists_every_setting() -> None:
    assert set(AppConfig.model_fields) - documented_settings() == set()


def test_env_example_has_no_unknown_settings() -> None:
    assert documented_settings() - set(AppConfig.model_fields) == set()


def test_env_example_shows_real_defaults() -> None:
    """A commented line documents the default, so it must match the code."""
    lines = re.findall(r"^# AGENTIC_HIRE_([A-Z0-9_]+)=(.*)$", EXAMPLE.read_text(), re.M)
    for name, text in lines:
        field = AppConfig.model_fields[name.lower()]
        if not text and field.get_default(call_default_factory=True) is None:
            continue  # an empty value stands for "not set"
        value = json.loads(text) if text.startswith("[") else text
        shown: object = TypeAdapter(field.annotation).validate_python(value)
        assert shown == field.get_default(call_default_factory=True), name

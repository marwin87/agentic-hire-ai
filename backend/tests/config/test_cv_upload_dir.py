"""Uploaded CVs belong in <repo>/data/cv, outside the backend code."""

from pathlib import Path

from src.config.settings import AppConfig

BACKEND = Path(__file__).resolve().parents[2]


def test_default_upload_dir_is_next_to_backend() -> None:
    default = AppConfig.model_fields["cv_upload_dir"].default
    assert (BACKEND / default).resolve() == BACKEND.parent / "data" / "cv"

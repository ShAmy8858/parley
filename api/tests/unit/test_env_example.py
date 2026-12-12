"""`.env.example` is the list of what a deployment needs, so it must name every setting."""

from pathlib import Path

from dotenv import dotenv_values

from app.core.config import Settings

API_DIR = Path(__file__).resolve().parents[2]


def test_env_example_names_every_setting() -> None:
    example = dotenv_values(API_DIR / ".env.example")
    expected = {name.upper() for name in Settings.model_fields}
    assert set(example) == expected


def test_env_example_holds_no_secret_values() -> None:
    example = dotenv_values(API_DIR / ".env.example")
    secret_names = {
        name.upper()
        for name, field in Settings.model_fields.items()
        if "Secret" in str(field.annotation)
    }
    assert secret_names
    assert {name: example[name] for name in secret_names if example[name]} == {}

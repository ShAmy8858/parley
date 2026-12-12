"""Vercel: serverless mode switches on from VERCEL=1, and the build step migrates only in
production."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr

from app import vercel_build
from app.core.config import Settings


def settings_from_env() -> Settings:
    return Settings(
        conversation_secret=SecretStr("conversation-secret-for-tests-0123456789"),
        admin_token=SecretStr("admin-token-for-tests-0123456789"),
        _env_file=None,  # type: ignore[call-arg]
    )


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("VERCEL", "SERVERLESS", "VERCEL_ENV"):
        monkeypatch.delenv(name, raising=False)


def test_serverless_is_off_by_default() -> None:
    assert settings_from_env().serverless is False


@pytest.mark.parametrize(("name", "value"), [("VERCEL", "1"), ("SERVERLESS", "true")])
def test_serverless_switches_on_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)
    assert settings_from_env().serverless is True


@pytest.mark.parametrize("target", [None, "preview", "development"])
def test_build_leaves_the_database_alone_outside_production(
    monkeypatch: pytest.MonkeyPatch, target: str | None
) -> None:
    if target:
        monkeypatch.setenv("VERCEL_ENV", target)
    ran: list[str] = []
    monkeypatch.setattr(command, "upgrade", lambda config, revision: ran.append(revision))
    assert vercel_build.main() == 0
    assert ran == []


def test_production_build_applies_the_migrations(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.chdir(Path(vercel_build.API_DIR).parent)  # main() must not rely on the cwd
    ran: list[tuple[str | None, str]] = []

    def upgrade(config: Config, revision: str) -> None:
        ran.append((config.config_file_name, revision))

    monkeypatch.setattr(command, "upgrade", upgrade)
    assert vercel_build.main() == 0
    assert ran == [(str(vercel_build.API_DIR / "alembic.ini"), "head")]
    assert Path.cwd() == vercel_build.API_DIR

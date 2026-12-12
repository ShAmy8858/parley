"""The web page reads rules and copy from JSON exported by the API. Keep the copies current."""

import json
from pathlib import Path

import pytest

from app.web_content import web_content

CONTENT_DIR = Path(__file__).parents[3] / "web" / "src" / "content"


@pytest.mark.parametrize("name", sorted(web_content()))
def test_exported_copy_is_current(name: str) -> None:
    path = CONTENT_DIR / name
    if not path.exists():
        pytest.skip("web app not present")
    assert json.loads(path.read_text(encoding="utf-8")) == web_content()[name], (
        "Run `uv run python -m app.cli export-content` after changing the rules or copy."
    )

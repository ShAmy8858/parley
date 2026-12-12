"""The Roman Urdu phrasing set runs on every test run, and the published number must be current."""

import json

import pytest

from evals.run import PUBLISHED_PATH, load_cases, run_rules, summary


def test_the_set_has_forty_cases_with_unique_ids() -> None:
    cases = load_cases()
    assert len(cases) == 40
    assert len({case.id for case in cases}) == 40


def test_rules_pass_every_case() -> None:
    failed = [outcome.case.id for outcome in run_rules(load_cases()) if not outcome.passed]
    assert failed == []


@pytest.mark.skipif(not PUBLISHED_PATH.exists(), reason="web app not present")
def test_published_rules_result_matches_this_run() -> None:
    published = json.loads(PUBLISHED_PATH.read_text(encoding="utf-8"))["rules"]
    current = summary(run_rules(load_cases()), "rules", None)
    for key in ("cases", "passed", "pass_rate", "failed"):
        assert published[key] == current[key], f"run `uv run python -m evals.run --publish` ({key})"

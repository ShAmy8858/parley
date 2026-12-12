"""The Roman Urdu phrasing set runs on every test run, and the published number must be current."""

import json
from dataclasses import replace

import pytest

from app.extraction.rules import RuleExtractor
from evals.run import PUBLISHED_PATH, judge, load_cases, run_rules, summary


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


def test_a_model_run_names_the_cases_the_rules_answered_instead() -> None:
    case = load_cases()[0]
    from_rules = RuleExtractor().extract(case.message, case.awaiting)
    answered = judge(case, from_rules)
    covered = judge(case, replace(from_rules, model_unavailable=True))

    assert summary([answered, covered], "model", "groq")["rules_only"] == [case.id]
    assert summary([answered], "model", "groq")["rules_only"] == []
    assert "rules_only" not in summary([covered], "rules", None)

"""Score the extractor on the Roman Urdu phrasing set and, with --publish, write the result
where the web page and README read it.

    uv run python -m evals.run                 # rules only, no keys needed
    uv run python -m evals.run --model         # also the configured model (needs a model key)
    uv run python -m evals.run --publish       # also write web/src/content/eval-results.json

A case passes when the extractor returns exactly the expected fields with the expected
values (nothing missing, nothing extra) and, where the case names one, the expected intent.
A model run is published only if the model answered every case: a case the rules answered
because the model was unavailable (rate limit, outage) says nothing about the model.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Any

from app.domain.lead import Field
from app.extraction.hybrid import HybridExtractor
from app.extraction.rules import RuleExtractor
from app.extraction.types import Extraction

HERE = Path(__file__).resolve().parent
CASES_PATH = HERE / "roman_urdu.jsonl"
PUBLISHED_PATH = HERE.parents[1] / "web" / "src" / "content" / "eval-results.json"
# Pause between model calls to stay inside the free tiers' per-minute token limits.
MODEL_PACE_SECONDS = 2.0


# The rule extractor's score the first time it met this set, before its rules were
# extended for the gaps the set found. Since then the set guards against regressions;
# it is no longer a held-out test of the rules.
FIRST_RUN: dict[str, object] = {
    "cases": 40,
    "passed": 34,
    "pass_rate": 0.85,
    "run_on": "2026-12-12",
}


@dataclass(frozen=True, slots=True)
class Case:
    id: str
    message: str
    awaiting: Field | None
    expect: dict[str, object]
    intent: str | None


@dataclass(frozen=True, slots=True)
class Outcome:
    case: Case
    got: dict[str, object]
    intent: str
    passed: bool
    # The model was unavailable, so the rules alone answered this case.
    rules_only: bool = False


def load_cases(path: Path = CASES_PATH) -> list[Case]:
    cases: list[Case] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        raw: dict[str, Any] = json.loads(line)
        awaiting = raw.get("awaiting")
        cases.append(
            Case(
                id=raw["id"],
                message=raw["message"],
                awaiting=Field(awaiting) if awaiting else None,
                expect=dict(raw["expect"]),
                intent=raw.get("intent"),
            )
        )
    return cases


def _plain(value: object) -> object:
    return value.value if isinstance(value, Enum) else value


def judge(case: Case, extraction: Extraction) -> Outcome:
    got = {item.field.value: _plain(item.value) for item in extraction.evidence}
    intent = extraction.intent.value
    passed = got == case.expect and (case.intent is None or case.intent == intent)
    return Outcome(case, got, intent, passed, rules_only=extraction.model_unavailable)


def run_rules(cases: list[Case]) -> list[Outcome]:
    rules = RuleExtractor()
    return [judge(case, rules.extract(case.message, case.awaiting)) for case in cases]


async def run_model(cases: list[Case]) -> tuple[list[Outcome], str]:
    from app.core.config import Settings
    from app.extraction.llm import LLMExtractor
    from app.llm.factory import build_llm

    settings = Settings()  # pyright: ignore[reportCallIssue]  # read from the environment / api/.env
    llm = build_llm(settings)
    if llm is None:
        raise SystemExit(
            "No model is configured: set GROQ_API_KEY and/or GEMINI_API_KEY in api/.env."
        )
    extractor = HybridExtractor(RuleExtractor(), LLMExtractor(llm))
    outcomes: list[Outcome] = []
    for case in cases:
        extraction = await extractor.extract(case.message, case.awaiting, allow_model=True)
        outcomes.append(judge(case, extraction))
        await asyncio.sleep(MODEL_PACE_SECONDS)
    return outcomes, llm.name


def summary(outcomes: list[Outcome], mode: str, model: str | None) -> dict[str, object]:
    passed = sum(outcome.passed for outcome in outcomes)
    result: dict[str, object] = {
        "mode": mode,
        "model": model,
        "cases": len(outcomes),
        "passed": passed,
        "pass_rate": round(passed / len(outcomes), 4) if outcomes else 0.0,
        "failed": [outcome.case.id for outcome in outcomes if not outcome.passed],
        "run_on": datetime.now(UTC).date().isoformat(),
    }
    if mode == "model":
        result["rules_only"] = [outcome.case.id for outcome in outcomes if outcome.rules_only]
    return result


def report(outcomes: list[Outcome], result: dict[str, object]) -> None:
    for outcome in outcomes:
        if outcome.passed:
            continue
        print(f"FAIL {outcome.case.id}: {outcome.case.message!r}")
        print(f"     expected {outcome.case.expect} intent={outcome.case.intent}")
        print(f"     got      {outcome.got} intent={outcome.intent}")
    rate = f"{result['pass_rate']:.1%}"
    print(f"\n{result['mode']}: {result['passed']}/{result['cases']} passed ({rate})")
    if result.get("rules_only"):
        print(f"the model was unavailable for {result['rules_only']}; the rules answered those")


def publish(result: dict[str, object]) -> None:
    published: dict[str, Any] = {}
    if PUBLISHED_PATH.exists():
        published = json.loads(PUBLISHED_PATH.read_text(encoding="utf-8"))
    published[str(result["mode"])] = result
    published["rules_first_run"] = FIRST_RUN
    published["note"] = (
        "40 phrasings written by the developer to resemble how visitors in Pakistan type. "
        "They are not collected from real users. Exact-match scoring: every expected field, "
        "nothing extra."
    )
    PUBLISHED_PATH.parent.mkdir(parents=True, exist_ok=True)
    PUBLISHED_PATH.write_text(json.dumps(published, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {PUBLISHED_PATH}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--model", action="store_true", help="also run the configured model")
    parser.add_argument("--publish", action="store_true", help="write the result for the web page")
    args = parser.parse_args(argv)

    cases = load_cases()
    outcomes = run_rules(cases)
    result = summary(outcomes, "rules", None)
    report(outcomes, result)
    if args.publish:
        publish(result)

    if args.model:
        model_outcomes, model_name = asyncio.run(run_model(cases))
        model_result = summary(model_outcomes, "model", model_name)
        report(model_outcomes, model_result)
        if args.publish:
            if model_result["rules_only"]:
                print("Not publishing the model result: run it again once the model answers.")
                return 1
            publish(model_result)
    return 0


if __name__ == "__main__":
    sys.exit(main())

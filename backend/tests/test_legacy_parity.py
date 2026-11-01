"""The port must reproduce what the original thesis code returned (recorded in fixtures/legacy_golden.json)."""

import json
import random

import pytest

from app.algorithms.cheapest_insertion import Stop, Weights, plan_itinerary
from conftest import FIXTURES

GOLDEN = json.loads((FIXTURES / "legacy_golden.json").read_text(encoding="utf-8"))


def clock(seconds: int) -> str:
    return f"{seconds % 86400 // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def test_golden_cases_exercise_the_interesting_paths():
    # Guards against the fixture silently becoming too easy to be meaningful.
    assert len(GOLDEN) >= 15
    assert any(case["visited"] < len(case["places"]) for case in GOLDEN), "no case where closing time binds"
    assert any(not case["routes"][-1] for case in GOLDEN), "no case that runs out of places early"


@pytest.mark.parametrize("case", GOLDEN, ids=lambda case: case["name"])
def test_matches_legacy_output(case, legacy_dataset):
    stops = {
        p["id"]: Stop(p["id"], p["rating"], p["ticket_price"], p["visit_seconds"], p["closes_at"])
        for p in legacy_dataset["places"]
    }
    travel = {(a, b): seconds for a, b, seconds in legacy_dataset["travel"]}

    result = plan_itinerary(
        case["hotel"],
        [stops[place] for place in case["places"]],
        travel,
        Weights(**case["weights"]),
        rng=random.Random(case["seed"]),
    )

    # The original pads to 3 days with empty lists; the port only returns days that have stops.
    assert [[s.place_id for s in day.stops] for day in result.days] == [r for r in case["routes"] if r]
    assert [
        [clock(day.departure_sec), *(clock(s.arrival_sec) for s in day.stops), clock(day.return_sec)]
        for day in result.days
    ] == [t for t in case["times"] if t]
    assert result.visited_count == case["visited"]
    assert result.fitness == pytest.approx(case["fitness"], rel=1e-12)

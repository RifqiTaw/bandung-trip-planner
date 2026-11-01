"""The trip planner must stay at least as good as the thesis algorithm on the thesis's own test cases.

Conditions are the thesis's: no opening hours (every place open until the 19:00 cut-off), one start hotel,
3 days. The recorded thesis results come from fixtures/legacy_golden.json.
"""

import json

import pytest

from app.algorithms.trip_planner import Attraction, Weights, plan_trip
from conftest import FIXTURES

GOLDEN = json.loads((FIXTURES / "legacy_golden.json").read_text(encoding="utf-8"))
CUT_OFF = 19 * 3600


def run_planner(case, dataset):
    places = {p["id"]: p for p in dataset["places"]}
    attractions = [
        Attraction(
            id,
            places[id]["visit_seconds"],
            places[id]["rating"] or None,
            places[id]["ticket_price"],
        )
        for id in case["places"]
    ]
    travel = {(a, b): seconds for a, b, seconds in dataset["travel"]}
    return plan_trip(case["hotel"], attractions, travel, Weights(**case["weights"]), day_end=CUT_OFF), travel


def thesis_travel_seconds(case, travel):
    total = 0
    for route in filter(None, case["routes"]):
        nodes = [case["hotel"], *route, case["hotel"]]
        total += sum(travel[leg] for leg in zip(nodes, nodes[1:]))
    return total


@pytest.mark.parametrize("case", GOLDEN, ids=lambda case: case["name"])
def test_never_visits_fewer_places_and_is_back_in_time(case, legacy_dataset):
    trip, _ = run_planner(case, legacy_dataset)

    assert trip.visited_count >= case["visited"]
    assert all(day.return_sec <= CUT_OFF for day in trip.days)


def test_drives_less_overall_while_visiting_more(legacy_dataset):
    ours = theirs = visited_ours = visited_theirs = 0
    for case in GOLDEN:
        trip, travel = run_planner(case, legacy_dataset)
        ours += trip.travel_seconds
        theirs += thesis_travel_seconds(case, travel)
        visited_ours += trip.visited_count
        visited_theirs += case["visited"]

    assert visited_ours > visited_theirs
    assert ours < theirs

import random

import pytest

from app.algorithms.cheapest_insertion import Stop, Weights, plan_itinerary

HOTEL = 100
EVENING = 20 * 3600
LEG = 600
START = 8 * 3600


class ScriptedRandom(random.Random):
    """Returns the given picks, in order, instead of random choices."""

    def __init__(self, *picks: int):
        super().__init__(0)
        self._picks = list(picks)

    def choice(self, seq):
        pick = self._picks.pop(0)
        assert pick in seq
        return pick


def stop(id, rating=4.0, price=0, visit=1800, closes_at=EVENING):
    return Stop(id, rating, price, visit, closes_at)


def world(*stops):
    """Every pair of distinct nodes, hotel included, is LEG seconds apart."""
    nodes = [HOTEL, *(s.id for s in stops)]
    return {(a, b): LEG for a in nodes for b in nodes if a != b}


def order(day):
    return [s.place_id for s in day.stops]


def test_single_stop_is_a_round_trip():
    stops = [stop(1)]
    result = plan_itinerary(HOTEL, stops, world(*stops), rng=ScriptedRandom(1))

    (day,) = result.days
    (visit,) = day.stops
    assert day.departure_sec == START
    assert visit.arrival_sec == START + LEG
    assert visit.departure_sec == START + LEG + 1800
    assert day.return_sec == START + LEG + 1800 + LEG


def test_highest_rated_stop_is_inserted_first_into_the_first_free_leg():
    stops = [stop(1, rating=3.0), stop(2, rating=4.7), stop(3, rating=4.0)]
    weights = Weights(time=0, rating=1, price=0)
    result = plan_itinerary(HOTEL, stops, world(*stops), weights, days=1, rng=ScriptedRandom(1))

    # 2 goes after 1 (leg 1->hotel), then 3 goes into the first leg of the new route (hotel->1).
    assert order(result.days[0]) == [3, 1, 2]
    assert [s.arrival_sec for s in result.days[0].stops] == [29400, 31800, 34200]
    assert result.days[0].return_sec == 36600


def test_time_weight_prefers_short_visits():
    stops = [stop(1, visit=3600), stop(2, visit=1800), stop(3, visit=7200)]
    weights = Weights(time=1, rating=0, price=0)
    result = plan_itinerary(HOTEL, stops, world(*stops), weights, days=1, rng=ScriptedRandom(1))

    assert order(result.days[0]) == [3, 1, 2]  # 2 (shortest) was inserted before 3 (longest)


def test_stop_that_would_close_too_early_is_skipped():
    stops = [stop(1), stop(2, closes_at=START + 1000), stop(3)]
    result = plan_itinerary(HOTEL, stops, world(*stops), days=1, rng=ScriptedRandom(1))

    assert order(result.days[0]) == [1, 3]


def test_skipped_stop_can_start_the_next_day():
    stops = [stop(1), stop(2, closes_at=START + 1000)]
    result = plan_itinerary(HOTEL, stops, world(*stops), rng=ScriptedRandom(1, 2))

    assert [order(day) for day in result.days] == [[1], [2]]


def test_stops_run_out_before_days_do():
    stops = [stop(1), stop(2)]
    result = plan_itinerary(HOTEL, stops, world(*stops), days=3, rng=ScriptedRandom(1))

    assert len(result.days) == 1
    assert result.visited_count == 2


def test_same_seed_gives_same_itinerary():
    stops = [stop(i, rating=i % 5, price=i * 1000, visit=1800 * (1 + i % 3)) for i in range(1, 9)]
    travel = world(*stops)

    first = plan_itinerary(HOTEL, stops, travel, rng=random.Random(5))
    second = plan_itinerary(HOTEL, stops, travel, rng=random.Random(5))

    assert first == second


def test_every_stop_is_visited_at_most_once():
    stops = [stop(i, rating=i % 5, visit=1800 * (1 + i % 3)) for i in range(1, 13)]
    result = plan_itinerary(HOTEL, stops, world(*stops), rng=random.Random(9))

    visited = [place for day in result.days for place in order(day)]
    assert len(visited) == len(set(visited))


def test_fitness_is_the_mean_score_and_equal_visit_times_do_not_divide_by_zero():
    stops = [stop(1, rating=4.7, price=0, visit=3600)]
    result = plan_itinerary(HOTEL, stops, world(*stops), rng=ScriptedRandom(1))

    # rating 1, price 1, time 0 (all visits equal) -> (1 + 1 + 0) / 3
    assert result.fitness == pytest.approx(2 / 3)


def test_no_stops_gives_an_empty_itinerary():
    result = plan_itinerary(HOTEL, [], {})

    assert result.days == ()
    assert result.fitness == 0.0


def test_missing_travel_time_is_rejected():
    stops = [stop(1), stop(2)]
    travel = world(*stops)
    del travel[(2, HOTEL)]

    with pytest.raises(ValueError, match=r"\[2\]"):
        plan_itinerary(HOTEL, stops, travel)


def test_duplicate_stop_ids_are_rejected():
    stops = [stop(1), stop(1)]

    with pytest.raises(ValueError, match="unique"):
        plan_itinerary(HOTEL, stops, world(stop(1)))

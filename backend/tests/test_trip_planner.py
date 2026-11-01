import itertools
import math
import random

import pytest

from app.algorithms.trip_planner import Attraction, Weights, plan_trip, score_attractions

HOTEL = 100
HOUR = 3600
MONDAY, TUESDAY = 0, 1


def line_world(**positions: int):
    """Hotel at 0, attractions on a line at the given positions (`a1=10` -> id 1); 60 s per unit."""
    spots = {HOTEL: 0, **{int(name[1:]): pos for name, pos in positions.items()}}
    return {(a, b): abs(spots[a] - spots[b]) * 60 for a in spots for b in spots if a != b}


def visit(id, minutes=30, **kwargs):
    return Attraction(id, minutes * 60, **kwargs)


def ids(day):
    return [stop.place_id for stop in day.stops]


def test_single_attraction_schedule():
    trip = plan_trip(HOTEL, [visit(1)], line_world(a1=10))

    (day,) = trip.days
    (stop,) = day.stops
    assert (day.day, day.departure_sec) == (0, 8 * HOUR)
    assert (stop.arrival_sec, stop.start_sec, stop.departure_sec) == (8 * HOUR + 600, 8 * HOUR + 600, 8 * HOUR + 2400)
    assert (day.return_sec, day.travel_seconds) == (8 * HOUR + 3000, 1200)
    assert trip.unscheduled == ()


def test_leaves_late_instead_of_waiting_at_the_first_place():
    opens_at_ten = {MONDAY: (10 * HOUR, 17 * HOUR)}
    trip = plan_trip(HOTEL, [visit(1, hours=opens_at_ten)], line_world(a1=10), start_weekday=MONDAY)

    (day,) = trip.days
    assert day.departure_sec == 10 * HOUR - 600
    assert day.stops[0].arrival_sec == day.stops[0].start_sec == 10 * HOUR


def test_prefers_the_order_that_avoids_waiting_for_a_late_opening():
    late = {MONDAY: (12 * HOUR, 20 * HOUR)}
    attractions = [visit(1), visit(2, hours=late)]
    trip = plan_trip(HOTEL, attractions, line_world(a1=10, a2=20), days=1, start_weekday=MONDAY)

    (day,) = trip.days
    assert ids(day) == [2, 1]
    assert day.departure_sec == 12 * HOUR - 1200
    assert all(stop.start_sec == stop.arrival_sec for stop in day.stops)
    assert day.return_sec == 12 * HOUR + 4800  # 13:20


def test_closed_on_the_travel_day_is_unavailable():
    tuesdays_only = {TUESDAY: (8 * HOUR, 17 * HOUR)}
    trip = plan_trip(HOTEL, [visit(1, hours=tuesdays_only)], line_world(a1=10), days=1, start_weekday=MONDAY)

    assert trip.days == ()
    assert [(u.place_id, u.reason) for u in trip.unscheduled] == [(1, "unavailable")]


def test_weekday_hours_move_the_visit_to_the_open_day():
    tuesdays_only = {TUESDAY: (8 * HOUR, 17 * HOUR)}
    trip = plan_trip(HOTEL, [visit(1, hours=tuesdays_only)], line_world(a1=10), days=3, start_weekday=MONDAY)

    assert [(day.day, ids(day)) for day in trip.days] == [(1, [1])]


def test_visit_longer_than_the_opening_window_is_unavailable():
    short_window = {MONDAY: (9 * HOUR, 10 * HOUR)}
    trip = plan_trip(HOTEL, [visit(1, minutes=120, hours=short_window)], line_world(a1=10), start_weekday=MONDAY)

    assert [(u.place_id, u.reason) for u in trip.unscheduled] == [(1, "unavailable")]


def test_unknown_hours_mean_open_all_day_but_the_day_still_ends():
    trip = plan_trip(HOTEL, [visit(1, minutes=14 * 60)], line_world(a1=10))  # a 14 h visit cannot fit 08:00-20:00

    assert [(u.place_id, u.reason) for u in trip.unscheduled] == [(1, "unavailable")]


def test_route_follows_the_line_whatever_the_insertion_order():
    attractions = [visit(1), visit(2), visit(3)]
    trip = plan_trip(HOTEL, attractions, line_world(a1=10, a2=20, a3=30), days=1)

    assert trip.days[0].travel_seconds == 2 * 30 * 60  # out to 30 and straight back


def test_nearby_attractions_share_a_day():
    # East is 1 and 3, west is 2 and 4: the priority order alternates sides, and going to the other side
    # through the hotel costs exactly as much as a new round trip, so only seeding keeps the sides apart.
    attractions = [visit(i, 60) for i in range(1, 5)]
    east_and_west = line_world(a1=10, a2=-10, a3=11, a4=-11)

    trip = plan_trip(HOTEL, attractions, east_and_west, days=2)

    assert sorted(sorted(ids(day)) for day in trip.days) == [[1, 3], [2, 4]]
    assert trip.travel_seconds == 2 * (11 * 60) * 2  # two out-and-back trips, no zig-zag across the hotel


@pytest.mark.parametrize("seed", range(25))
def test_a_day_is_sequenced_optimally(seed):
    rng = random.Random(seed)
    spots = {i: (rng.uniform(0, 30), rng.uniform(0, 30)) for i in range(1, 7)}
    spots[HOTEL] = (15.0, 15.0)
    # Euclidean distance plus a little asymmetry, like real driving times
    travel = {
        (a, b): round(math.dist(spots[a], spots[b]) * 60) + rng.randint(0, 120)
        for a in spots
        for b in spots
        if a != b
    }
    attractions = [visit(i, minutes=20 + 10 * i) for i in range(1, 7)]

    trip = plan_trip(HOTEL, attractions, travel, days=1, day_end=24 * HOUR)

    def route_travel(order):
        nodes = [HOTEL, *order, HOTEL]
        return sum(travel[(a, b)] for a, b in zip(nodes, nodes[1:]))

    assert trip.visited_count == 6
    assert trip.days[0].travel_seconds == min(route_travel(order) for order in itertools.permutations(range(1, 7)))


def test_lowest_scoring_attraction_is_the_one_left_out():
    attractions = [visit(1, 60, rating=5), visit(2, 60, rating=4), visit(3, 60, rating=3)]
    weights = Weights(time=0, rating=1, price=0)
    trip = plan_trip(HOTEL, attractions, line_world(a1=10, a2=11, a3=12), weights, days=1, day_end=37800)

    assert sorted(ids(trip.days[0])) == [1, 2]
    assert [(u.place_id, u.reason) for u in trip.unscheduled] == [(3, "no_room")]


def test_default_spreads_a_light_load_over_the_days_but_unlimited_packs_day_one():
    attractions = [visit(i, 60) for i in range(1, 9)]
    travel = line_world(**{f"a{i}": 4 + i for i in range(1, 9)})

    packed = plan_trip(HOTEL, attractions, travel, load_limit=math.inf)
    spread = plan_trip(HOTEL, attractions, travel)

    assert len(packed.days) == 1
    assert sorted(len(day.stops) for day in spread.days) == [2, 3, 3]
    assert spread.visited_count == packed.visited_count == 8


def test_the_load_cap_gives_way_rather_than_dropping_an_attraction():
    # 4 x 3.5 h over 3 days: the cap (1.25 x 4.67 h = 5.8 h) allows one visit per day, so the fourth
    # only fits by doubling up a day (7 h plus driving still fits 08:00-20:00).
    attractions = [visit(i, 210) for i in range(1, 5)]
    travel = line_world(a1=2, a2=3, a3=4, a4=5)

    capped = plan_trip(HOTEL, attractions, travel, days=3, load_limit=1.25)  # this strategy alone, not the auto pick

    assert capped.visited_count == 4
    assert sorted(len(day.stops) for day in capped.days) == [1, 1, 2]


def test_every_attraction_is_either_scheduled_or_reported_once():
    rng = random.Random(3)
    attractions = [visit(i, minutes=rng.choice([30, 90, 180, 300])) for i in range(1, 16)]
    travel = line_world(**{f"a{i}": rng.randint(5, 60) for i in range(1, 16)})

    trip = plan_trip(HOTEL, attractions, travel, days=2)

    scheduled = [place for day in trip.days for place in ids(day)]
    reported = [u.place_id for u in trip.unscheduled]
    assert sorted(scheduled + reported) == list(range(1, 16))
    assert trip.unscheduled  # the instance is meant to overflow two days


def test_schedules_never_overlap_or_break_the_day_window():
    rng = random.Random(8)
    attractions = [visit(i, minutes=rng.choice([30, 90, 180]), hours={d: (9 * HOUR, 17 * HOUR) for d in range(7)}) for i in range(1, 13)]
    travel = line_world(**{f"a{i}": rng.randint(5, 40) for i in range(1, 13)})

    trip = plan_trip(HOTEL, attractions, travel, days=3, day_end=19 * HOUR)

    assert trip.days
    for day in trip.days:
        clock = day.departure_sec
        for stop in day.stops:
            assert stop.arrival_sec >= clock
            assert stop.start_sec >= max(stop.arrival_sec, 9 * HOUR)
            assert stop.departure_sec <= 17 * HOUR
            clock = stop.departure_sec
        assert clock < day.return_sec <= 19 * HOUR


def test_planning_is_deterministic():
    attractions = [visit(i, minutes=30 + 15 * i, rating=i % 5) for i in range(1, 10)]
    travel = line_world(**{f"a{i}": 7 * i % 23 + 3 for i in range(1, 10)})

    assert plan_trip(HOTEL, attractions, travel) == plan_trip(HOTEL, attractions, travel)


def test_no_attractions_gives_an_empty_trip():
    trip = plan_trip(HOTEL, [], {})

    assert (trip.days, trip.unscheduled, trip.score) == ((), (), 0.0)


class TestScores:
    def test_better_rating_cheaper_ticket_and_shorter_visit_score_higher(self):
        by_rating = score_attractions([visit(1, rating=5), visit(2, rating=2)], Weights(time=0, rating=1, price=0))
        by_price = score_attractions([visit(1, ticket_price=0), visit(2, ticket_price=50_000)], Weights(0, 0, 1))
        by_time = score_attractions([visit(1, minutes=30), visit(2, minutes=180)], Weights(1, 0, 0))

        assert by_rating[1] > by_rating[2]
        assert by_price[1] > by_price[2]
        assert by_time[1] > by_time[2]

    def test_scores_stay_between_zero_and_one(self):
        attractions = [visit(i, minutes=30 * i, rating=i % 6, ticket_price=i * 7_000) for i in range(1, 9)]

        for weights in (Weights(), Weights(1, 0, 0), Weights(0.2, 0.9, 0.4)):
            assert all(0 <= score <= 1 for score in score_attractions(attractions, weights).values())

    def test_unknown_rating_is_neutral_not_worst(self):
        scores = score_attractions([visit(1, rating=5), visit(2, rating=3), visit(3, rating=None)], Weights(0, 1, 0))

        assert scores[2] < scores[3] < scores[1]

    def test_all_zero_weights_fall_back_to_equal_weights(self):
        attractions = [visit(1, rating=5), visit(2, rating=2)]

        assert score_attractions(attractions, Weights(0, 0, 0)) == score_attractions(attractions, Weights(1, 1, 1))

    def test_identical_attractions_do_not_divide_by_zero(self):
        # nothing to tell them apart: every criterion is neutral (0.5)
        assert score_attractions([visit(1), visit(2)]) == {1: pytest.approx(0.5), 2: pytest.approx(0.5)}


class TestValidation:
    def test_days_must_be_positive(self):
        with pytest.raises(ValueError, match="days"):
            plan_trip(HOTEL, [visit(1)], line_world(a1=1), days=0)

    def test_load_limit_must_be_positive(self):
        with pytest.raises(ValueError, match="load_limit"):
            plan_trip(HOTEL, [visit(1)], line_world(a1=1), load_limit=0)

    def test_day_window_must_be_sane(self):
        with pytest.raises(ValueError, match="start before end"):
            plan_trip(HOTEL, [visit(1)], line_world(a1=1), day_start=20 * HOUR, day_end=8 * HOUR)

    def test_duplicate_ids(self):
        with pytest.raises(ValueError, match="unique"):
            plan_trip(HOTEL, [visit(1), visit(1)], line_world(a1=1))

    def test_hotel_cannot_be_an_attraction(self):
        with pytest.raises(ValueError, match="hotel"):
            plan_trip(HOTEL, [visit(HOTEL)], line_world(a1=1))

    def test_missing_travel_time_names_the_places(self):
        travel = line_world(a1=1, a2=2)
        del travel[(2, 1)]

        with pytest.raises(ValueError, match=r"\[2\]"):
            plan_trip(HOTEL, [visit(1), visit(2)], travel)

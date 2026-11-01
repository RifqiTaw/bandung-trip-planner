"""Multi-day trip planner: MAUT-prioritised cheapest insertion with real time windows.

Successor of the thesis algorithm (see cheapest_insertion.py, kept as the tested reference). What changed:

- Cheapest means cheapest: an attraction goes into the day and position where it adds the least
  driving and waiting time. In the thesis, travel time never influenced which place was chosen.
- Attractions are handled in order of their MAUT score, so when not everything fits the lowest
  scoring ones are the ones left out (and reported, with a reason).
- Every schedule is checked in full: opening hours per weekday (closed days included), waiting for
  a place to open, finishing each visit before closing and being back at the hotel by the end of the
  day. The thesis only checked the clock before each insertion and ignored opening times.
- Each day is re-sequenced optimally once it is small enough, then leftovers get another chance.
- Deterministic: no random start place.
- Visiting time is spread over the days (`load_limit`) instead of packing day 1 until it is full.
  Nearby attractions still end up on the same day because placement is by added travel time.
- No single placement rule is best everywhere: capping the load keeps neighbours together when there is
  slack, while penalising long days fits more in when the days are tight. By default several strategies
  are run and the plan with the highest total score wins; on a tie the earlier (neighbour-friendly) one.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

DAY_SECONDS = 86_400
RATING_SCALE = 5.0
# Days with at most this many stops are re-sequenced by trying every order.
MAX_EXACT_STOPS = 7
# (load limit, long-day penalty, seeded) strategies tried when no load limit is given, in order of preference.
# The penalty adds that fraction of the resulting day length to the cost of a placement. Seeded means every
# day first gets one attraction, chosen far apart from the other days' seeds, so the rest join the nearest day.
AUTO_STRATEGIES = ((1.25, 0.0, True), (math.inf, 0.5, False), (math.inf, 0.0, False))

# Directed driving time in seconds, keyed by (origin id, destination id); the hotel is a node too.
TravelTimes = Mapping[tuple[int, int], int]

Reason = Literal["unavailable", "no_room"]


@dataclass(frozen=True, slots=True)
class Attraction:
    id: int
    visit_seconds: int
    rating: float | None = None  # 0-5, None = unknown
    ticket_price: int = 0  # IDR
    # weekday (0 = Monday) -> (opens, closes) in seconds after midnight.
    # None = opening hours unknown, assumed open all day. A weekday missing from a mapping = closed.
    hours: Mapping[int, tuple[int, int]] | None = None


@dataclass(frozen=True, slots=True)
class Weights:
    """Relative importance of each criterion; only the proportions matter."""

    time: float = 1.0  # prefer short visits
    rating: float = 1.0
    price: float = 1.0  # prefer cheap tickets


@dataclass(frozen=True, slots=True)
class PlannedStop:
    place_id: int
    arrival_sec: int
    start_sec: int  # when the visit starts; later than arrival if the place was not open yet
    departure_sec: int
    score: float  # MAUT score, 0-1


@dataclass(frozen=True, slots=True)
class DayPlan:
    day: int  # 0-based index into the trip
    departure_sec: int  # leaving the hotel
    stops: tuple[PlannedStop, ...]
    return_sec: int  # back at the hotel
    travel_seconds: int


@dataclass(frozen=True, slots=True)
class Unscheduled:
    place_id: int
    # unavailable: cannot be visited on any day of the trip, not even alone (closed, too short a window)
    # no_room: possible in principle, but the days are full
    reason: Reason


@dataclass(frozen=True, slots=True)
class Trip:
    days: tuple[DayPlan, ...]  # only days that have stops
    unscheduled: tuple[Unscheduled, ...]
    score: float  # mean MAUT score of the scheduled attractions

    @property
    def visited_count(self) -> int:
        return sum(len(day.stops) for day in self.days)

    @property
    def travel_seconds(self) -> int:
        return sum(day.travel_seconds for day in self.days)

    @property
    def total_score(self) -> float:
        return sum(stop.score for day in self.days for stop in day.stops)


def score_attractions(attractions: Sequence[Attraction], weights: Weights = Weights()) -> dict[int, float]:
    """Multi-attribute utility of each attraction relative to the others, 0 (worst) to 1 (best)."""
    rated = [a.rating for a in attractions if a.rating]
    neutral_rating = sum(rated) / len(rated) if rated else RATING_SCALE / 2
    prices = [a.ticket_price for a in attractions]
    visits = [a.visit_seconds for a in attractions]

    def cheaper_is_better(value: float, values: list[int]) -> float:
        low, high = min(values), max(values)
        return (high - value) / (high - low) if high > low else 0.5

    total = weights.time + weights.rating + weights.price
    if total <= 0:
        weights, total = Weights(), 3.0
    return {
        a.id: (
            weights.rating * ((a.rating or neutral_rating) / RATING_SCALE)
            + weights.price * cheaper_is_better(a.ticket_price, prices)
            + weights.time * cheaper_is_better(a.visit_seconds, visits)
        )
        / total
        for a in attractions
    }


def plan_trip(
    hotel_id: int,
    attractions: Sequence[Attraction],
    travel: TravelTimes,
    weights: Weights = Weights(),
    *,
    days: int = 3,
    start_weekday: int = 0,
    day_start: int = 8 * 3600,
    day_end: int = 20 * 3600,
    load_limit: float | None = None,
) -> Trip:
    """Plan up to `days` day trips from the hotel, visiting each attraction at most once.

    `day_start` is the earliest the day can begin; `day_end` is when the traveller must be back.
    `load_limit` caps the visiting time of a day at that multiple of the average per day (never below
    the longest single visit); attractions that cannot be placed under the cap are placed without it.
    math.inf means no cap, so day 1 is filled first. None runs AUTO_STRATEGIES and keeps the plan with
    the highest total score.
    """
    if days < 1:
        raise ValueError("days must be at least 1")
    if not 0 <= day_start < day_end <= DAY_SECONDS:
        raise ValueError("the day must start and end within 00:00-24:00, start before end")
    if load_limit is not None and load_limit <= 0:
        raise ValueError("load_limit must be positive")
    ids = [a.id for a in attractions]
    if len(set(ids)) != len(ids):
        raise ValueError("attraction ids must be unique")
    if hotel_id in ids:
        raise ValueError("the hotel cannot also be an attraction")
    nodes = [hotel_id, *ids]
    missing = sorted({a for a in nodes for b in nodes if a != b and (a, b) not in travel})
    if missing:
        raise ValueError(f"missing travel times from places {missing}")
    if not attractions:
        return Trip(days=(), unscheduled=(), score=0.0)

    scores = score_attractions(attractions, weights)
    ctx = _Context(hotel_id, {a.id: a for a in attractions}, travel, day_start, day_end)
    weekdays = [(start_weekday + d) % 7 for d in range(days)]
    average_visiting = sum(a.visit_seconds for a in attractions) / days
    longest_visit = max(a.visit_seconds for a in attractions)
    strategies = AUTO_STRATEGIES if load_limit is None else ((load_limit, 0.0, math.isfinite(load_limit)),)
    trips = [
        _plan(ctx, scores, days, weekdays, max(average_visiting * limit, longest_visit), penalty, seeded)
        for limit, penalty, seeded in strategies
    ]
    # max() keeps the first of equal trips, i.e. the most preferred strategy; rounding ignores float noise.
    return max(trips, key=lambda trip: round(trip.total_score, 9))


def _plan(
    ctx: _Context,
    scores: dict[int, float],
    days: int,
    weekdays: list[int],
    visiting_cap: float,
    penalty: float,
    seeded: bool,
) -> Trip:
    routes: list[list[int]] = [[] for _ in range(days)]
    runs: list[_Run | None] = [None] * days
    visiting = [0] * days  # seconds of visiting per day, the quantity that is capped

    def best_slot(place_id: int, cap: float) -> tuple[int, int, _Run] | None:
        visit = ctx.by_id[place_id].visit_seconds
        best: tuple[tuple[float, int, int], _Run] | None = None
        for d in range(days):
            if visiting[d] + visit > cap:
                continue
            before = runs[d].duration if runs[d] else 0
            for position in range(len(routes[d]) + 1):
                run = ctx.simulate([*routes[d][:position], place_id, *routes[d][position:]], weekdays[d])
                if run is None:
                    continue
                added = run.duration - before - visit  # extra driving and waiting
                cost = added + penalty * run.duration
                if best is None or (cost, d, position) < best[0]:
                    best = ((cost, d, position), run)
        return None if best is None else (best[0][1], best[0][2], best[1])

    def place_pending(cap: float) -> bool:
        placed = False
        for place_id in list(pending):
            slot = best_slot(place_id, cap)
            if slot is not None:
                d, position, run = slot
                routes[d].insert(position, place_id)
                runs[d] = run
                visiting[d] += ctx.by_id[place_id].visit_seconds
                pending.remove(place_id)
                placed = True
        return placed

    def optimise(d: int) -> None:
        route = routes[d]
        if not 2 <= len(route) <= MAX_EXACT_STOPS:
            return
        best_run = runs[d]
        best_route = route
        for order in itertools.permutations(route):
            run = ctx.simulate(order, weekdays[d])
            if run is not None and run.duration < best_run.duration:
                best_run, best_route = run, list(order)
        routes[d], runs[d] = best_route, best_run

    pending = sorted(ctx.by_id, key=lambda place_id: (-scores[place_id], place_id))
    if seeded:
        seeds: list[int] = []
        for d in range(days):
            options = [p for p in pending if ctx.simulate([p], weekdays[d])]
            if not options:
                continue
            # The best attraction first, then each time the one farthest from every seed so far
            # (max() keeps the first of equals, i.e. the higher score).
            seed = options[0] if not seeds else max(options, key=lambda p: min(ctx.apart(p, s) for s in seeds))
            routes[d].append(seed)
            runs[d] = ctx.simulate([seed], weekdays[d])
            visiting[d] += ctx.by_id[seed].visit_seconds
            pending.remove(seed)
            seeds.append(seed)

    while pending:
        # Leftovers that do not fit under the cap are placed without it rather than dropped.
        placed = place_pending(visiting_cap) or place_pending(math.inf)
        for d in range(days):
            optimise(d)
        if not placed:
            break  # a re-sequencing pass already ran, so leftovers have had their second chance

    unscheduled = tuple(
        Unscheduled(
            place_id,
            "no_room" if any(ctx.simulate([place_id], weekdays[d]) for d in range(days)) else "unavailable",
        )
        for place_id in pending
    )
    day_plans = tuple(
        DayPlan(
            day=d,
            departure_sec=run.departure,
            stops=tuple(
                PlannedStop(place_id, arrival, start, departure, scores[place_id])
                for place_id, arrival, start, departure in run.stops
            ),
            return_sec=run.returned,
            travel_seconds=run.travel,
        )
        for d, run in enumerate(runs)
        if run is not None
    )
    scheduled = [stop.score for plan in day_plans for stop in plan.stops]
    return Trip(days=day_plans, unscheduled=unscheduled, score=sum(scheduled) / len(scheduled) if scheduled else 0.0)


@dataclass(frozen=True, slots=True)
class _Run:
    """A simulated day."""

    departure: int
    stops: tuple[tuple[int, int, int, int], ...]  # (place id, arrival, start, departure)
    returned: int
    travel: int

    @property
    def duration(self) -> int:
        return self.returned - self.departure


class _Context:
    def __init__(
        self, hotel_id: int, by_id: dict[int, Attraction], travel: TravelTimes, day_start: int, day_end: int
    ) -> None:
        self.hotel_id = hotel_id
        self.by_id = by_id
        self.travel = travel
        self.day_start = day_start
        self.day_end = day_end

    def apart(self, a: int, b: int) -> int:
        """Round-trip driving time between two places, a rough measure of how far apart they are."""
        return self.travel[(a, b)] + self.travel[(b, a)]

    def window(self, place_id: int, weekday: int) -> tuple[int, int] | None:
        hours = self.by_id[place_id].hours
        return (0, DAY_SECONDS) if hours is None else hours.get(weekday)

    def simulate(self, route: Sequence[int], weekday: int) -> _Run | None:
        """Drive the route; None if a place is closed, a visit overruns closing or the day runs late."""
        first_window = self.window(route[0], weekday)
        if first_window is None:
            return None
        # Leave late enough not to wait at the first place; the rest of the day is unaffected by this.
        departure = max(self.day_start, first_window[0] - self.travel[(self.hotel_id, route[0])])
        clock, here, travelled = departure, self.hotel_id, 0
        stops = []
        for place_id in route:
            window = self.window(place_id, weekday)
            if window is None:
                return None
            leg = self.travel[(here, place_id)]
            clock += leg
            travelled += leg
            arrival = clock
            start = max(arrival, window[0])
            clock = start + self.by_id[place_id].visit_seconds
            if clock > window[1]:
                return None
            stops.append((place_id, arrival, start, clock))
            here = place_id
        leg = self.travel[(here, self.hotel_id)]
        clock += leg
        travelled += leg
        if clock > self.day_end:
            return None
        return _Run(departure, tuple(stops), clock, travelled)

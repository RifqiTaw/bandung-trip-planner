"""Cheapest Insertion Heuristic with MAUT scoring.

Port of the thesis algorithm (Algo-Cheapest/cheapest.py) as a pure function: no database, clock or
global random state. With the default arguments it produces the same itineraries as the original
code for the same random seed; tests/test_legacy_parity.py checks this against recorded output.

Per day:
1. Pick a random unvisited attraction and start with the round trip hotel -> attraction -> hotel.
2. Look at every leg a -> b of the route and every unvisited attraction x that is reachable from a
   and still fits before it closes. The candidate with the highest MAUT score wins and is inserted
   into the first leg (in route order) where it fits: a -> b becomes a -> x -> b.
   Repeat until nothing fits.

Quirks of the original that are kept on purpose, so results stay comparable with the thesis:
- Travel time never influences which attraction is chosen, only whether it fits.
- "Fits" means closes_at > clock + visit + leg, where clock is the start time plus all travel and
  visit time already in the route (including the way back to the hotel).
- The first attraction of a day is not checked against its closing time, and opening times are ignored.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

DEFAULT_DAYS = 3
DEFAULT_START_SEC = 8 * 3600

# Normalisation constants hard-coded in the thesis code: top of the rating scale in the dataset
# and the price (IDR) that scores 0.
LEGACY_RATING_MAX = 4.7
LEGACY_PRICE_MAX = 50_000

# Directed travel time in seconds, keyed by (origin id, destination id); the hotel is a node too.
TravelTimes = Mapping[tuple[int, int], int]


@dataclass(frozen=True, slots=True)
class Stop:
    """An attraction as the planner sees it."""

    id: int
    rating: float  # 0 when unknown
    ticket_price: int  # IDR
    visit_seconds: int
    closes_at: int  # seconds after midnight


@dataclass(frozen=True, slots=True)
class Weights:
    """How much each criterion matters, typically 0-1."""

    time: float = 1.0  # prefer attractions with a short visit
    rating: float = 1.0
    price: float = 1.0  # prefer cheap tickets


@dataclass(frozen=True, slots=True)
class PlannedStop:
    place_id: int
    arrival_sec: int
    departure_sec: int


@dataclass(frozen=True, slots=True)
class DayPlan:
    departure_sec: int  # leaving the hotel
    stops: tuple[PlannedStop, ...]
    return_sec: int  # back at the hotel


@dataclass(frozen=True, slots=True)
class Itinerary:
    days: tuple[DayPlan, ...]  # only days that have stops; fewer than requested if places run out
    fitness: float  # mean MAUT score of everything that was picked

    @property
    def visited_count(self) -> int:
        return sum(len(day.stops) for day in self.days)


def maut_score(
    stop: Stop,
    weights: Weights,
    *,
    shortest_visit: int,
    longest_visit: int,
    rating_max: float = LEGACY_RATING_MAX,
    price_max: float = LEGACY_PRICE_MAX,
) -> float:
    """Multi-attribute utility of one attraction; each criterion is normalised to roughly 0-1."""
    rating = stop.rating / rating_max
    price = (stop.ticket_price - price_max) / -price_max
    if longest_visit == shortest_visit:
        time = 0.0  # all visits equally long: no information (the original divided by zero here)
    else:
        time = (stop.visit_seconds - longest_visit) / (shortest_visit - longest_visit)
    return ((weights.rating * rating) + (weights.price * price) + (weights.time * time)) / 3


def plan_itinerary(
    hotel_id: int,
    stops: Sequence[Stop],
    travel: TravelTimes,
    weights: Weights = Weights(),
    *,
    days: int = DEFAULT_DAYS,
    start_sec: int = DEFAULT_START_SEC,
    rng: random.Random | None = None,
    rating_max: float = LEGACY_RATING_MAX,
    price_max: float = LEGACY_PRICE_MAX,
) -> Itinerary:
    """Plan up to `days` day trips from `hotel_id` that together visit each stop at most once.

    Ties are broken by the order of `stops`, which is also the order random picks are drawn from.
    """
    if days < 1:
        raise ValueError("days must be at least 1")
    ids = [stop.id for stop in stops]
    if len(set(ids)) != len(ids):
        raise ValueError("stop ids must be unique")
    if hotel_id in ids:
        raise ValueError("the hotel cannot also be a stop")
    unreachable = [i for i in ids if (hotel_id, i) not in travel or (i, hotel_id) not in travel]
    if unreachable:
        raise ValueError(f"no travel time between the hotel and stops {unreachable}")
    if not stops:
        return Itinerary(days=(), fitness=0.0)

    rng = rng or random.Random()
    by_id = {stop.id: stop for stop in stops}
    shortest = min(stop.visit_seconds for stop in stops)
    longest = max(stop.visit_seconds for stop in stops)
    scores = {
        stop.id: maut_score(
            stop, weights, shortest_visit=shortest, longest_visit=longest, rating_max=rating_max, price_max=price_max
        )
        for stop in stops
    }

    visited: set[int] = set()
    picked_scores: list[float] = []
    plans: list[DayPlan] = []
    for _ in range(days):
        if len(visited) == len(ids):
            break
        first = rng.choice(ids)
        while first in visited:
            first = rng.choice(ids)
        visited.add(first)
        picked_scores.append(scores[first])
        route = _grow_route(first, hotel_id, ids, by_id, scores, travel, visited, picked_scores, start_sec)
        plans.append(_schedule(route, hotel_id, by_id, travel, start_sec))

    return Itinerary(days=tuple(plans), fitness=sum(picked_scores) / len(picked_scores))


def _grow_route(
    first: int,
    hotel_id: int,
    ids: list[int],
    by_id: dict[int, Stop],
    scores: dict[int, float],
    travel: TravelTimes,
    visited: set[int],
    picked_scores: list[float],
    start_sec: int,
) -> list[tuple[int, int]]:
    """Insert attractions into the round trip until none fits; returns the route as an unordered list of legs."""
    # Leg order matters: it decides which leg wins when several can take the same attraction.
    route = [(first, hotel_id), (hotel_id, first)]
    members = [first]
    clock = start_sec  # deliberately excludes the initial round trip, as in the original

    while True:
        best: tuple[float, int, int] | None = None  # (score, leg index, attraction id)
        for leg_index, (origin, destination) in enumerate(route):
            for candidate in ids:
                if candidate in visited or (origin, candidate) not in travel or (candidate, destination) not in travel:
                    continue
                stop = by_id[candidate]
                if stop.closes_at <= clock + stop.visit_seconds + travel[(origin, candidate)]:
                    continue
                if best is None or scores[candidate] > best[0]:
                    best = (scores[candidate], leg_index, candidate)
        if best is None:
            return route

        score, leg_index, candidate = best
        origin, destination = route[leg_index]
        route.append((origin, candidate))
        route.append((candidate, destination))
        del route[leg_index]
        visited.add(candidate)
        members.append(candidate)
        picked_scores.append(score)
        clock = start_sec + sum(travel[leg] for leg in route) + sum(by_id[m].visit_seconds for m in members)


def _schedule(
    route: list[tuple[int, int]], hotel_id: int, by_id: dict[int, Stop], travel: TravelTimes, start_sec: int
) -> DayPlan:
    """Walk the legs from the hotel and attach arrival and departure times."""
    next_node = dict(route)
    stops: list[PlannedStop] = []
    clock = start_sec
    node = hotel_id
    while True:
        following = next_node[node]
        clock += travel[(node, following)]
        if following == hotel_id:
            return DayPlan(departure_sec=start_sec, stops=tuple(stops), return_sec=clock)
        arrival = clock
        clock += by_id[following].visit_seconds
        stops.append(PlannedStop(place_id=following, arrival_sec=arrival, departure_sec=clock))
        node = following

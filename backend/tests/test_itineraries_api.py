"""POST /api/itineraries against the real database (skipped when it is unreachable or empty)."""

import re
from datetime import date, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.api.itineraries import _attraction
from app.db import engine
from app.main import app
from app.models import OpeningHours, Place

HOTEL = 32
LEMBANG = [17, 18, 19, 20, 21, 22, 25, 26]
BOSSCHA = 5  # only open on Saturdays in the data
ALL_ATTRACTIONS = [1, 2, 3, 5, 6, 7, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 25, 26, 27, 28]
MONDAY, SATURDAY = date(2026, 11, 2), date(2026, 11, 7)
CLOCK = re.compile(r"^\d\d:\d\d$")


@pytest.fixture(scope="module")
def client():
    try:
        with engine.connect() as connection:
            imported = connection.execute(select(func.count()).select_from(Place)).scalar()
    except OperationalError:
        pytest.skip("PostgreSQL is not reachable")
    if not imported:
        pytest.skip("legacy data has not been imported")
    return TestClient(app)


def place(**fields):
    defaults = {"id": 1, "kind": "attraction", "latitude": 0.0, "longitude": 0.0, "ticket_price": 0, "opening_hours": []}
    return Place(**{**defaults, **fields})


class TestPlaceToAttraction:
    def test_unknown_visit_time_defaults_to_an_hour(self):
        assert _attraction(place(visit_minutes=None)).visit_seconds == 3600
        assert _attraction(place(visit_minutes=90)).visit_seconds == 5400

    def test_no_opening_rows_means_hours_unknown(self):
        assert _attraction(place()).hours is None

    def test_rows_for_some_weekdays_leave_the_others_closed(self):
        hours = [OpeningHours(weekday=5, opens_at=time(9), closes_at=time(14))]

        assert _attraction(place(opening_hours=hours)).hours == {5: (9 * 3600, 14 * 3600)}

    def test_closing_at_midnight_means_the_end_of_the_day(self):
        hours = [OpeningHours(weekday=4, opens_at=time(18), closes_at=time(0))]

        assert _attraction(place(opening_hours=hours)).hours == {4: (18 * 3600, 86_400)}


def plan(client, **overrides):
    body = {"hotel_id": HOTEL, "place_ids": LEMBANG, "days": 3, "start_date": MONDAY.isoformat(), **overrides}
    return client.post("/api/itineraries", json=body)


def test_plans_a_multi_day_trip(client):
    response = plan(client)

    assert response.status_code == 200, response.text
    trip = response.json()
    assert trip["hotel"]["id"] == HOTEL
    assert trip["visited_count"] + len(trip["unscheduled"]) == len(LEMBANG)
    assert trip["visited_count"] >= 6  # these are all close to each other

    seen = []
    for index, day in enumerate(trip["days"]):
        assert date.fromisoformat(day["date"]) >= MONDAY
        assert day["weekday"] == date.fromisoformat(day["date"]).strftime("%A")
        assert CLOCK.match(day["hotel_departure"]) and CLOCK.match(day["hotel_return"])
        assert "08:00" <= day["hotel_departure"] < day["hotel_return"] <= "20:00"
        previous_departure = day["hotel_departure"]
        for stop in day["stops"]:
            assert previous_departure < stop["arrival"] <= stop["start"] < stop["departure"]
            assert stop["wait_minutes"] >= 0 and 0 <= stop["match"] <= 1
            previous_departure = stop["departure"]
            seen.append(stop["place"]["id"])
    assert len(seen) == len(set(seen)) and set(seen) <= set(LEMBANG)


def test_day_numbers_and_dates_line_up(client):
    trip = plan(client).json()

    for day in trip["days"]:
        assert date.fromisoformat(day["date"]) == MONDAY + timedelta(days=day["day"] - 1)


def test_closed_days_are_respected(client):
    on_monday = plan(client, place_ids=[BOSSCHA], days=1, start_date=MONDAY.isoformat()).json()
    on_saturday = plan(client, place_ids=[BOSSCHA], days=1, start_date=SATURDAY.isoformat()).json()

    assert on_monday["days"] == []
    assert [(u["place"]["id"], u["reason"]) for u in on_monday["unscheduled"]] == [(BOSSCHA, "unavailable")]
    (stop,) = on_saturday["days"][0]["stops"]
    assert "09:00" <= stop["start"] and stop["departure"] <= "14:00"
    assert on_saturday["days"][0]["weekday"] == "Saturday"


def test_a_trip_can_reach_a_day_when_the_place_is_open(client):
    trip = plan(client, place_ids=[BOSSCHA], days=7, start_date=MONDAY.isoformat()).json()

    (day,) = trip["days"]
    assert day["weekday"] == "Saturday" and day["day"] == 6


def test_weights_decide_which_attractions_are_kept_when_there_is_no_room(client):
    def kept(weights):
        trip = plan(client, place_ids=ALL_ATTRACTIONS, days=1, start_date=SATURDAY.isoformat(), weights=weights).json()
        assert trip["unscheduled"], "one day cannot hold everything"
        return [stop["place"] for day in trip["days"] for stop in day["stops"]]

    cheap = kept({"time": 0, "rating": 0, "price": 1})
    rated = kept({"time": 0, "rating": 1, "price": 0})

    def average(places, field):
        return sum(p[field] or 0 for p in places) / len(places)

    assert average(cheap, "ticket_price") < average(rated, "ticket_price")
    assert average(rated, "rating") > average(cheap, "rating")


def test_attraction_without_a_known_visit_time_gets_an_hour(client):
    situ_ciburuy = 3  # visit time missing in the legacy data

    (stop,) = plan(client, place_ids=[situ_ciburuy], days=1).json()["days"][0]["stops"]

    start, departure = (int(h) * 60 + int(m) for h, m in (t.split(":") for t in (stop["start"], stop["departure"])))
    assert departure - start == 60


def test_same_request_gives_the_same_trip(client):
    assert plan(client).json() == plan(client).json()


def test_start_date_defaults_to_today(client):
    body = {"hotel_id": HOTEL, "place_ids": LEMBANG[:2]}

    assert client.post("/api/itineraries", json=body).json()["start_date"] == date.today().isoformat()


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"place_ids": [17, 9999]}, "9999"),
        ({"place_ids": [HOTEL]}, "not attractions"),
        ({"hotel_id": 17}, "not a hotel"),
        ({"place_ids": [17, 17]}, "duplicates"),
        ({"place_ids": []}, "at least 1"),
        ({"days": 0}, "greater than or equal to 1"),
        ({"day_start": "20:00", "day_end": "08:00"}, "before"),
        ({"weights": {"price": 2}}, "less than or equal to 1"),
    ],
)
def test_rejects_bad_requests(client, overrides, message):
    response = plan(client, **overrides)

    assert response.status_code == 422
    assert message in response.text

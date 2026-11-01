"""The data imported into PostgreSQL must be what the original code read from MySQL.

Needs the database from docker-compose with the legacy data imported; skipped when it is not reachable.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import engine
from app.models import Place, TravelTime


@pytest.fixture(scope="module")
def session():
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("PostgreSQL is not reachable")
    with Session(bind=connection) as session:
        yield session
    connection.close()


def test_attractions_match(session, legacy_dataset):
    places = {p.id: p for p in session.scalars(select(Place).where(Place.kind == "attraction"))}

    assert set(places) == {legacy["id"] for legacy in legacy_dataset["places"]}
    for legacy in legacy_dataset["places"]:
        place = places[legacy["id"]]
        assert (place.rating or 0) == legacy["rating"], place.name
        assert place.ticket_price == legacy["ticket_price"], place.name
        assert (place.visit_minutes or 60) * 60 == legacy["visit_seconds"], place.name


def test_travel_times_match(session, legacy_dataset):
    imported = {(t.origin_id, t.destination_id): t.duration_sec for t in session.scalars(select(TravelTime))}
    legacy = {(a, b): seconds for a, b, seconds in legacy_dataset["travel"] if a != b}

    assert imported == legacy

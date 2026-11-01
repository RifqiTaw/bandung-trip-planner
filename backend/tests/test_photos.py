"""Photo data: every credit must be complete and reusable, and the database must carry it.

The photos come from Wikimedia Commons (see frontend/scripts/fetch-photos.mjs). Showing a photo without its
author and licence would break the licence terms, so these checks guard exactly that.
"""

import re

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import engine
from app.models import Place
from scripts.apply_photos import PHOTO_URL, apply_photos, load_photos

REUSABLE = re.compile(r"^(CC0|CC BY(-SA)? \d\.\d|Public domain)$")


def test_every_entry_is_reusable_and_credited():
    photos = load_photos()
    assert photos, "photos.json is empty"
    for slug, photo in photos.items():
        assert REUSABLE.match(photo["license"]), f"{slug}: licence {photo['license']!r}"
        assert photo["author"].strip(), slug
        assert photo["source_url"].startswith("https://commons.wikimedia.org/wiki/File:"), slug


@pytest.fixture
def session():
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("PostgreSQL is not reachable")
    transaction = connection.begin()
    with Session(bind=connection) as session:
        yield session
    transaction.rollback()  # apply_photos writes; leave the real data as it was
    connection.close()


def test_every_entry_matches_an_attraction(session):
    slugs = set(session.scalars(select(Place.slug).where(Place.kind == "attraction")))
    assert set(load_photos()) <= slugs


def test_apply_photos_sets_all_credit_columns(session):
    photos = load_photos()
    assert apply_photos(session) == len(photos)

    for slug, photo in photos.items():
        place = session.scalars(select(Place).where(Place.slug == slug)).one()
        assert place.photo_url == PHOTO_URL.format(slug=slug)
        assert place.photo_credit == photo["author"]
        assert place.photo_license == photo["license"]
        assert place.photo_source_url == photo["source_url"]


def test_places_without_a_photo_are_left_alone(session):
    apply_photos(session)
    session.flush()
    photos = load_photos()
    others = session.scalars(select(Place).where(Place.slug.not_in(photos))).all()
    assert others
    assert all(p.photo_url is None and p.photo_credit is None for p in others)

"""Import the original thesis data (MySQL `rekomendasi_wisata`) into PostgreSQL.

Usage (from the repo root):
    docker compose --profile legacy up -d legacy-mysql
    docker compose run --rm api python -m scripts.import_legacy

Re-running is safe: all imported tables are emptied first.
Only the `posts` table is imported (20 attractions + 20 hotels with a complete
travel-time matrix); `posts2` has no travel times and is skipped.
The photo credits (scripts/data/photos.json) are re-applied at the end, since all places are recreated.
Place ids are kept identical to the legacy `post_id` so results stay comparable
with the original algorithm.
"""

import json
import re
from datetime import timedelta, time
from pathlib import Path

from sqlalchemy import create_engine, delete, text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import engine
from app.models import Category, OpeningHours, Place, TravelTime, place_categories
from scripts.apply_photos import apply_photos

ENGLISH_ATTRACTIONS = json.loads((Path(__file__).parent / "data" / "attractions_en.json").read_text("utf-8"))

# legacy ms_category.cat_id -> (slug, English name)
CATEGORIES = {
    1: ("nature", "Nature"),
    2: ("shopping", "Shopping"),
    3: ("culture-heritage", "Culture & Heritage"),
    4: ("education", "Education"),
    5: ("activities", "Activities & Games"),
    6: ("history", "History"),
    7: ("theme-parks", "Theme Parks"),
}

WEEKDAYS = {"senin": 0, "selasa": 1, "rabu": 2, "kamis": 3, "jumat": 4, "sabtu": 5, "minggu": 6}


def as_time(value: timedelta) -> time:
    """MySQL TIME columns arrive as timedelta."""
    seconds = int(value.total_seconds())
    return time(seconds // 3600, seconds % 3600 // 60)


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("'", "")).strip("-")


def load_legacy() -> dict[str, list]:
    legacy = create_engine(settings.legacy_database_url)
    with legacy.connect() as conn:
        def rows(sql: str) -> list:
            return conn.execute(text(sql)).mappings().all()

        return {
            "posts": rows(
                "SELECT post_id, post_type, post_title_id, post_address, post_lat, post_long,"
                " post_rating, post_tarif, post_kunjungan_sec FROM posts"
            ),
            "post_categories": rows("SELECT pc_id_post, pc_id_cat FROM posts_cat"),
            "schedule": rows("SELECT pj_id_tempat, pj_hari, pj_jam_buka, pj_jam_tutup FROM posts_jadwal"),
            "matrix": rows("SELECT pt_a, pt_b, pt_waktu FROM posts_timematrix"),
            "hotel_matrix": rows(
                "SELECT pth_id_hotel, pth_id_location, pth_hotel2loc, pth_loc2hotel FROM posts_timematrix_hotel"
            ),
        }


def build_places(posts: list) -> list[Place]:
    places = []
    for post in posts:
        is_hotel = post["post_type"] == "hotel"
        english = ENGLISH_ATTRACTIONS.get(str(post["post_id"]), {})
        name = english.get("name", post["post_title_id"])
        places.append(
            Place(
                id=post["post_id"],
                kind="hotel" if is_hotel else "attraction",
                name=name,
                slug=slugify(name),
                address=post["post_address"] or None,
                latitude=float(post["post_lat"]),
                longitude=float(post["post_long"]),
                rating=post["post_rating"] or None,  # legacy 0 = unknown
                ticket_price=post["post_tarif"],
                visit_minutes=None if is_hotel else (post["post_kunjungan_sec"] // 60 or None),
                description=english.get("description"),
            )
        )
    return places


def build_opening_hours(schedule: list, place_ids: set[int]) -> list[OpeningHours]:
    hours = []
    for row in schedule:
        if row["pj_id_tempat"] not in place_ids:
            continue
        opens, closes = as_time(row["pj_jam_buka"]), as_time(row["pj_jam_tutup"])
        if opens == closes:  # legacy 00:00–00:00 means "unknown"
            continue
        hours.append(OpeningHours(place_id=row["pj_id_tempat"], weekday=WEEKDAYS[row["pj_hari"]], opens_at=opens, closes_at=closes))
    return hours


def build_travel_times(matrix: list, hotel_matrix: list) -> list[TravelTime]:
    times = [
        TravelTime(origin_id=row["pt_a"], destination_id=row["pt_b"], duration_sec=round(row["pt_waktu"]))
        for row in matrix
        if row["pt_a"] != row["pt_b"]
    ]
    for row in hotel_matrix:
        hotel, place = row["pth_id_hotel"], row["pth_id_location"]
        times.append(TravelTime(origin_id=hotel, destination_id=place, duration_sec=row["pth_hotel2loc"]))
        times.append(TravelTime(origin_id=place, destination_id=hotel, duration_sec=row["pth_loc2hotel"]))
    return times


def main() -> None:
    legacy = load_legacy()
    places = build_places(legacy["posts"])
    place_ids = {place.id for place in places}
    opening_hours = build_opening_hours(legacy["schedule"], place_ids)
    travel_times = build_travel_times(legacy["matrix"], legacy["hotel_matrix"])
    attractions = sum(place.kind == "attraction" for place in places)

    with Session(engine) as session, session.begin():
        for table in (TravelTime, OpeningHours, place_categories, Place, Category):
            session.execute(delete(table))

        session.add_all(Category(id=cat_id, slug=slug, name=name) for cat_id, (slug, name) in CATEGORIES.items())
        session.add_all(places)
        session.flush()
        photos = apply_photos(session)
        session.execute(
            place_categories.insert(),
            [
                {"place_id": row["pc_id_post"], "category_id": row["pc_id_cat"]}
                for row in legacy["post_categories"]
                if row["pc_id_post"] in place_ids
            ],
        )
        session.add_all(opening_hours)
        session.add_all(travel_times)

        # Ids were inserted explicitly; move the sequences past them.
        for table in ("places", "categories"):
            session.execute(text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), (SELECT MAX(id) FROM {table}))"))

    print(
        f"Imported {attractions} attractions, {len(places) - attractions} hotels, "
        f"{len(opening_hours)} opening-hour rows, {len(travel_times)} travel times, {photos} photos."
    )


if __name__ == "__main__":
    main()

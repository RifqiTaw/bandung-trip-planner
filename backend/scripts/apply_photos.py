"""Attach the Wikimedia Commons photos (scripts/data/photos.json) to the places.

Usage (from the repo root):
    docker compose run --rm api python -m scripts.apply_photos

Safe to repeat. `import_legacy` calls `apply_photos` too, because it recreates every place and would
otherwise drop the photos. The image files themselves live in `frontend/public/photos/<slug>.jpg`;
`frontend/scripts/fetch-photos.mjs` downloads them and writes photos.json.
"""

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import engine
from app.models import Place

PHOTOS_FILE = Path(__file__).parent / "data" / "photos.json"
PHOTO_URL = "/photos/{slug}.jpg"


def load_photos() -> dict[str, dict]:
    return json.loads(PHOTOS_FILE.read_text("utf-8"))


def apply_photos(session: Session) -> int:
    """Set the photo columns of every place that has an entry; returns how many were set."""
    photos = load_photos()
    places = session.scalars(select(Place).where(Place.slug.in_(photos))).all()
    for place in places:
        photo = photos[place.slug]
        place.photo_url = PHOTO_URL.format(slug=place.slug)
        place.photo_credit = photo["author"]
        place.photo_license = photo["license"]
        place.photo_source_url = photo["source_url"]
    return len(places)


def main() -> None:
    photos = load_photos()
    with Session(engine) as session, session.begin():
        applied = apply_photos(session)
    print(f"Attached {applied} photos ({len(photos) - applied} entries match no place).")


if __name__ == "__main__":
    main()

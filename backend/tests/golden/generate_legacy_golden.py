"""Record what the ORIGINAL thesis code (Algo-Cheapest) produces, to test the port against.

Runs the unmodified legacy sources against the legacy MySQL database and writes
  tests/fixtures/legacy_dataset.json  what the legacy code read from the database
  tests/fixtures/legacy_golden.json   what it returned for each case below

Only needed when the cases change; the fixtures are committed. From the repo root (PowerShell):

  docker compose --profile legacy up -d legacy-mysql
  docker run --rm --network container:wisata-planner-legacy-mysql-1 `
    -v "<path to Algo-Cheapest>:/legacy:ro" -v "${PWD}/backend/tests:/work" -e PYTHONDONTWRITEBYTECODE=1 `
    python:3.13-slim sh -c "pip install -q pymysql numpy matplotlib && python /work/golden/generate_legacy_golden.py"

(--network container:... makes the legacy code's hard-coded 127.0.0.1:3306 reach the MySQL container.)
"""

import contextlib
import io
import json
import random
import re
import sys
from pathlib import Path

LEGACY_SOURCES = Path("/legacy")
OUT = Path(__file__).resolve().parent.parent / "fixtures"

ATTRACTIONS = [1, 2, 3, 5, 6, 7, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 25, 26, 27, 28]
HOTELS = list(range(32, 52))

EQUAL = (1.0, 1.0, 1.0)
WEIGHTS = {
    "equal": EQUAL,
    "time": (1.0, 0.0, 0.0),
    "rating": (0.0, 1.0, 0.0),
    "price": (0.0, 0.0, 1.0),
    "mixed": (0.7, 0.3, 0.9),
}
LONG_VISITS = [2, 15, 16, 18, 19, 20, 26, 27]  # 2-5 h each: the 19:00 closing time starts to bind
SMALL = [1, 2, 3, 5, 6, 7]

# name -> (hotel, places, (time, rating, price) weights, seed)
CASES = {}
for label, weights in WEIGHTS.items():
    CASES[f"all-{label}-hotel32-seed1"] = (32, ATTRACTIONS, weights, 1)
for seed in range(11, 17):
    CASES[f"all-equal-hotel{30 + seed}-seed{seed}"] = (30 + seed, ATTRACTIONS, EQUAL, seed)
CASES["all-mixed-hotel50-seed2"] = (50, ATTRACTIONS, WEIGHTS["mixed"], 2)
CASES["all-time-hotel41-seed3"] = (41, ATTRACTIONS, WEIGHTS["time"], 3)
CASES["twelve-mixed-hotel35-seed4"] = (35, ATTRACTIONS[::2] + [17, 21], WEIGHTS["mixed"], 4)
CASES["long-visits-equal-hotel44-seed8"] = (44, LONG_VISITS, EQUAL, 8)
CASES["long-visits-price-hotel33-seed9"] = (33, LONG_VISITS, WEIGHTS["price"], 9)
CASES["six-equal-hotel40-seed5"] = (40, SMALL, EQUAL, 5)
CASES["four-rating-hotel44-seed6"] = (44, [17, 20, 21, 22], WEIGHTS["rating"], 6)
CASES["two-equal-hotel32-seed7"] = (32, [17, 25], EQUAL, 7)


def whole(seconds) -> int:
    assert seconds == int(seconds), f"non-integral travel time {seconds}"
    return int(seconds)


def main() -> None:
    sys.path.insert(0, str(LEGACY_SOURCES))
    import cheapest
    import run
    from koneksi import ConDB

    # The legacy code opens several connections per candidate it scores. Memoising the (read-only)
    # lookup changes how long it takes, not what it computes.
    original = ConDB.WisatabyID
    cache = {}

    def cached(self, idwisata):
        key = tuple(idwisata)
        if key not in cache:
            cache[key] = original(self, idwisata)
        return cache[key]

    ConDB.WisatabyID = cached

    db = ConDB()
    nodes = sorted(db.WisatabyID(ATTRACTIONS), key=lambda node: node._id)
    assert [node._id for node in nodes] == ATTRACTIONS
    travel = [[tm.titik_a, tm.titik_b, whole(tm.waktu)] for tm in db.TimeMatrixbyID(ATTRACTIONS)]
    for hotel in HOTELS:
        for tm in db.TMHfrombyID(hotel, ATTRACTIONS) + db.TMHtobyID(hotel, ATTRACTIONS):
            travel.append([tm.titik_a, tm.titik_b, whole(tm.waktu)])
    assert len({(a, b) for a, b, _ in travel}) == len(travel), "duplicate travel-time rows"

    dataset = {
        "places": [
            {
                "id": node._id,
                "rating": float(node.rating),
                "ticket_price": int(node.tarif),
                "visit_seconds": node.time,
                "closes_at": cheapest.totalseconds(node.tutup),
            }
            for node in nodes
        ],
        "travel": travel,
    }

    golden = []
    for name, (hotel, places, (w_time, w_rating, w_price), seed) in CASES.items():
        random.seed(seed)
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            routes, times = run.main(list(places), hotel, w_time, w_rating, w_price)
        text = captured.getvalue()
        golden.append(
            {
                "name": name,
                "hotel": hotel,
                "places": places,
                "weights": {"time": w_time, "rating": w_rating, "price": w_price},
                "seed": seed,
                "routes": routes,
                "times": times,
                "fitness": float(re.search(r"Fitness : +(\S+)", text).group(1)),
                "visited": int(re.search(r"Jumlah Kunjungan : +(\d+)", text).group(1)),
            }
        )
        print(f"{name}: visited {golden[-1]['visited']}/{len(places)}, days {[len(r) for r in routes]}")

    OUT.mkdir(exist_ok=True)
    (OUT / "legacy_dataset.json").write_text(json.dumps(dataset, indent=1) + "\n", encoding="utf-8")
    (OUT / "legacy_golden.json").write_text(json.dumps(golden, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

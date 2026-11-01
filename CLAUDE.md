# Wisata Planner

Rebuild of the thesis project in `../travelrs` (PHP) + `../Algo-Cheapest` (Python). Those two folders are the
legacy reference only; all new work happens here. UI and data are **English only**.

## Run / verify

- Whole stack: `docker compose up -d --build` → web :5173, API :8000 (`/docs`), Postgres :5440.
- The `api` container runs `alembic upgrade head` on start; uvicorn and Vite both hot-reload via polling (Windows bind mounts).
- Frontend checks (run on the host in `frontend/`): `npm run build` (runs `tsc -b`), `npm run lint` (oxlint), `npm test` (vitest, pure logic in `src/lib`).
- After changing `frontend/package.json` run `docker compose restart web`: the container installs into its own `node_modules` volume on start.
- Backend tests: `docker compose run --rm --no-deps api pytest -q` (needs the `db` service running for the import tests; they skip otherwise).
- Re-import legacy data: see README (`legacy-mysql` profile + `python -m scripts.import_legacy`; idempotent).

## Layout

- `backend/app/models.py` — `Place` (kind `attraction`|`hotel`), `Category`, `OpeningHours` (weekday 0=Mon), `TravelTime` (directed, seconds).
- `backend/app/api/` — FastAPI routers, all under `/api`. Pydantic response models in `app/schemas.py`.
- `backend/alembic/versions/` — migrations; generate with `--autogenerate`, then review.
- `backend/app/algorithms/trip_planner.py` — **the planner the API uses**: pure `plan_trip()` (no DB/clock/random). Weights are a named `Weights(time, rating, price)` so the legacy price/rating swap cannot recur.
- `backend/app/algorithms/cheapest_insertion.py` — faithful port of the thesis algorithm. **Reference only**, not used by the API; it exists so the tests can prove the new planner is better.
- `backend/app/api/itineraries.py` — `POST /api/itineraries`: loads places, opening hours and travel times, calls `plan_trip`, formats times as `HH:MM`.
- `backend/tests/` — `test_trip_planner.py` (unit, hand-computed scenarios + brute-force optimality), `test_itineraries_api.py` (endpoint against the real DB, skips if unreachable), `test_improves_on_thesis.py` (planner vs. recorded thesis results), `test_cheapest_insertion.py` + `test_legacy_parity.py` (the thesis port vs. the original code), `test_import_matches_legacy.py` (Postgres data == what the legacy code read). Fixtures in `tests/fixtures/` are committed; regenerate with `tests/golden/generate_legacy_golden.py` (docstring has the docker command) only if the cases change.
- `backend/scripts/import_legacy.py` — MySQL `rekomendasi_wisata` → Postgres. English names/descriptions for attractions come from `scripts/data/attractions_en.json`.
- `frontend/src/api.ts` — typed fetch helpers (`ApiError` carries the status and the API's `detail`); keep types in sync with `app/schemas.py`. Vite proxies `/api` to the backend.
- `frontend/src/pages/` — `ExplorePage` (catalogue, search, category filter, add to trip), `PlaceDetailPage`, `PlannerPage` (4-step form), `TripPage` (result: day buttons, timeline, Leaflet map, "left out" reasons). Routes in `App.tsx`; react-router v8 is used in declarative mode (`BrowserRouter`).
- `frontend/src/lib/` — `draft*.ts(x)`: the visitor's pick (hotel, attractions, settings) in React context + localStorage; `tripRequest.ts`: **a trip is encoded in the URL** (`/trip?hotel=..&places=1,2&days=..&date=..&from=..&to=..&wt=..&wr=..&wp=..`) so it is shareable and survives reload — change `toSearchParams`/`fromSearchParams` together; `trip.ts`: driving minutes per leg derived from the clock times.
- `frontend/src/components/RouteMap.tsx` — Leaflet via react-leaflet. Pins are `divIcon` HTML (no marker image assets); the dashed line is straight, not the driving route. Uses the public OpenStreetMap tile server: fine for development, switch to a proper tile provider before real traffic.
- `frontend/src/components/PlacePhoto.tsx` — photo or per-category placeholder; always show `photo_credit` when a photo is set.
- Production: `docker-compose.prod.yml` (own project `wisata-planner-prod`). `backend/Dockerfile` has targets `dev` (compose pins it) and `prod` (non-root, no reload, runs migrations on start). `frontend/Dockerfile` builds with Vite and serves with nginx-unprivileged on 8080; `nginx.conf` proxies `/api/` (resolved lazily via Docker DNS so nginx boots without the API), caches hashed `/assets` as immutable, never caches `index.html`, falls back to it for SPA routes. A fresh prod DB is filled from `backend/scripts/seed/seed.sql` (generated from the dev DB by `make_seed.sh`; regenerate after data changes). Map tiles: build args `VITE_TILE_URL` / `VITE_TILE_ATTRIBUTION`. Steps in README "Production build".

## Data facts

- 20 attractions + 20 hotels. Place ids equal legacy `post_id` so algorithm output can be compared with the thesis.
- Travel times are complete only for these 40 places (20×20 attraction matrix + hotel↔attraction).
- `rating` NULL = unknown (legacy stored 0). `visit_minutes` NULL = unknown (legacy planner assumed 60).
- Opening hours semantics (the planner relies on this): **no rows = hours unknown, open all day; rows for some weekdays = closed on the others.** The importer dropped legacy `00:00–00:00` rows, which is how e.g. Bosscha (Saturday only), Maribaya Waterfall (Fri–Sun) and De'Ranch (closed Monday) became "closed" days; Situ Ciburuy and Sanghyang Tikoro Cave have no rows at all. A closing time of `00:00` means midnight.
- Suspect legacy data: Maribaya Hot Springs is open only 08:00–10:00 Tue–Sun but needs a 3 h visit, so it is effectively only plannable on Mondays. Probably a 2017 entry error; fix it in the admin panel once that exists. Opening hours are from 2017 in general.
- Photos: 16 of 20 attractions have a Wikimedia Commons photo (hotels none). Files are `frontend/public/photos/<slug>.jpg`, credits `backend/scripts/data/photos.json`; both are produced by `frontend/scripts/fetch-photos.mjs` (edit `PICKS`; it only accepts free licences) and applied to the DB by `scripts/apply_photos.py` (also called by `import_legacy`, which recreates all places). Jendela Alam, Maribaya Hot Springs, Sanghyang Tikoro Cave and Vipassana have no photo of the place itself on Commons and keep the placeholder; do not substitute a nearby place. Small thumbnails hide the credit overlay (`showCredit={false}`); the detail page always shows author, licence and a Commons link.

## Algorithm: the planner (`trip_planner.py`)

MAUT-prioritised cheapest insertion with real time windows. Per run: attractions are scored (rating, price, visit time, relative to the selection; weights are proportions), sorted by score, and each goes into the day/position with the least added driving+waiting time; every candidate schedule is fully simulated (weekday opening hours, waiting for opening, finishing before closing, back at the hotel by `day_end`). Days of ≤7 stops are then re-sequenced exhaustively and leftovers retried. Leaving late to avoid waiting at the first stop is built into the simulation.

Several strategies run and the highest total score wins, ties going to the earlier one (`AUTO_STRATEGIES`): (1) seeded + load cap: every day gets a far-apart seed attraction, visiting time per day is capped at 1.25× the average, cap relaxed for leftovers; (2) long-day penalty, (3) plain packing. Reason for the mix: pure cheapest insertion merges everything into day 1 (triangle inequality), a penalty-only spread splits neighbours, seeding keeps neighbours together but costs capacity when days are tight. Each strategy was added because a measurement or a hand-computed test showed the others failing.

Results on the thesis's 19 recorded cases (all places open until 19:00, 3 days): 226 visits vs. 207, 9 380 min driving vs. 11 481, and every day back by the cut-off (the thesis returned late on 8 days); never fewer visits on any case (enforced by `test_improves_on_thesis.py`). Cost: ≤20 ms per request. Small selections are deliberately spread over all requested days, so total driving can be higher than the thesis on tiny cases.

Unscheduled reasons: `unavailable` (closed/too-short window on every trip day, even alone) vs. `no_room` (days full).

## Algorithm: the thesis port (`cheapest_insertion.py`, reference)

The port reproduces the thesis output exactly (same seed → same routes, times, fitness). Mutation-checked: swapping the initial leg order, the tie-break, the weights or the closing-time check each fail the parity tests. Quirks of the original, all fixed in the planner:

- Travel time never influences *which* attraction is picked, only whether it fits; it goes into the first leg where it fits, so "cheapest" is in name only.
- Fit check uses the clock of the previous route state; the first attraction of a day is never checked against closing time; opening times are ignored; closing is a flat 19:00 in the legacy data (`closes_at` is per stop in the port).
- Normalisation constants are hard-coded (rating /4.7, price 50 000 IDR → 0); parameters `rating_max`, `price_max`.
- Random start attraction per day (inject `rng` for determinism).
- Original bugs *not* carried over: crashes with a single place (`IN (17,)` SQL) and with equal visit times (division by zero); `server.py` swapped price and rating weights.

## Plan (remaining phases)

3. ✅ Algorithm port + parity tests.
4. ✅ Improved planner + `POST /api/itineraries` (request: `hotel_id`, `place_ids`, `days` 1–7, `start_date` default today, `day_start`/`day_end` `HH:MM`, `weights` 0–1; response lists only days that have stops, each with date/weekday and `HH:MM` times, plus `unscheduled` with reasons). See `/docs`.
5. ✅ Frontend: explore, place detail, planner form, trip result with map (see Layout). No component tests yet (only `src/lib` logic is unit tested).
6. ✅ Photos (16/20) and the production build, verified on the running prod stack: seed load (twice), cache/security headers and gzip, API output identical to dev, non-root users, browser smoke flow on :8080. Not done: TLS, CI, database backups.
7. Next candidates: a real driving-route line on the map (needs a routing service), Playwright smoke test, admin panel (auth, CRUD; also the place to correct opening hours).

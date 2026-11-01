from datetime import date, time

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.algorithms.trip_planner import DAY_SECONDS, Attraction, Weights, plan_trip
from app.db import SessionDep
from app.models import Place, TravelTime
from app.schemas import (
    DayPlanOut,
    ItineraryOut,
    ItineraryRequest,
    PlaceOut,
    PlannedStopOut,
    UnscheduledOut,
)

router = APIRouter(prefix="/api")

DEFAULT_VISIT_MINUTES = 60
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _seconds(value: time) -> int:
    return value.hour * 3600 + value.minute * 60 + value.second


def _clock(seconds: int) -> str:
    return f"{seconds // 3600 % 24:02d}:{seconds % 3600 // 60:02d}"


def _attraction(place: Place) -> Attraction:
    # No rows = hours unknown (open all day); rows for some weekdays = closed on the others.
    hours = {h.weekday: (_seconds(h.opens_at), _seconds(h.closes_at) or DAY_SECONDS) for h in place.opening_hours}
    return Attraction(
        id=place.id,
        visit_seconds=(place.visit_minutes or DEFAULT_VISIT_MINUTES) * 60,
        rating=place.rating,
        ticket_price=place.ticket_price,
        hours=hours or None,
    )


@router.post("/itineraries", response_model=ItineraryOut)
def create_itinerary(request: ItineraryRequest, session: SessionDep):
    """Plan a multi-day trip from a hotel through the chosen attractions."""
    wanted = [request.hotel_id, *request.place_ids]
    places = {
        place.id: place
        for place in session.scalars(
            select(Place)
            .where(Place.id.in_(wanted))
            .options(selectinload(Place.categories), selectinload(Place.opening_hours))
        )
    }

    problems = [f"unknown place ids: {sorted(set(wanted) - set(places))}"] if set(wanted) - set(places) else []
    if request.hotel_id in places and places[request.hotel_id].kind != "hotel":
        problems.append(f"{request.hotel_id} is not a hotel")
    not_attractions = [i for i in request.place_ids if i in places and places[i].kind != "attraction"]
    if not_attractions:
        problems.append(f"not attractions: {not_attractions}")
    if problems:
        raise HTTPException(status_code=422, detail="; ".join(problems))

    travel = {
        (t.origin_id, t.destination_id): t.duration_sec
        for t in session.scalars(
            select(TravelTime).where(TravelTime.origin_id.in_(wanted), TravelTime.destination_id.in_(wanted))
        )
    }
    start_date = request.start_date or date.today()
    try:
        trip = plan_trip(
            request.hotel_id,
            [_attraction(places[i]) for i in request.place_ids],
            travel,
            Weights(**request.weights.model_dump()),
            days=request.days,
            start_weekday=start_date.weekday(),
            day_start=_seconds(request.day_start),
            day_end=_seconds(request.day_end),
        )
    except ValueError as error:  # incomplete travel-time data is the only one the request can cause here
        raise HTTPException(status_code=422, detail=str(error)) from error

    def place_out(place_id: int) -> PlaceOut:
        return PlaceOut.model_validate(places[place_id])

    return ItineraryOut(
        hotel=place_out(request.hotel_id),
        start_date=start_date,
        days=[
            DayPlanOut(
                day=plan.day + 1,
                date=(day_date := date.fromordinal(start_date.toordinal() + plan.day)),
                weekday=WEEKDAYS[day_date.weekday()],
                hotel_departure=_clock(plan.departure_sec),
                hotel_return=_clock(plan.return_sec),
                travel_minutes=round(plan.travel_seconds / 60),
                stops=[
                    PlannedStopOut(
                        place=place_out(stop.place_id),
                        arrival=_clock(stop.arrival_sec),
                        start=_clock(stop.start_sec),
                        departure=_clock(stop.departure_sec),
                        wait_minutes=round((stop.start_sec - stop.arrival_sec) / 60),
                        match=round(stop.score, 3),
                    )
                    for stop in plan.stops
                ],
            )
            for plan in trip.days
        ],
        unscheduled=[UnscheduledOut(place=place_out(u.place_id), reason=u.reason) for u in trip.unscheduled],
        visited_count=trip.visited_count,
        travel_minutes=round(trip.travel_seconds / 60),
        score=round(trip.score, 3),
    )

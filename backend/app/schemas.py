from datetime import date, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str


class OpeningHoursOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekday: int
    opens_at: time
    closes_at: time


class PlaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    name: str
    slug: str
    address: str | None
    latitude: float
    longitude: float
    rating: float | None
    ticket_price: int
    visit_minutes: int | None
    photo_url: str | None
    photo_credit: str | None
    categories: list[CategoryOut]


class PlaceDetailOut(PlaceOut):
    description: str | None
    photo_license: str | None
    photo_source_url: str | None
    opening_hours: list[OpeningHoursOut]


class WeightsIn(BaseModel):
    """How much each criterion matters when choosing which attractions to keep; only proportions count."""

    time: float = Field(1, ge=0, le=1, description="Prefer attractions with a short visit")
    rating: float = Field(1, ge=0, le=1, description="Prefer highly rated attractions")
    price: float = Field(1, ge=0, le=1, description="Prefer cheap tickets")


class ItineraryRequest(BaseModel):
    hotel_id: int
    place_ids: list[int] = Field(min_length=1, max_length=30, description="Attractions to visit")
    days: int = Field(3, ge=1, le=7)
    start_date: date | None = Field(None, description="First day of the trip; defaults to today (server date)")
    day_start: time = Field(time(8, 0), description="Earliest the day can start, HH:MM")
    day_end: time = Field(time(20, 0), description="Latest time back at the hotel, HH:MM")
    weights: WeightsIn = WeightsIn()

    @field_validator("place_ids")
    @classmethod
    def place_ids_are_unique(cls, ids: list[int]) -> list[int]:
        if len(set(ids)) != len(ids):
            raise ValueError("place_ids must not contain duplicates")
        return ids

    @model_validator(mode="after")
    def day_starts_before_it_ends(self) -> "ItineraryRequest":
        if self.day_start >= self.day_end:
            raise ValueError("day_start must be before day_end")
        return self


class PlannedStopOut(BaseModel):
    place: PlaceOut
    arrival: str = Field(description="HH:MM")
    start: str = Field(description="HH:MM; later than arrival when the place was not open yet")
    departure: str = Field(description="HH:MM")
    wait_minutes: int
    match: float = Field(description="How well the attraction fits the weights, 0-1")


class DayPlanOut(BaseModel):
    day: int = Field(description="1-based day number")
    date: date
    weekday: str
    hotel_departure: str = Field(description="HH:MM")
    hotel_return: str = Field(description="HH:MM")
    travel_minutes: int
    stops: list[PlannedStopOut]


class UnscheduledOut(BaseModel):
    place: PlaceOut
    reason: Literal["unavailable", "no_room"] = Field(
        description="unavailable: closed or too short a window on every day of the trip; "
        "no_room: possible, but the days are full"
    )


class ItineraryOut(BaseModel):
    hotel: PlaceOut
    start_date: date
    days: list[DayPlanOut]
    unscheduled: list[UnscheduledOut]
    visited_count: int
    travel_minutes: int
    score: float = Field(description="Mean match of the scheduled attractions, 0-1")

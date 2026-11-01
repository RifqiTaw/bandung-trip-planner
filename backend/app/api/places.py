from typing import Literal

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import SessionDep
from app.models import Category, Place
from app.schemas import CategoryOut, PlaceDetailOut, PlaceOut

router = APIRouter(prefix="/api")


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(session: SessionDep):
    return session.scalars(select(Category).order_by(Category.name)).all()


@router.get("/places", response_model=list[PlaceOut])
def list_places(
    session: SessionDep,
    kind: Literal["attraction", "hotel"] | None = None,
    category: str | None = None,
):
    query = select(Place).options(selectinload(Place.categories)).order_by(Place.name)
    if kind:
        query = query.where(Place.kind == kind)
    if category:
        query = query.where(Place.categories.any(Category.slug == category))
    return session.scalars(query).all()


@router.get("/places/{slug}", response_model=PlaceDetailOut)
def get_place(slug: str, session: SessionDep):
    place = session.scalar(
        select(Place)
        .where(Place.slug == slug)
        .options(selectinload(Place.categories), selectinload(Place.opening_hours))
    )
    if place is None:
        raise HTTPException(status_code=404, detail="Place not found")
    return place

from fastapi import FastAPI
from sqlalchemy import text

from app.api import itineraries, places
from app.db import engine

app = FastAPI(title="Wisata Planner API")
app.include_router(places.router)
app.include_router(itineraries.router)


@app.get("/api/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}

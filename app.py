from pathlib import Path
from uuid import UUID

import psycopg
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from balance import Snapshot, plan, sample
from storage import History

app = FastAPI(title="SDN Load Balancer", version="1.0")
history = History()


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/sample")
def example(seed: int = 42, hot: int = Query(1, ge=1, le=4)) -> Snapshot:
    return sample(seed, hot)


@app.post("/plan")
def preview(snapshot: Snapshot):
    return plan(snapshot)


@app.post("/runs", status_code=201)
def save(snapshot: Snapshot):
    if not history.dsn:
        raise HTTPException(503, "Start with DATABASE_URL to save runs")
    try:
        key = history.save({"input": snapshot.model_dump(), "result": plan(snapshot)})
    except psycopg.Error:
        raise HTTPException(503, "History unavailable") from None
    return {"id": key}


@app.get("/runs/{key}")
def retrieve(key: UUID):
    if not history.dsn:
        raise HTTPException(503, "History disabled")
    try:
        result = history.read(key)
    except psycopg.Error:
        raise HTTPException(503, "History unavailable") from None
    if result is None:
        raise HTTPException(404, "Run not found")
    return result

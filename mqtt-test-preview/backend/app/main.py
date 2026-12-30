import asyncio
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime
from sqlalchemy.exc import SQLAlchemyError

from app import database
from app.api.routes.health import router as health_router
from app.core.lifespan import lifespan, monitor
from app.modules.sensors.pipeline import describe
from app.modules.sensors.schemas import SensorType

app = FastAPI(
    title="MQTT Irrigation API",
    version="1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)
app.include_router(health_router)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    return {"message": "MQTT Irrigation API is running"}


@app.get("/docs", include_in_schema=False)
async def docs():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="Preview API",
        swagger_js_url="/static/swagger-ui-bundle.js",
        swagger_css_url="/static/swagger-ui.css",
        swagger_favicon_url="/static/leaf.svg",
        swagger_ui_parameters={"validatorUrl": None},
    )


@app.get("/dashboard", include_in_schema=False)
async def dashboard():
    return FileResponse("static/index.html")


@app.get("/api/latest")
async def latest():
    """Committed state, sampled once a second, with independent ages."""
    return monitor.snapshot()


@app.get("/api/status")
async def status():
    return monitor.snapshot()["status"]


@app.get("/api/history")
def history(
    zone: int | None = Query(None, ge=1),
    sensor: str | None = None,
    kind: SensorType | None = None,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    """Newest first. Time bounds are inclusive reception times. Sensor is the assigned probe ID."""
    if start and end and start > end:
        raise HTTPException(422, "Inverted time bounds")
    try:
        rows = database.query(
            zone=zone, sensor=sensor, kind=kind, start=start, end=end, limit=limit
        )
    except SQLAlchemyError:
        raise HTTPException(503, "History temporarily unavailable") from None
    now = datetime.now(UTC)
    return [describe(row, now) for row in rows]


@app.websocket("/ws")
async def live(socket: WebSocket):
    await socket.accept()
    try:
        while True:
            await asyncio.wait_for(socket.send_json(monitor.snapshot()), timeout=5)
            await asyncio.sleep(1)
    except (WebSocketDisconnect, TimeoutError, OSError):
        return

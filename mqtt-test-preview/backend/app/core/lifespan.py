import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from threading import Thread

from app import database
from app.core import config
from app.modules.mqtt import callbacks as mqtt
from app.modules.mqtt.client import connect_mqtt, disconnect_mqtt
from app.modules.sensors.pipeline import describe


class Monitor:
    rows = ()
    available = False

    async def refresh(self):
        try:
            self.rows = await asyncio.to_thread(database.query, latest=True)
            self.available = True
        except Exception:
            if self.available:
                logging.exception("Database unavailable")
            self.available = False

    async def poll(self):
        while True:
            await asyncio.sleep(1)
            await self.refresh()

    def snapshot(self):
        now = datetime.now(UTC)
        heartbeat = mqtt.heartbeat
        alive = (
            heartbeat is not None
            and (now - heartbeat).total_seconds() <= config.TIMEOUT
        )
        return {
            "now": now.isoformat(),
            "zones": config.ZONES,
            "latest": [describe(row, now) for row in self.rows],
            "status": {
                "backend": True,
                "database": self.available,
                "broker": mqtt.connected,
                "device": alive,
                "device_id": config.DEVICE,
                "source": config.SOURCE,
                "counts": dict(mqtt.counts),
                "queued": mqtt.events.qsize(),
            },
        }


monitor = Monitor()


@asynccontextmanager
async def lifespan(app):
    await monitor.refresh()
    poll = asyncio.create_task(monitor.poll())
    worker = Thread(target=mqtt.process, name="sensor-writer")
    worker.start()
    try:
        connect_mqtt()
        yield
    finally:
        disconnect_mqtt()
        await asyncio.to_thread(mqtt.events.put, None)
        await asyncio.to_thread(worker.join)
        poll.cancel()
        with suppress(asyncio.CancelledError):
            await poll
        database.engine.dispose()

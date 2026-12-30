import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pytest
from app import database
from app.main import app
from app.modules.sensors.pipeline import parse
from fastapi.testclient import TestClient
from sqlalchemy import text

assert os.environ["PGDATABASE"].startswith("mqtt_test_")
SOIL = "irrigation/zone1/soil-moisture"
packet = dict(
    value=2450,
    sensor_id="SOIL-01",
    device_id="ESP32-01",
    boot_counter=7,
    sequence_number=100,
    message_id="test-100",
)


def send(topic, data, retain=False):
    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    subprocess.run(
        [
            "mosquitto_pub",
            "-p",
            os.environ["MQTT_PORT"],
            "-h",
            "127.0.0.1",
            "-t",
            topic,
            "-s",
            "-q",
            "1",
            *(["-r"] if retain else []),
        ],
        input=raw,
        check=True,
    )


def wait(check):
    for _ in range(100):
        if check():
            return
        time.sleep(0.1)
    pytest.fail("Condition timed out")


def test_pipeline():
    database.seed()
    send(SOIL, 1717, retain=True)
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "healthy"
        for path in ("/", "/docs", "/dashboard", "/openapi.json"):
            assert client.get(path).status_code == 200
        status = lambda: client.get("/api/status").json()
        latest = lambda: client.get("/api/latest").json()["latest"]
        wait(lambda: status()["broker"])
        wait(lambda: status()["counts"].get("retained") == 1)
        assert not latest()
        assert not database.query()
        for topic, value in [
            (SOIL, 2500),
            ("irrigation/zone2/soil-moisture", 2800),
            ("irrigation/environment/temperature", 31.5),
            ("irrigation/environment/humidity", 78.4),
        ]:
            send(topic, value)
        wait(lambda: len(latest()) == 4)
        with database.engine.connect() as conn:
            assert sorted(conn.scalars(text("SELECT data->'value' FROM readings"))) == [
                31.5,
                78.4,
                2500,
                2800,
            ]
        with client.websocket_connect("/ws") as socket:
            assert len(socket.receive_json()["latest"]) == 4
        for data in (
            b"\xff",
            packet | {"device_id": "ESP32-02"},
            packet | {"sensor_id": "SOIL-02"},
            packet | {"received_at": "2020-01-01T00:00:00Z"},
        ):
            send(SOIL, data)
        send("irrigation/history/zone1/soil-moisture", 234)
        send(SOIL, packet)
        wait(lambda: status()["counts"].get("accepted") == 5)
        assert status()["counts"]["invalid"] == 4
        assert status()["counts"]["historical"] == 1
        for data in [packet, packet | {"sequence_number": 101}, 999]:
            send(SOIL, data)
        wait(lambda: status()["counts"].get("ignored") == 3)
        history = client.get(
            "/api/history", params={"zone": 1, "sensor": "SOIL-01"}
        ).json()
        assert len(history) == 2 and history[0]["message_id"] == "test-100"
        assert history[0]["calibration"]["profile_version"] == 1
        assert (
            len(
                client.get(
                    "/api/history", params={"start": history[0]["received_at"]}
                ).json()
            )
            == 1
        )
        assert len(client.get("/api/history?kind=temperature&limit=1").json()) == 1
        assert client.get("/api/history?limit=501").status_code == 422
        assert len(client.get("/api/history").json()) == 5

    def insert(seq):
        reading = parse(
            SOIL,
            json.dumps(
                packet | {"message_id": str(seq), "sequence_number": seq}
            ).encode(),
            datetime.now(UTC),
        )
        return database.accept(SOIL, reading)

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(insert, [101] * 12)) == 1
        list(pool.map(insert, range(102, 126)))
    assert (
        max(r.data["sequence_number"] or 0 for r in database.query(latest=True)) == 125
    )

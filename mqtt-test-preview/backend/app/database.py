import json
import os

from sqlalchemy import bindparam, create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.types import JSON

from app.core import config
from app.modules.sensors.pipeline import calibrate
from app.modules.sensors.schemas import SensorReading
from app.modules.sensors.storage import newer

engine = create_engine(
    URL.create(
        "postgresql+psycopg",
        username=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        database=os.environ["PGDATABASE"],
        query={"host": os.environ["PGHOST"]},
    ),
    pool_pre_ping=True,
    connect_args={
        "connect_timeout": 3,
        "options": "-c statement_timeout=4000 -c timezone=UTC",
    },
)


def seed():
    streams = [
        (f"environment/{kind}", None, kind, "DHT-01", "")
        for kind in ("temperature", "humidity")
    ]
    for index, zone in enumerate(config.ZONES, 1):
        streams.append(
            (
                f"zone{zone}/soil-moisture",
                zone,
                "soil_moisture",
                f"SOIL-0{index}",
                os.getenv(f"PROFILE_{index}", "1,3200,1400"),
            )
        )
    with engine.begin() as conn:
        configured = set(conn.scalars(text("SELECT topic FROM streams")))
        if configured and configured != {"irrigation/" + row[0] for row in streams}:
            raise ValueError("Use a fresh preview profile for different zones")
        for path, zone, kind, sensor, profile in streams:
            version = None
            if profile:
                version, dry, wet = map(int, profile.split(","))
                calibrate(0, sensor, version, dry, wet)
                params = dict(sensor=sensor, version=version, dry=dry, wet=wet)
                conn.execute(
                    text(
                        "INSERT INTO calibration VALUES (:sensor,:version,:dry,:wet) ON CONFLICT DO NOTHING"
                    ),
                    params,
                )
                if conn.execute(
                    text(
                        "SELECT dry,wet FROM calibration WHERE sensor=:sensor AND version=:version"
                    ),
                    params,
                ).one() != (dry, wet):
                    raise ValueError("Changed calibration requires a new version")
            params = dict(
                topic="irrigation/" + path,
                zone=zone,
                kind=kind,
                sensor=sensor,
                device=config.DEVICE,
                source=config.SOURCE,
                profile=version,
            )
            conn.execute(
                text("""
                INSERT INTO streams VALUES (:topic,:zone,:kind,:device,:sensor,:source,:profile)
                ON CONFLICT(topic) DO UPDATE SET profile=excluded.profile
            """),
                params,
            )
            existing = conn.execute(
                text("SELECT device,sensor,source FROM streams WHERE topic=:topic"),
                params,
            ).one()
            if existing != (config.DEVICE, sensor, config.SOURCE):
                raise ValueError(
                    "Use a fresh preview profile for different assignments"
                )


def accept(topic, reading):
    with engine.begin() as conn:
        stream = (
            conn.execute(
                text("""
            SELECT s.*, c.dry, c.wet FROM streams s LEFT JOIN calibration c
              ON (s.sensor,s.profile)=(c.sensor,c.version)
            WHERE topic=:topic FOR UPDATE OF s
        """),
                {"topic": topic},
            )
            .mappings()
            .one()
        )
        if (
            reading.device_id not in (None, stream.device)
            or reading.sensor_id not in (None, stream.sensor)
            or reading.sensor_type != stream.kind
            or reading.zone_id != stream.zone_id
        ):
            raise ValueError("Source assignment mismatch")
        previous = conn.scalar(
            text(
                "SELECT data FROM readings WHERE topic=:topic ORDER BY id DESC LIMIT 1"
            ),
            {"topic": topic},
        )
        if previous and not newer(
            reading, SensorReading.model_validate_json(json.dumps(previous))
        ):
            return False
        if stream.profile:
            reading = reading.model_copy(
                update={
                    "calibration": calibrate(
                        reading.value,
                        stream.sensor,
                        stream.profile,
                        stream.dry,
                        stream.wet,
                    )
                }
            )
        statement = text("""
            INSERT INTO readings(topic, received_at, message_id, data)
            VALUES (:topic,:received,:message,:data)
            ON CONFLICT (topic,message_id) DO NOTHING RETURNING id
        """).bindparams(bindparam("data", type_=JSON))
        return (
            conn.scalar(
                statement,
                dict(
                    topic=topic,
                    received=reading.received_at,
                    message=reading.message_id,
                    data=reading.model_dump(mode="json"),
                ),
            )
            is not None
        )


def query(
    *, latest=False, zone=None, sensor=None, kind=None, start=None, end=None, limit=100
):
    params = {"n": limit}
    where = []
    for column, op, value in (
        ("zone_id", "=", zone),
        ("sensor", "=", sensor),
        ("kind", "=", kind),
        ("received_at", ">=", start),
        ("received_at", "<=", end),
    ):
        if value is not None:
            key = f"p{len(where)}"
            where.append(f"{column} {op} :{key}")
            params[key] = value
    if latest:
        sql = """SELECT r.id,r.data,s.source FROM streams s CROSS JOIN LATERAL
            (SELECT id,data FROM readings WHERE topic=s.topic ORDER BY id DESC LIMIT 1) r"""
    else:
        sql = "SELECT id,data,source FROM readings JOIN streams USING(topic)"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY received_at DESC,id DESC LIMIT :n"
    with engine.connect() as conn:
        return conn.execute(text(sql), params).mappings().all()


if __name__ == "__main__":
    seed()

import json
import math
import re
from datetime import datetime

from app.core import config
from app.modules.mqtt.topic_parser import parse_sensor_topic

from .schemas import (
    CalibrationResult,
    MoistureMeasurementType,
    SensorReading,
    SensorType,
    SensorUnit,
)
from .validators import validate_sensor_payload

FIELDS = {
    "value",
    "device_id",
    "sensor_id",
    "message_id",
    "boot_counter",
    "sequence_number",
    "measured_at",
}


def unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return data


def parse(topic: str, payload: bytes, received_at: datetime) -> SensorReading:
    parsed = parse_sensor_topic(topic)
    if parsed is None:
        raise ValueError("Unknown topic")
    text = payload.decode("utf-8").strip()
    kind = parsed.sensor_type
    fields = {}
    if text.startswith("{"):
        fields = json.loads(text, object_pairs_hook=unique_keys)
        if fields.keys() - FIELDS or "value" not in fields:
            raise ValueError("Unexpected fields or missing value")
        if any(
            key in fields and fields[key] is None
            for key in ("boot_counter", "sequence_number")
        ):
            raise ValueError("Omit absent counters")
        value = fields.pop("value")
        for key in ("device_id", "sensor_id", "message_id"):
            if fields.get(key) is not None:
                if not isinstance(fields[key], str) or "\0" in fields[key]:
                    raise ValueError("Invalid ID")
                fields[key].encode("utf-8")
        if fields.get("measured_at") is not None:
            stamp = fields["measured_at"]
            if not isinstance(stamp, str) or not re.fullmatch(
                r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)",
                stamp,
            ):
                raise ValueError("Expected ISO timestamp with offset")
            fields["measured_at"] = datetime.fromisoformat(stamp)
        if kind == SensorType.SOIL_MOISTURE:
            unit = SensorUnit.ADC
        else:
            unit = (
                SensorUnit.CELSIUS
                if kind == SensorType.TEMPERATURE
                else SensorUnit.PERCENT
            )
            if type(value) is int:
                value = float(value)
    else:
        if not text.isascii() or "_" in text:
            raise ValueError("Invalid number")
        value, unit = validate_sensor_payload(kind, text)
    return SensorReading(
        zone_id=parsed.zone_id,
        sensor_type=kind,
        value=value,
        unit=unit,
        received_at=received_at,
        **fields,
    )


def calibrate(value, sensor, version, dry, wet):
    if not (0 <= dry <= 4095 and 0 <= wet <= 4095) or dry == wet:
        raise ValueError("Expected distinct ADC endpoints")
    percent = max(0, min(100, (value - dry) * 100 / (wet - dry)))
    return CalibrationResult(
        value=round(percent, 1),
        measurement_type=MoistureMeasurementType.RELATIVE,
        profile_id=sensor,
        profile_version=version,
    )


def freshness(stamp, now):
    if stamp is None:
        return {"age": None, "status": "UNKNOWN"}
    age = max(0, (now - stamp).total_seconds())
    status = (
        "FRESH"
        if age <= config.FRESH
        else "STALE"
        if age <= config.RECENT
        else "NO_RECENT_DATA"
    )
    return {"age": math.floor(age), "status": status}


def describe(row, now):
    reading = row["data"]
    received = datetime.fromisoformat(reading["received_at"])
    measured = reading["measured_at"] and datetime.fromisoformat(reading["measured_at"])
    clock = "unknown" if measured is None else "known"
    if measured and (measured > received or measured.year < 2020):
        measured, clock = None, "suspect"
    return {
        **reading,
        "id": row["id"],
        "source": row["source"],
        "clock": clock,
        "reception": freshness(received, now),
        "measurement": freshness(measured, now),
    }

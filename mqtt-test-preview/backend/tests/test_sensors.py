import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from queue import Queue
from types import SimpleNamespace

import pytest
from app.modules.mqtt import callbacks
from app.modules.sensors.pipeline import calibrate, describe, freshness, parse
from app.modules.sensors.schemas import SensorReading, SensorUnit
from app.modules.sensors.storage import SensorStorage

T = datetime(2026, 12, 29, tzinfo=UTC)
SOIL = "irrigation/zone1/soil-moisture"
TEMP = "irrigation/environment/temperature"
HUM = "irrigation/environment/humidity"
PACKET = dict(
    device_id="ESP32-01",
    sensor_id="SOIL-01",
    boot_counter=7,
    sequence_number=100,
    value=2500,
)


def sample(**fields):
    return parse(SOIL, json.dumps(PACKET | fields).encode(), T)


@pytest.mark.parametrize(
    "topic,minimum,maximum", [(SOIL, 0, 4095), (TEMP, -40, 80), (HUM, 0, 100)]
)
def test_bounds(topic, minimum, maximum):
    for n in [minimum, maximum]:
        assert parse(topic, str(n).encode(), T).value == n
    for n in [minimum - 1, maximum + 1]:
        with pytest.raises(ValueError):
            parse(topic, str(n).encode(), T)


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b" ",
        b"\xff",
        b"-1",
        b"4096",
        b"True",
        b"1.0",
        b"1e3",
        b"NaN",
        b"inf",
        b"1_0",
        b'{"value":false}',
        b'{"value":3.1}',
        b'{"value":1,"value":2}',
        b'{"value":1,"unit":"ADC"}',
        b'{"value":2,"received_at":"2026-12-25T00:00:00Z"}',
    ],
)
def test_invalid(payload):
    with pytest.raises(ValueError):
        parse(SOIL, payload, T)


@pytest.mark.parametrize(
    "topic",
    [
        SOIL + "/",
        SOIL.replace("1", "01"),
        SOIL.replace("1", "0"),
        SOIL.replace("1", "3"),
        TEMP + " ",
        "x",
        "irrigation/history/x",
    ],
)
def test_topic(topic):
    with pytest.raises(ValueError):
        parse(topic, b"1", T)


@pytest.mark.parametrize("field", ["sequence_number", "boot_counter"])
@pytest.mark.parametrize("value", [None, False, True, "1", 1.0, -1])
def test_counters(field, value):
    with pytest.raises(ValueError):
        sample(**{field: value})


def test_contract():
    r = sample(
        boot_counter=0, sequence_number=0, measured_at="2026-12-29T08:00:00+08:00"
    )
    assert r.measured_at == T
    with pytest.raises(ValueError):
        r.value = 42
    for change in [
        dict(unit=SensorUnit.PERCENT),
        dict(received_at=T.replace(tzinfo=None)),
        dict(sensor_id=None),
        dict(device_id=None),
        dict(zone_id=False),
    ]:
        with pytest.raises(ValueError):
            SensorReading(**(r.model_dump() | change))
    with pytest.raises(ValueError):
        sample(measured_at="2026-12-29T00:00:00")
    for bad in [b"nan", b"-inf", b"1e999", b'{"value":true}']:
        with pytest.raises(ValueError):
            parse(TEMP, bad, T)


def test_atomic_order():
    store = SensorStorage()
    legacy = parse(SOIL, b"234", T)
    assert store.save(legacy) and not store.save(legacy)
    assert store.save(sample())
    assert store.save(sample(sequence_number=101))
    assert store.save(sample(boot_counter=8, sequence_number=1))
    assert not store.save(sample(boot_counter=7, sequence_number=9999))
    assert not store.save(parse(SOIL, b"235", T + timedelta(minutes=1)))
    assert store.save(sample(device_id="other", boot_counter=0))
    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(store.save, [sample(boot_counter=9)] * 50)) == 1
    assert store.get(1, legacy.sensor_type).boot_counter == 9
    assert len(store.get_all()) == 1


@pytest.mark.parametrize(
    "age,expected",
    [(30, "FRESH"), (31, "STALE"), (60, "STALE"), (61, "NO_RECENT_DATA")],
)
def test_age(age, expected):
    assert freshness(T, T + timedelta(seconds=age))["status"] == expected


def test_unknown_and_suspect():
    for when, clock in [
        (None, "unknown"),
        ("2099-01-01T00:00:00Z", "suspect"),
        ("1970-01-01T00:00:00Z", "suspect"),
    ]:
        row = dict(
            data=sample(measured_at=when).model_dump(mode="json"),
            id=1,
            source="simulator",
        )
        result = describe(row, T)
        assert result["clock"] == clock and result["measurement"]["status"] == "UNKNOWN"
        assert result["reception"]["status"] == "FRESH"


def test_calibration():
    for dry, wet in [(3000, 1000), (1000, 3000)]:
        assert calibrate(2000, "p", 2, dry, wet).value == 50
        assert {calibrate(v, "p", 1, dry, wet).value for v in (0, 4095)} == {0, 100}
    with pytest.raises(ValueError):
        calibrate(100, "p", 1, 42, 42)


def test_overload(monkeypatch):
    monkeypatch.setattr(callbacks, "events", Queue(1))
    before = callbacks.counts["dropped"]
    for _ in range(2):
        callbacks.on_message(
            None, None, SimpleNamespace(retain=False, topic=SOIL, payload=b"1")
        )
    assert callbacks.counts["dropped"] == before + 1


def test_reception_order():
    store = SensorStorage()
    assert store.save(parse(SOIL, b"121", T))
    assert not store.save(parse(SOIL, b"123", T - timedelta(seconds=1)))
    assert store.save(parse(SOIL, b"121", T + timedelta(seconds=1)))


def test_counter_nulls_and_bad_offset():
    with pytest.raises(ValueError):
        sample(boot_counter=None, sequence_number=None)
    with pytest.raises(ValueError):
        sample(measured_at="2026-12-29T08:00:00+08:75")

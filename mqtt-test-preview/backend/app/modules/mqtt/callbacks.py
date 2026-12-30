import logging
from collections import Counter
from datetime import UTC, datetime
from queue import Full, Queue

from app import database
from app.core import config
from app.modules.sensors.pipeline import parse

events = Queue(config.CAPACITY)
counts = Counter()
connected = False
heartbeat = None


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.subscribe(config.MQTT_TOPIC, qos=config.MQTT_QOS)


def on_subscribe(client, userdata, mid, reason_code_list, properties):
    global connected
    connected = bool(reason_code_list) and not any(
        c.is_failure for c in reason_code_list
    )


def on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    global connected
    connected = False


def on_message(client, userdata, message):
    received_at = datetime.now(UTC)
    try:
        if message.retain:
            counts["retained"] += 1
        elif message.topic.startswith("irrigation/history/"):
            counts["historical"] += 1
        elif len(message.payload) > 4096:
            counts["oversized"] += 1
        else:
            events.put_nowait((message.topic, message.payload, received_at))
    except Full:
        counts["dropped"] += 1
    except UnicodeError:
        counts["invalid_topic"] += 1


def process():
    global heartbeat
    while True:
        item = events.get()
        try:
            if item is None:
                return
            topic, payload, received = item
            if topic == f"irrigation/devices/{config.DEVICE}/availability":
                if payload not in (b"online", b"offline"):
                    raise ValueError("Unknown heartbeat")
                heartbeat = received if payload == b"online" else None
                continue
            reading = parse(topic, payload, received)
            accepted = database.accept(topic, reading)
            counts["accepted" if accepted else "ignored"] += 1
        except (ValueError, OverflowError, RecursionError):
            counts["invalid"] += 1
        except Exception:
            counts["errors"] += 1
            logging.exception("Could not process sensor event")
        finally:
            events.task_done()

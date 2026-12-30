import os
import re
from uuid import uuid4

MQTT_BROKER_HOST = "127.0.0.1"
MQTT_BROKER_PORT = int(os.getenv("MQTT_PORT", "1884"))
MQTT_KEEPALIVE = 60
MQTT_CLIENT_ID = f"preview-api-{uuid4().hex}"
MQTT_TOPIC = "irrigation/#"
MQTT_QOS = 1
ZONES = tuple(map(int, os.getenv("ZONE_IDS", "1,2").split(",")))
CONFIGURED_ZONE_IDS = frozenset(ZONES)
if len(CONFIGURED_ZONE_IDS) != 2 or min(ZONES) < 1:
    raise ValueError("Specify two distinct positive zones")
DEVICE = os.getenv("DEVICE_ID", "ESP32-01")
if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", DEVICE):
    raise ValueError("Invalid MQTT device name")
SOURCE = os.getenv("SOURCE", "simulator")
FRESH = int(os.getenv("FRESH_SECONDS", "30"))
RECENT = int(os.getenv("RECENT_SECONDS", "60"))
TIMEOUT = int(os.getenv("HEARTBEAT_TIMEOUT", "15"))
CAPACITY = int(os.getenv("QUEUE_SIZE", "512"))
if not 0 < FRESH < RECENT or min(TIMEOUT, CAPACITY) < 1:
    raise ValueError("Invalid thresholds or queue capacity")
if SOURCE not in ("simulator", "hardware"):
    raise ValueError("Unknown source")

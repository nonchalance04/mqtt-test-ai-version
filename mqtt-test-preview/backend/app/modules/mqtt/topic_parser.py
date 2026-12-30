import re
from dataclasses import dataclass

from app.core.config import CONFIGURED_ZONE_IDS
from app.core.types import ZoneId
from app.modules.sensors.schemas import SensorType


@dataclass(frozen=True)
class ParsedTopic:
    zone_id: ZoneId | None
    sensor_type: SensorType


SOIL_MOISTURE_TOPIC_PATTERN = re.compile(r"irrigation/zone([1-9][0-9]*)/soil-moisture")


def parse_sensor_topic(topic: str) -> ParsedTopic | None:
    if not isinstance(topic, str):
        return None

    match = SOIL_MOISTURE_TOPIC_PATTERN.fullmatch(topic)

    if match:
        try:
            zone_id = int(match.group(1))
        except ValueError:
            return None

        if zone_id not in CONFIGURED_ZONE_IDS:
            return None

        return ParsedTopic(zone_id=zone_id, sensor_type=SensorType.SOIL_MOISTURE)

    if topic == "irrigation/environment/temperature":
        return ParsedTopic(
            zone_id=None,
            sensor_type=SensorType.TEMPERATURE,
        )

    if topic == "irrigation/environment/humidity":
        return ParsedTopic(zone_id=None, sensor_type=SensorType.HUMIDITY)

    return None

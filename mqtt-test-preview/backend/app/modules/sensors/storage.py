from threading import Lock

from app.core.types import ZoneId
from app.modules.sensors.schemas import SensorReading, SensorType

type SensorKey = tuple[ZoneId | None, SensorType]


def newer(incoming: SensorReading, current: SensorReading | None) -> bool:
    if current is None:
        return True
    if current.boot_counter is not None:
        return incoming.boot_counter is not None and (
            incoming.boot_counter,
            incoming.sequence_number,
        ) > (current.boot_counter, current.sequence_number)
    return (
        incoming.boot_counter is not None or incoming.received_at > current.received_at
    )


class SensorStorage:
    """In-memory variant for standalone consumers. Production uses the SQL transaction."""

    def __init__(self):
        self._readings = {}
        self._sources = {}
        self._seen = set()
        self._lock = Lock()

    def save(self, reading: SensorReading) -> bool:
        key = (reading.zone_id, reading.sensor_type)
        source = (key, reading.device_id, reading.sensor_id)
        identity = (source, reading.message_id)
        with self._lock:
            current = self._sources.get(source)
            if not reading.device_id and not reading.sensor_id:
                current = self._readings.get(key)
            if identity in self._seen or not newer(reading, current):
                return False
            if reading.message_id:
                self._seen.add(identity)
            self._sources[source] = self._readings[key] = reading
            return True

    def get(
        self, zone_id: ZoneId | None, sensor_type: SensorType
    ) -> SensorReading | None:
        with self._lock:
            return self._readings.get((zone_id, sensor_type))

    def get_all(self) -> list[SensorReading]:
        with self._lock:
            return list(self._readings.values())


sensor_storage = SensorStorage()

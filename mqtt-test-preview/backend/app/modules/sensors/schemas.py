from datetime import UTC, datetime
from enum import StrEnum
from typing import Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.core.types import HardwareId, MessageId, ZoneId
from app.modules.sensors.constants import (
    HUMIDITY_MAX,
    HUMIDITY_MIN,
    SOIL_MOISTURE_MAX,
    SOIL_MOISTURE_MIN,
    TEMPERATURE_MAX,
    TEMPERATURE_MIN,
)


class SensorType(StrEnum):
    SOIL_MOISTURE = "soil_moisture"
    TEMPERATURE = "temperature"
    HUMIDITY = "humidity"


class SensorUnit(StrEnum):
    ADC = "ADC"
    CELSIUS = "°C"
    PERCENT = "%"


class MoistureMeasurementType(StrEnum):
    RELATIVE = "relative"
    VWC = "vwc"


def validate_measurement_range(sensor_type: SensorType, value: int | float) -> None:
    match sensor_type:
        case SensorType.SOIL_MOISTURE:
            minimum = SOIL_MOISTURE_MIN
            maximum = SOIL_MOISTURE_MAX

        case SensorType.TEMPERATURE:
            minimum = TEMPERATURE_MIN
            maximum = TEMPERATURE_MAX

        case SensorType.HUMIDITY:
            minimum = HUMIDITY_MIN
            maximum = HUMIDITY_MAX

        case _:
            raise ValueError(f"Unsupported sensor type: {sensor_type}")

    if not minimum <= value <= maximum:
        raise ValueError(f"{sensor_type} value must be between {minimum} and {maximum}")


class CalibrationResult(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)

    value: float = Field(ge=0, le=100)
    measurement_type: MoistureMeasurementType
    profile_id: str = Field(min_length=1)
    profile_version: int = Field(ge=1)


class SensorReading(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", frozen=True, allow_inf_nan=False
    )

    zone_id: ZoneId | None
    sensor_type: SensorType
    value: int | float
    unit: SensorUnit
    received_at: AwareDatetime
    device_id: HardwareId | None = None
    sensor_id: HardwareId | None = None
    message_id: MessageId | None = None
    measured_at: AwareDatetime | None = None
    boot_counter: int | None = Field(default=None, ge=0)
    sequence_number: int | None = Field(default=None, ge=0)
    calibration: CalibrationResult | None = None

    @field_validator("value", mode="before")
    @classmethod
    def validate_numeric_input(
        cls,
        value: object,
    ) -> int | float:
        if type(value) not in (int, float):
            raise ValueError("Sensor value must be an integer or float.")
        return value

    @field_validator("received_at", "measured_at", mode="after")
    @classmethod
    def normalize_timestamps_to_utc(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is None:
            return None
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_sensor_configuration(self) -> Self:
        if (self.boot_counter is None) != (self.sequence_number is None):
            raise ValueError("Both counters are required together")
        if self.boot_counter is not None and not (self.device_id and self.sensor_id):
            raise ValueError("Counters require both source IDs")
        if self.sensor_type == SensorType.SOIL_MOISTURE:
            if self.zone_id is None:
                raise ValueError("Soil moisture requires a zone ID.")

            if self.unit != SensorUnit.ADC:
                raise ValueError("Soil moisture must use ADC units.")

            if type(self.value) is not int:
                raise ValueError("Soil moisture must be an integer.")

        elif self.sensor_type in (
            SensorType.TEMPERATURE,
            SensorType.HUMIDITY,
        ):
            if self.zone_id is not None:
                raise ValueError("Environmental sensors must not have a zone ID.")

            if type(self.value) is not float:
                raise ValueError("Environmental readings must be floats.")

            if (
                self.sensor_type == SensorType.TEMPERATURE
                and self.unit != SensorUnit.CELSIUS
            ):
                raise ValueError("Temperature must use Celsius units.")

            if (
                self.sensor_type == SensorType.HUMIDITY
                and self.unit != SensorUnit.PERCENT
            ):
                raise ValueError("Humidity must use percentage units.")

            if self.calibration is not None:
                raise ValueError(
                    "Moisture calibration is only supported for soil moisture sensors"
                )

        validate_measurement_range(self.sensor_type, self.value)

        return self

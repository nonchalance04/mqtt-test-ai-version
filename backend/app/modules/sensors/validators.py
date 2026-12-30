import math 


from app.modules.sensors.schemas import (
    SensorType, 
    SensorUnit,
    validate_measurement_range
)

def validate_soil_moisture(payload: str) -> int:
    try:
        value = int(payload)
    except ValueError:
        raise ValueError(
            "Soil moisture must be an integer"
        ) from None


    validate_measurement_range(
        SensorType.SOIL_MOISTURE,
        value
    )

    return value

def validate_temperature(payload: str) -> float: 
    try:
        value = float(payload)
    except ValueError:
        raise ValueError(
            "Temperature must be numeric"
        ) from None 

    if not math.isfinite(value):
        raise ValueError(
            "Temperature must be a finite number"
        )


    validate_measurement_range(
        SensorType.TEMPERATURE,
        value
    )

    return value

def validate_humidity(payload: str) -> float:
    try:
        value = float(payload)
    except ValueError:
        raise ValueError(
            "Humidity must be numeric"
        ) from None 

    if not math.isfinite(value):
        raise ValueError(
            "Humidity must be a finite number"
        )


    validate_measurement_range(
        SensorType.HUMIDITY,
        value
    )

    return value

def validate_sensor_payload(
        sensor_type: SensorType,
        payload: str 
) -> tuple[int | float, SensorUnit]:

    payload = payload.strip()

    if not payload:
        raise ValueError("Sensor payload cannot be empty")

    match sensor_type:
        case SensorType.SOIL_MOISTURE:
            return validate_soil_moisture(payload), SensorUnit.ADC

        case SensorType.TEMPERATURE:
            return validate_temperature(payload), SensorUnit.CELSIUS

        case SensorType.HUMIDITY:
            return validate_humidity(payload), SensorUnit.PERCENT

        case _:
            raise ValueError(f"Unsupported sensor type: {sensor_type}")
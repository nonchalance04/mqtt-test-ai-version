import paho.mqtt.client as mqtt

from app.core.config import (
    MQTT_BROKER_HOST,
    MQTT_BROKER_PORT,
    MQTT_CLIENT_ID,
    MQTT_KEEPALIVE,
)
from app.modules.mqtt.callbacks import (
    on_connect,
    on_disconnect,
    on_message,
    on_subscribe,
)

mqtt_client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id=MQTT_CLIENT_ID,
    protocol=mqtt.MQTTv311,
)

mqtt_client.on_connect = on_connect
mqtt_client.on_disconnect = on_disconnect
mqtt_client.on_message = on_message
mqtt_client.on_subscribe = on_subscribe


def connect_mqtt():
    mqtt_client.connect_async(
        host=MQTT_BROKER_HOST, port=MQTT_BROKER_PORT, keepalive=MQTT_KEEPALIVE
    )

    mqtt_client.loop_start()


def disconnect_mqtt():
    mqtt_client.disconnect()
    mqtt_client.loop_stop()

#include <Arduino.h>
#include <DHT.h>
#include <Preferences.h>
#include <WiFi.h>
#include <atomic>
#include <mqtt_client.h>
#include "secrets.h"

// Classic ESP32-D, both analog inputs on ADC1 for use with Wi-Fi.
constexpr int SOIL1 = 34, SOIL2 = 35, DHT_PIN = 4;
constexpr char DEVICE[] = "ESP32-HW-01";
constexpr int PUBLISH_QOS = 1;
constexpr uint32_t INTERVAL_MS = 5000;
const char* topics[] = {
  "irrigation/zone1/soil-moisture",
  "irrigation/zone2/soil-moisture",
  "irrigation/environment/temperature",
  "irrigation/environment/humidity"
};
const char* sensors[] = {"SOIL-01", "SOIL-02", "DHT-01", "DHT-01"};

DHT dht(DHT_PIN, DHT22);
uint32_t boot = 0, seq[4] = {};
String availability, clientId;
esp_mqtt_client_handle_t mqtt = nullptr;
// The ESP-MQTT task delivers events independently of the Arduino loop.
std::atomic<bool> connected{false};

void mqttEvent(void*, esp_event_base_t, int32_t eventId, void* data) {
  auto event = static_cast<esp_mqtt_event_handle_t>(data);
  switch (eventId) {
    case MQTT_EVENT_CONNECTED:
      connected = true;
      Serial.println("MQTT connected");
      break;
    case MQTT_EVENT_DISCONNECTED:
      connected = false;
      Serial.println("MQTT disconnected, reconnecting");
      break;
    case MQTT_EVENT_PUBLISHED:
      Serial.printf("PUBACK id=%d\n", event->msg_id);
      break;
    case MQTT_EVENT_ERROR:
      Serial.println("MQTT error, check broker address and credentials");
      break;
  }
}

bool startMqtt() {
  esp_mqtt_client_config_t config = {};
  config.broker.address.hostname = MQTT_HOST;
  config.broker.address.port = MQTT_PORT;
  config.broker.address.transport = MQTT_TRANSPORT_OVER_TCP;
  config.credentials.client_id = clientId.c_str();
  config.credentials.username = MQTT_USER;
  config.credentials.authentication.password = MQTT_PASSWORD;
  config.session.protocol_ver = MQTT_PROTOCOL_V_3_1_1;
  config.session.keepalive = 60;
  config.session.last_will.topic = availability.c_str();
  config.session.last_will.msg = "offline";
  config.session.last_will.qos = PUBLISH_QOS;
  config.session.last_will.retain = false;
  config.network.reconnect_timeout_ms = INTERVAL_MS;
  config.outbox.limit = 16 * 1024;

  mqtt = esp_mqtt_client_init(&config);
  if (!mqtt) return false;
  esp_err_t result = esp_mqtt_client_register_event(mqtt, MQTT_EVENT_ANY, mqttEvent, nullptr);
  if (result == ESP_OK) result = esp_mqtt_client_start(mqtt);
  if (result == ESP_OK) return true;

  Serial.printf("ESP-MQTT startup error %s\n", esp_err_to_name(result));
  esp_mqtt_client_destroy(mqtt);
  mqtt = nullptr;
  return false;
}

void setup() {
  Serial.begin(115200);
  Preferences prefs;
  if (!prefs.begin("soil-preview", false)) return;
  uint32_t previous = prefs.getUInt("boot", 0);
  if (previous < UINT32_MAX && prefs.putUInt("boot", previous + 1) == sizeof(uint32_t))
    boot = previous + 1;
  prefs.end();
  if (!boot) return;

  availability = String("irrigation/devices/") + DEVICE + "/availability";
  clientId = String("preview-") + DEVICE + "-" + String(ESP.getEfuseMac(), HEX);
  analogReadResolution(12);
  dht.begin();
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
}

void publishLive(const char* topic, const char* payload) {
  if (!connected) return;
  // ESP-MQTT copies the payload into its outbox and handles QoS 1 retries.
  int id = esp_mqtt_client_enqueue(mqtt, topic, payload, 0, PUBLISH_QOS, false, true);
  if (id < 0) {
    Serial.printf("MQTT enqueue failed (%d) for %s\n", id, topic);
    return;
  }
  Serial.printf("Queued id=%d topic=%s\n", id, topic);
}

void sample(int i, const String& value) {
  if (seq[i] == UINT32_MAX) ESP.restart();
  ++seq[i];
  char payload[384];
  int n = snprintf(payload, sizeof(payload),
    "{\"device_id\":\"%s\",\"sensor_id\":\"%s\",\"value\":%s,"
    "\"message_id\":\"%s-%d-%lu-%lu\",\"boot_counter\":%lu,\"sequence_number\":%lu}",
    DEVICE, sensors[i], value.c_str(), DEVICE, i, (unsigned long)boot,
    (unsigned long)seq[i], (unsigned long)boot, (unsigned long)seq[i]);
  if (n <= 0 || n >= (int)sizeof(payload)) {
    Serial.println("Sensor payload formatting failed");
    return;
  }
  publishLive(topics[i], payload);
}

void loop() {
  static uint32_t lastAttempt = 0, lastSample = 0;
  static bool wasConnected = false;
  delay(10);
  if (!boot) {
    delay(1000);
    Serial.println("NVS boot counter unavailable");
    return;
  }
  uint32_t now = millis();
  if (WiFi.status() != WL_CONNECTED) {
    wasConnected = false;
    if (now - lastAttempt >= INTERVAL_MS) {
      lastAttempt = now;
      WiFi.reconnect();
    }
    return;
  }
  if (!mqtt && !startMqtt()) {
    Serial.println("MQTT initialization failed, retrying");
    delay(INTERVAL_MS);
    return;
  }
  if (!connected) {
    wasConnected = false;
    return;
  }
  if (wasConnected && now - lastSample < INTERVAL_MS) return;
  wasConnected = true;
  lastSample = now;
  publishLive(availability.c_str(), "online");
  sample(0, String(analogRead(SOIL1)));
  sample(1, String(analogRead(SOIL2)));
  float temp = dht.readTemperature(), humidity = dht.readHumidity();
  if (isfinite(temp)) sample(2, String(temp, 1));
  if (isfinite(humidity)) sample(3, String(humidity, 1));
}

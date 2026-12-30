# Preview build

- [x] Read specification, compare available sources and inspect tests. Copy backend and lock without environments or credentials.
- [x] Resolve dependencies and bundle Chart.js.
- [x] Complete validation, ordering and calibration.
- [x] Implement PostgreSQL migrations, seeding and history.
- [x] Connect MQTT, HTTP and WebSocket delivery.
- [x] Build dashboard, simulator and firmware.
- [x] Exercise isolated services and browser, fix defects.
- [x] Document and verify clean archive.
- [x] Switch the ESP32 to ESP-MQTT for QoS 1 telemetry, heartbeat and offline will. Compile and rerun the preview tests.

## Results

- Reused the available learning backend and extended its uv lock in the preview only.
- Fixed Ubuntu broker configuration access for loopback use. Updated the test client and tightened clock and counter validation.
- 50 pytest checks passed. Browser integration passed both in the workspace and after extraction. The firmware compiled for ESP32 Dev Module.
- See TEST_REPORT.md for evidence and README.md for operating procedures.

## Pending physical verification

- [ ] Connect real ESP32-D and probes on an authorized private LAN. Match PUBACK IDs in Serial Monitor and verify QoS 1 delivery, Wi-Fi recovery, actual readings, NVS, power loss and calibration.

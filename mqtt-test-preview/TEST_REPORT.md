# Verification report · 29 December 2026

Ubuntu 26.04.1 LTS, Python 3.14.4, uv 0.13.14, PostgreSQL 18.7, Mosquitto 2.0.22, Node 24.20.0, Playwright 1.66.1 and Brave 159.1.101.68. Native local processes, one Uvicorn worker for browser tests. No connection to an existing application database or broker.

## Passed

- `./preview test` completed with **50 passed in 2.47 s** after switching to the Starlette-preferred httpx2 client. The initial 48-test run used httpx and emitted a deprecation warning. Additional cases cover older reception times and invalid counters/time offsets.
- Unit checks include numeric limits, strict model types, UTC normalization, bad UTF-8 and topics, frozen readings, wrong units, counters and missing IDs, stable ordering, different sources, overload, calibration directions and clamping. A controlled clock checks 30, 31, 60 and 61 seconds.
- The integration case used an empty PostgreSQL cluster, repeatable migrations/seed, actual Mosquitto, mosquitto_pub, Paho, SQL queries and FastAPI TestClient. Verified valid retained replay suppression before any live data, four distinct legacy values in SQL and REST, WebSocket snapshot, invalid assignments, historical exclusion, duplicate message ID, fallback protection, time and sensor filters, bounded results and concurrent row locking.
- The full browser script passed using real Uvicorn on 18001 and MQTT 11884. A second run used a clean zip extraction on ports 8001 and 1884, uv offline with previously downloaded wheels, local Swagger UI and external page requests blocked. No fabricated initial readings. Four legacy samples appeared live. Structured steps added eight rows. Duplicate, delayed, invalid, historical and legacy downgrade attempts preserved row IDs, values and timestamps. Reboot added four rows and the older boot was ignored. Heartbeat and offline status changed independently.
- Verified desktop 1440 × 940 and mobile 390 × 940 viewports, no page overflow, real Chart.js data, zone, kind and time selection, and table. During the planned API restart Brave logged a refused connection and a WebSocket failure, then reconnected without refresh. No uncaught JavaScript errors. Retained replay count advanced, persisted history survived, old boot and downgrade remained rejected. After broker restart, one new publish added exactly one row (17 total). With publishing stopped, stale and no recent data appeared on the live page.
- A separate clean legacy profile sent four numeric readings through the simulator. REST confirmed missing counters, no profile on the first probe and a reversed version 2 profile on the second.
- Arduino CLI 1.6.0 compiled the ESP-MQTT sketch with placeholder credentials for esp32:esp32:esp32 on ESP32 core 4.0.0. Program storage was 1,086,993 bytes (82%) and globals used 50,296 bytes (15%). The linker map includes ESP-MQTT initialization, startup and enqueue functions. Only the DHT and Adafruit Unified Sensor libraries were added to the board package.
- After the firmware switch, `./preview test` passed all 50 tests in 3.53 seconds. These checks exercise the preview's Python and MQTT pipeline. Verifying QoS 1 from the physical board requires the Serial Monitor and mosquitto_sub checks in README.

## Limits and fixes

The first private broker launch failed because Ubuntu confined the system Mosquitto binary and denied access to the workspace configuration. The default now uses Mosquitto 2 local-only mode. All default tests passed. The opt-in LAN config still needs a broker allowed to read private configuration files. No host policy was changed.

Physical ESP32 upload, NVS across real power loss, electrical probe calibration, DHT22 accuracy, Wi-Fi, and the optional LAN listener were not verified. Mobile checks used a browser viewport. No load or prolonged outage endurance testing was performed. Queue overflow was tested deterministically with a bounded queue. See README for reproduction and hardware verification.

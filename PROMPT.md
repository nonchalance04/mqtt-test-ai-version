# Build MQTT-test as a complete, runnable local preview

Astra 6.3, act as my implementation and testing partner. I explicitly want you to build the entire MQTT-test website for this preview. Temporarily set aside my usual one-step-at-a-time teaching format for this task only. Create the actual files, run the software, test the result, fix failures and deliver the working project. A plan, tutorial, screenshots or snippets alone will not complete the task. Continue through all stages without asking for routine confirmations.

My goal is to run the finished application on Ubuntu, watch two zones update in real time, publish my own readings, inspect saved history and test failures before I resume coding it myself.

## 1. Protect my learning project

- My original project is at /mnt/storage/projects/mqtt-test/backend on my Ubuntu laptop. The last confirmed checkpoint was Step 5.4B.7, reception timestamp ordering. Step 5.4B.7A was next. Inspect any available project copy and tests first, since my actual code may have progressed.
- Treat the original as read-only. Build in a new sibling directory named mqtt-test-preview, or a new directory of that name in your writable workspace. Choose a fresh suffix if occupied. Never edit my original files, change my Git branch, reset work, modify my learning tracker or overwrite existing data.
- If I provide a source archive or accessible project, reuse the relevant source and lockfile in the isolated copy. Exclude credentials, local environments and Git metadata. If you cannot access my source, build a standalone implementation from this specification and disclose that in the handoff. Keep going without waiting for an upload.
- Use a separate PostgreSQL database, a separate test database, unique MQTT client IDs and an isolated local Mosquitto broker. Suggested preview ports are 1884 for MQTT and 8001 for HTTP. Make them configurable. Keep my existing broker, retained messages, database and services untouched. Bind to loopback by default. Do not deploy publicly or connect to real actuators.
- Scope is the MQTT sensor monitoring website. Leave out automated watering, pump and valve controls, Random Forest training, mobile apps and unrelated thesis modules.

## 2. Preserve the stack

Target Ubuntu 26.04.1 LTS, Python 3.14.4, uv, FastAPI, Uvicorn, Pydantic v2, Eclipse Mosquitto, Paho MQTT with MQTT 3.1.1 and callback API VERSION2, PostgreSQL, SQLAlchemy 2, Psycopg 3, Alembic and pytest. Use compatible locked dependencies. Document any necessary version change.

Keep the modular FastAPI structure under backend/app with core, modules/mqtt, modules/sensors and main.py. Extend it with focused persistence, API and WebSocket code. Serve responsive HTML, CSS, vanilla JavaScript and a locally bundled Chart.js from FastAPI. Keep runtime local and independent of external CDNs or cloud services. Include dependency and license information. Use a single application worker for the in-process subscriber and live state.

## 3. Complete the sensor pipeline

Finish the deferred MQTT integration tests and all remaining Phase 5 work, then implement the database, simulator, API, WebSocket, dashboard and hardware example. Preserve existing working interfaces and tests where available.

Subscribe to irrigation/# at QoS 1, keepalive 60. Support these exact live topics and example legacy payloads.

| Topic | Payload | Meaning |
| --- | --- | --- |
| irrigation/zone1/soil-moisture | 2500 | Zone 1 soil ADC |
| irrigation/zone2/soil-moisture | 2800 | Zone 2 soil ADC |
| irrigation/environment/temperature | 31.5 | Shared DHT22, °C |
| irrigation/environment/humidity | 78.4 | Shared DHT22, % |

Parse configured positive zone IDs, initially 1 and 2. Shared readings have zone_id=null. Soil ADC must be an integer from 0 through 4095. Temperature must be between −40 and 80 °C and humidity between 0 and 100%. Preserve strict frozen SensorReading models, unit checks, centralized limits and the existing numeric text parser. Reject bad UTF-8, malformed topics, empty or malformed payloads, booleans, non-finite values, invalid units, mismatched assignments and naive timestamps without killing the subscriber.

Also accept structured JSON. For example, on irrigation/zone1/soil-moisture use this shape with a current timestamp when publishing live data.

```json
{
  "value": 2450,
  "device_id": "ESP32-01",
  "sensor_id": "SOIL-01",
  "message_id": "ESP32-01-SOIL-01-7-101",
  "boot_counter": 7,
  "sequence_number": 101,
  "measured_at": "2026-12-29T09:00:10Z"
}
```

Derive zone, sensor type and unit from the topic. Capture received_at in UTC immediately on callback entry. Never accept a publisher-supplied reception time. Keep measured_at optional, normalize aware timestamps to UTC and distinguish known measurement time from unknown or suspect device clocks.

Implement and test these rules.

1. boot_counter and sequence_number are optional as a pair. Both require device_id and sensor_id. Accept zero, reject negatives, booleans, floats and numeric strings. Keep message_id optional.
2. Validate configured device and physical sensor assignments. Track ordering per physical source and measurement stream so temperature and humidity from one DHT22 remain independent. Compare (boot_counter, sequence_number) lexicographically. Accept (7,100) → (7,101) → (8,1). Reject duplicates, older sequences and (7,9999) after (8,1). Do not compare counters from unrelated devices.
3. For legacy streams, accept only strictly newer received_at. Once a stream uses counters, prevent silent fallback to reception ordering. Persist ordering and deduplication across restarts. Use stable message identities when available. Document the limits of deduplicating anonymous numeric payloads.
4. Keep comparison and replacement atomic and thread-safe. Preserve SensorStorage.save, get and get_all where available. Bridge Paho's callback thread to the application safely using bounded processing with observable overload handling. Keep database operations and WebSocket sends out of the callback. Persist accepted readings and ordering consistently before broadcasting. Handle reconnects, resubscription and shutdown cleanly.
5. Separate historical traffic under irrigation/history/... from live data. Retained sensor replays, historical, rejected, duplicate and out-of-order messages must never refresh live state or replace the latest accepted reading. Document retained-message handling and use non-retained live publishing. Keep device availability messages separate.
6. Compute two independent ages from received_at and trustworthy measured_at. Default to FRESH through 30 seconds, STALE over 30 through 60 seconds, NO_RECENT_DATA over 60 seconds and UNKNOWN when the relevant time is missing or unverifiable. Make thresholds configurable. Status must change even when publishing stops. Never substitute reception time for missing measurement time.
7. Always preserve raw ADC. Support versioned per-sensor calibration. For demo relative moisture, use configurable dry and wet endpoints, handle reversed direction, reject equal endpoints and clamp the result to 0–100%. Label demo percentages clearly. Show “Uncalibrated” when no valid profile exists. Never present relative moisture as volumetric water content (VWC).

## 4. Make the website usable

- Supply database migrations, isolated demo configuration and repeatable seeding for two soil probes and one shared DHT22. Preserve raw values, units, both timestamps, source IDs, ordering metadata and calibration provenance. Provide indexed, bounded history queries with zone, sensor and time filters. Restore latest accepted state after restart with its original timestamps.
- Preserve GET / and GET /health. Serve the dashboard at /dashboard. Provide documented REST endpoints for latest values, history and status, FastAPI documentation at /docs and a WebSocket for live updates. Load initial state and recover missed updates on reconnect without regressing to older values.
- Build a clean, responsive dashboard with Zone 1 and Zone 2 cards, raw ADC, relative moisture, shared temperature and humidity, last update times, separate freshness indicators, interactive history charts and a recent readings table. Label units, time zone and data source. Default to Asia/Manila for display and store UTC.
- Show broker, backend, database, WebSocket and device status independently. Use device heartbeat or last will with timeout. Distinguish simulated hardware from physical hardware. Handle empty data, stale readings, disconnections, retries and errors visibly. All controls must work. Do not hardcode dashboard values or generate fake readings in the browser.

## 5. Let me test with and without hardware

Provide a Python ESP32 simulator that sends actual MQTT messages through Mosquitto. Include configurable intervals, reproducible values, persistent simulated boot counts, per-stream sequences, device availability and commands to pause, restart and inject invalid, duplicated, delayed, historical and retained samples. Include separate legacy and structured demo modes. Make it easy to run a clean legacy test without weakening ordering protection.

Include an Arduino IDE ESP32-D example using Wi-Fi and PubSubClient for two capacitive probes and a shared DHT22. Match the backend JSON and topic contract, persist the boot counter, reconnect cleanly and omit untrusted measurement times. Use configurable pins, a secrets template and documented library dependencies. Explain how to switch from simulator to hardware without colliding identities. Document a separate opt-in local network broker setup for the ESP32. Keep the default demo local. State actual publishing QoS and hardware test limitations honestly.

## 6. Verify the build before delivery

Provide an Ubuntu quick start with prerequisites, .env.example, uv.lock, migrations and start, stop and test commands. Prefer one command to start the preview after prerequisites. Include a documented native Ubuntu path with uv, Mosquitto and PostgreSQL. Any optional container setup must remain isolated. Avoid system-wide changes, real secrets and destructive resets.

Run automated tests and a real end-to-end smoke test wherever possible. Fix failures and rerun. Verify the following.

- Start from a clean preview database. With the simulator off, the dashboard shows no fabricated values. Publish the four legacy examples and confirm all four independent readings in PostgreSQL, REST and the browser without refreshing.
- Start structured publishing. Demonstrate a new sequence, duplicate, delayed packet, simulated reboot, older boot and attempted legacy downgrade. Verify which values and timestamps remain unchanged.
- Test validation boundaries, wrong assignments, retained replay on reconnect, historical messages and freshness at 30, 31, 60 and 61 seconds using a controlled clock.
- Stop the publisher and observe freshness changes. Restart the broker, reconnect the browser and restart FastAPI. Verify history persists, ordering survives and messages are not double-processed.
- Check desktop and mobile layouts, charts, filters and browser console where browser tools are available. Confirm the dashboard works without an internet connection after setup.
- Verify the final delivery can be started from a clean extracted copy. If a tool, service or physical device is unavailable, complete independent work, specify exactly what was unverified and provide the local verification commands. Never report a mocked check as a real integration test.

## 7. Deliver the result

Provide a complete downloadable mqtt-test-preview.zip if supported, otherwise the complete project directory in the workspace. Include the backend, frontend, simulator, firmware example, configuration templates, migrations, tests, scripts, README and test report. Exclude secrets, virtual environments, database files, caches and Git metadata.

Start your final response with the project location and the shortest copy-paste Ubuntu commands to launch the preview. Give me the actual dashboard URL, a five-minute manual test with exact mosquitto_pub commands and expected visible results, shutdown instructions and a concise list of passed, failed and unverified checks. Include a short map connecting the finished modules to my code-along roadmap. Leave my original progress unchanged so I can resume at my own checkpoint.

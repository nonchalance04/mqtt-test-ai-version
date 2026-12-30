# Fieldview · MQTT-test preview

A local, two-zone sensor dashboard. All readings originate from MQTT. This preview contains no actuator controls. The original learning backend, checkpoint and services remain independent.

Try the [React Native dashboard and code-along](mobile/README.md) with this backend.

## Start on Ubuntu

Tested on Ubuntu 26.04.1 LTS with CPython 3.14.4, uv 0.13.14, Mosquitto 2.0.22, PostgreSQL 18.7 and a Chromium browser. Use a normal user with a writable Linux directory. You need Python 3.14, uv, the Mosquitto 2 broker and clients, PostgreSQL server and client binaries, and pg_config. Check existing tools first.

```bash
python3 --version
uv --version
mosquitto -h | head -1
command -v mosquitto_pub psql pg_config
ls "$(pg_config --bindir)"/{postgres,initdb,pg_isready,createdb}
```

On a **new machine** missing these prerequisites, the Ubuntu package names are below. These optional administration commands can install and start system services. Skip them on a configured laptop. The preview itself uses no sudo or system service management.

```bash
sudo apt install python3.14 postgresql-18 postgresql-client-18 libpq-dev mosquitto mosquitto-clients unzip pipx
pipx install uv
export PATH="$HOME/.local/bin:$PATH"
```

Extract into an empty directory if using the archive. From the parent of this folder run the following.

```bash
cd mqtt-test-preview
./preview start
```

Open [the dashboard](http://127.0.0.1:8001/dashboard) when the URL prints. The first run downloads locked Python packages, creates a private database, migrates it and seeds assignments. No example readings are inserted. After setup `UV_OFFLINE=1 ./preview start` works with the installed environment. Browser assets are local. Keep the launcher running. To immediately see live data run `./preview sim` from a second terminal in this folder. For manual testing do the legacy steps below **first**.

Stop publishing with `quit` or Ctrl+C in the simulator. Stop all preview services with Ctrl+C in the launcher, or `./preview stop` from this directory. Wait for shutdown before reusing ports. History and the simulated boot counter persist. To inspect startup errors see `.runtime/demo/{api,broker,postgres}.log`.

## Five-minute walkthrough

1. Start with an unused profile. The default is `demo`. If a prior run already used counters, use `export PROFILE=walk2` in **each** terminal before launching. Expect a blank dashboard, a connected broker and an offline device.
2. In a second terminal publish these four non-retained QoS 1 samples.

```bash
mosquitto_pub -h 127.0.0.1 -p 1884 -q 1 -t irrigation/zone1/soil-moisture -m 2500
mosquitto_pub -h 127.0.0.1 -p 1884 -q 1 -t irrigation/zone2/soil-moisture -m 2800
mosquitto_pub -h 127.0.0.1 -p 1884 -q 1 -t irrigation/environment/temperature -m 31.5
mosquitto_pub -h 127.0.0.1 -p 1884 -q 1 -t irrigation/environment/humidity -m 78.4
```

3. Within about two seconds expect 2500 and 2800 ADC, demo 38.9% and 15.8%, 31.5 °C and 78.4%. The table shows four rows, fresh reception and unknown measurement times. Manual publishing does not send heartbeats. Try the chart selectors and hover over points.
4. Run `./preview sim --paused` and wait for Device online. Type each line separately in the simulator.

```text
step
step
duplicate
delayed
invalid
historical
downgrade
restart
older
quit
```

Each step adds four rows with measurement times and increasing sequence numbers. The five injections after step two leave the values and both times unchanged. Restart increments the boot and adds four rows beginning at sequence 1. The older boot cannot overwrite them. Expect 16 total rows in [history](http://127.0.0.1:8001/api/history) and 12 shown in the table. After quit, watch fresh turn stale after 30 seconds and no recent data after 60 seconds.
5. Run `./preview restart-broker`, wait for reconnection, then `./preview restart-api`. The dashboard retries and restores saved readings. Repeat the first numeric publish. It should now be ignored. Use `./preview stop` to finish.

## Configuration and isolation

Copy `.env.example` to `.env` for overrides. Use unquoted KEY=value lines. Environment variables win. Run all commands in this folder with the same settings. For example, in both terminals set `export PROFILE=legacy1 HTTP_PORT=8012 MQTT_PORT=1892`. Start normally and run `./preview sim --mode legacy --interval 3 --seed 42`. A new profile gives clean history without resetting another profile. Use lowercase profile names up to 26 characters beginning with a letter, followed by letters, digits or underscores.

- The supervisor uses `uv sync --locked` in backend, then `python -m alembic upgrade head` and `python -m app.database` inside the private environment. These operations are repeatable. A single Uvicorn worker owns Paho and a background writer.
- Each profile uses its own PostgreSQL data directory, database mqtt_PROFILE, bootstrap user preview_PROFILE and generated SCRAM password under .runtime. PostgreSQL listens only on a private temporary Unix socket. The preview never needs your existing PostgreSQL password. Preserve .runtime privately. Do not commit, share or move active data directories. The preview is intended for trusted local testing.
- The dedicated Mosquitto 2 process uses local-only mode, anonymous loopback access and no persistence. Any local user can publish. Port conflicts abort startup. The web server binds 127.0.0.1. Use high free ports and leave the normal broker on 1883 alone. Paho clients use distinct random IDs.
- ZONE_IDS lists two distinct positive numbers in probe order. DEVICE_ID defaults to ESP32-01. The configured source label describes the profile. Anonymous messages have no authenticated device identity. Use a new profile when changing assignments or hardware.
- PROFILE_1 and PROFILE_2 contain version,dry,wet for SOIL-01 and SOIL-02. Change version when changing endpoints, e.g. PROFILE_1=2,1000,3200. Empty means uncalibrated. Relative moisture is 100 × (ADC − dry) / (wet − dry), clamped to 0–100 and rounded to one decimal. Endpoints must be distinct ADC values. Saved samples retain their raw ADC, calibration ID, version and percentage. The calibration table keeps endpoints. Demo percentages are not VWC.
- FRESH_SECONDS, RECENT_SECONDS, HEARTBEAT_TIMEOUT and QUEUE_SIZE default to 30, 60, 15 and 512. Keep heartbeat timeout above the publishing heartbeat interval. Local display uses Asia/Manila, storage uses UTC.

## MQTT and ordering contract

Paho MQTT 3.1.1 callback API VERSION2 subscribes to irrigation/# at QoS 1 with a 60-second keepalive. Live topics are exactly those in the walkthrough for default zones. Soil is integer 0–4095 ADC. Shared DHT-01 temperature is −40 to 80 °C and humidity 0–100%, both zone_id null. JSON uses a real number for value. Legacy numeric text uses the original range validators. Sample structured publish for a separate profile with no simulator running follows.

```bash
mosquitto_pub -h 127.0.0.1 -p 1884 -q 1 -t irrigation/zone1/soil-moisture \
  -m "{\"device_id\":\"ESP32-01\",\"sensor_id\":\"SOIL-01\",\"value\":2450,\"boot_counter\":7,\"sequence_number\":101,\"message_id\":\"ESP32-01-SOIL-01-7-101\",\"measured_at\":\"$(date -u +%FT%TZ)\"}"
```

- The server derives zone, kind and unit. It rejects unknown keys including received_at. Omit counters together or send both as nonnegative JSON integers including zero, with both configured IDs. Use a unique optional message_id per stream. Omit measured_at when unsynchronized. Aware ISO times normalize to UTC. Pre-2020 and future times are preserved as suspect with unknown age. This heuristic cannot detect all incorrect clocks.
- Each topic has one fixed physical assignment. Soil probes have separate streams. DHT temperature and humidity order independently. A PostgreSQL row lock serializes comparison and insertion per stream. Latest uses greatest committed insertion ID per stream. A unique (topic, message_id) constraint persists deduplication. Counter pairs must increase lexicographically. Once accepted, counters are mandatory for the stream. Before then reception time must increase strictly. Identical anonymous numbers with new reception times cannot be distinguished from genuine repeat observations.
- Reception is captured in UTC on callback entry. Paho enqueues up to QUEUE_SIZE events with at most 4096 payload bytes each. Overflow drops the incoming event. The writer validates and commits before snapshots. Queue drops and database failures are counted, without durable retry. MQTT acknowledgment does not guarantee SQL persistence. A clean session may miss messages during outages. A restarted API reloads actual committed rows, including original times.
- History queries show accepted live samples only. Traffic under irrigation/history/ is counted and discarded. Retained replays are ignored, including availability replays. MQTT 3.1.1 clears RETAIN for initial forwarding to existing subscribers, so a valid retained publish can arrive as live on first delivery. Always publish live traffic without retain. The simulator's retained command uses invalid ADC 4096 to protect live state. Run restart-api while the retained sample exists to see the retained count increment. Use clear to remove that test sample.
- Simulator publishes QoS 1. It increments the boot file at startup and on restart. Commands pause and resume affect readings, while heartbeat continues every four seconds. Step publishes a batch. Duplicate repeats the last soil 1 payload. Delayed sends an earlier sequence after a step. Older sends the previous boot with sequence 9999. Downgrade sends numeric 2222. Invalid sends 4096. Historical uses a history topic. Use structured mode for ordering experiments. A duplicate anonymous legacy sample can be accepted. Default interval is five seconds. Device availability uses online/offline on irrigation/devices/DEVICE_ID/availability with a last will and timeout.

## HTTP and live state

[Local Swagger UI](http://127.0.0.1:8001/docs) documents GET routes. The original / and /health report process liveness. Use /api/status for database, broker, device, queue and counters. /api/latest returns latest, zones, status and server time. Each reading carries reception and measurement ages in seconds. Both are fresh through 30 seconds, stale through 60, then NO_RECENT_DATA. Missing and suspect measurement times remain UNKNOWN.

WebSocket ws://127.0.0.1:8001/ws sends full snapshots about once per second. Intermediate readings between frames are available from history. The client falls back to REST during retries and refetches chart and table data after changes. History is newest first by reception time. Bounds are inclusive and timezone-aware. Limit defaults to 100, maximum 500. URL-encode plus signs in offsets. Sensor filters use assigned sensor IDs, including for legacy data.

```bash
curl -s http://127.0.0.1:8001/api/status
curl -s 'http://127.0.0.1:8001/api/history?zone=1&sensor=SOIL-01&kind=soil_moisture&limit=10'
curl -s 'http://127.0.0.1:8001/api/history?kind=humidity&start=2026-01-01T00:00:00Z&end=2027-01-01T00:00:00Z'
```

## Verification

From this directory run `./preview test`. It creates a random test profile, a fresh PostgreSQL cluster and a real broker on 21884, checks ports 21884 and 28001 are free, uses FastAPI TestClient, and removes only that test profile after completion. Use `./preview test -k bounds` for a subset. The integration test reads PostgreSQL directly and exercises the API, WebSocket, Paho and real mosquitto_pub traffic. For the full browser test use an unused profile, defaults for all other options and a locally installed Chromium-based browser. The test publishes samples and restarts its own API and broker.

```bash
# Terminal A
PROFILE=browser1 ./preview start
# Terminal B, in the same project directory
tools=$(mktemp -d)
npm install --prefix "$tools" playwright@1.66.1
PROFILE=browser1 NODE_PATH="$tools/node_modules" BROWSER_BIN=/usr/bin/brave-browser node scripts/browser.cjs
PROFILE=browser1 ./preview stop
```

Replace BROWSER_BIN with your Chromium executable if needed. Allow about 90 seconds for the real-time timeout checks. The test blocks external page requests, checks JavaScript errors, and writes temporary desktop and mobile screenshots under /tmp. During deliberate API downtime the browser can report refused connections. See [actual results](TEST_REPORT.md).

To package again run `python3 scripts/package.py` from this folder. The archive is written one directory above. Check with `unzip -t ../mqtt-test-preview.zip`. For a clean extraction use the following.

```bash
dest=$(mktemp -d)
unzip -q ../mqtt-test-preview.zip -d "$dest"
cd "$dest/mqtt-test-preview"
./preview test
./preview start
```

## Optional physical ESP32-D

For the complete phone and ESP32 walkthrough using `.env`, see [Fieldview hardware setup](HARDWARE_SETUP.md).

Use a **new profile** and a dedicated broker on an isolated trusted LAN. The default broker cannot accept LAN traffic. Stop the simulator and demo first. Wi-Fi and broker passwords stay out of the repository. The optional listener uses password authentication over plain MQTT. It does not encrypt credentials or telemetry. Do not expose it to untrusted networks or forward any ports.

The following opt-in configuration uses two listeners on the same isolated preview Mosquitto process. Substitute your computer's private LAN address, use an unused profile and pick a new password. Create the password file only once.

```bash
export PROFILE=hardware1 SOURCE=hardware DEVICE_ID=ESP32-HW-01
export LAN_IP=192.168.1.20 LAN_PORT=1885
mkdir -m 700 -p .runtime/hardware1
test -e .runtime/hardware1/lan.passwd || mosquitto_passwd -c .runtime/hardware1/lan.passwd probe
./preview start
```

The launcher generates .runtime/hardware1/mosquitto.conf with loopback 1884 and authenticated LAN 1885. The HTTP server stays local. This option needs a Mosquitto installation permitted to read configuration and password files in this directory. Ubuntu's packaged AppArmor profile on the test machine blocks these paths. Use a host where this private setup is permitted for the optional hardware run. The launcher never changes AppArmor, firewall rules or system broker files. If the broker log shows a config access error, the default local demo still works with LAN_IP empty.

1. In Arduino IDE install Espressif's ESP32 board package 4.0.0 and select **ESP32 Dev Module**. The package includes ESP-MQTT (`mqtt_client.h`), WiFi and Preferences. In Library Manager install Adafruit DHT sensor library 1.4.7 and Adafruit Unified Sensor 1.1.15.
2. Open firmware/SoilMonitor/SoilMonitor.ino. Copy secrets.example.h alongside it as secrets.h and enter local SSID, Wi-Fi password, LAN_IP, LAN_PORT, username probe and the new broker password. Set pins in the sketch for your board. Defaults are ADC1 GPIO34 and GPIO35 for the two capacitive probes, and GPIO4 for DHT22 data. Confirm the module's electrical requirements and pin mapping before connecting anything.
3. Verify in the IDE or run `arduino-cli compile --fqbn esp32:esp32:esp32 firmware/SoilMonitor` with libraries installed. Upload through the selected serial port. Expect heartbeat, two ADC streams and shared temperature and humidity every five seconds. Check Serial Monitor at 115200 for errors. Test disconnection and power cycling. Confirm boot increases and sequence starts at 1 per stream. Use a fresh identity and profile after erasing NVS.
4. The sketch persists boot in NVS and omits measured_at. The dashboard should show unknown measurement age. ESP-MQTT uses MQTT 3.1.1 with a 60-second keepalive. Readings, online heartbeats and the offline last will use **QoS 1** with retain disabled.
5. In Serial Monitor, match each `Queued id=...` line with a `PUBACK id=...` line. The latter confirms receipt by Mosquitto. Check /api/history separately for database commits. The MQTT packet ID can be reused. Each reading keeps its own JSON message_id across retries so the backend can discard duplicates.
6. To check delivery on the local listener, run the command below during a hardware session. Expect `qos=1 retain=0` on the availability and sensor topics. Interrupt Wi-Fi and restore it. Check that Device goes offline after the timeout and updates resume after reconnection. The sketch pauses sampling during disconnection. ESP-MQTT can retry pending messages from its 16 KiB RAM outbox until expiry. Power loss clears that buffer. Serial Monitor reports enqueue failures, including a full outbox.

```bash
mosquitto_sub -h 127.0.0.1 -p 1884 -q 1 -t 'irrigation/#' -F 'qos=%q retain=%r %t %p'
```

Stop the subscriber and preview launcher with Ctrl+C in their respective terminals. Use a fresh shell for the simulator to avoid reusing hardware settings. For details about acknowledgment events and the outbox, see the [ESP-MQTT programming guide](https://docs.espressif.com/projects/esp-mqtt/en/stable/esp32/).

## Code-along map

| Stage | Files to study |
|---|---|
| Step 5.4B.7 and next ordering work | backend/app/modules/sensors/storage.py, schemas.py and pipeline.py |
| MQTT integration | backend/app/modules/mqtt, core/lifespan.py and backend/tests |
| PostgreSQL | backend/migrations/versions/001_streams.py and backend/app/database.py |
| API and browser | backend/app/main.py and backend/static/index.html, app.js, style.css |
| Device testing | backend/simulator.py and firmware/SoilMonitor |

The supplied backend and lock were copied into this project before development. There were no source test files to carry over. This preview does not advance the original learning tracker.

## Dependencies and licenses

Python requirements and hashes live in backend/pyproject.toml and backend/uv.lock. [Python license inventory](licenses/python.txt) lists the installed Linux runtime and development packages. The frontend vendors Chart.js 4.6.4 and @kurkle/color 0.6.6 (MIT, licenses/chart.js.txt and licenses/color.txt) and Swagger UI Dist 5.36.0 (Apache-2.0, licenses/LICENSE, NOTICE and bundle notices). Vendored files are the upstream UMD chart bundle, Swagger bundle and stylesheet. No node_modules are required to run the site. Optional Playwright is Apache-2.0. PostgreSQL, Eclipse Mosquitto, the ESP32 core and Arduino libraries are separate prerequisites distributed by their respective publishers. No new license is asserted over the supplied learning code.

# Fieldview setup for a physical ESP32 and Android phone

Use this guide for the existing Ubuntu workstation, a classic ESP32 Dev Module, two analog soil probes, a DHT22, and the Fieldview Android development build. For a fresh computer, first follow the [Ubuntu prerequisites](README.md#start-on-ubuntu) and the [Android build prerequisites](mobile/README.md#android-development-build-over-usb).

The ESP32 sends readings over Wi-Fi to Mosquitto on the computer. FastAPI stores readings in PostgreSQL and sends them to Fieldview over WebSocket through the phone's USB connection. Keep the computer running during testing.

## First-time setup

### 1. Check the computer and network

Open a fresh terminal in the project root, the folder containing `preview`. Start every new terminal in that folder. Previously exported settings take precedence over `.env`.

```bash
pwd
ip -4 route show default
```

Use the address after `src` on the interface that reaches the ESP32. A wired computer and a Wi-Fi ESP32 can share the same network. Use a trusted private LAN where clients can communicate. The MQTT listener uses a password but sends credentials and data without encryption. Keep port 1885 off the public internet.

### 2. Check the computer's .env file

The project root already has this configuration. If the computer's address has changed, update `LAN_IP` here and `MQTT_HOST` in step 6.

```dotenv
PROFILE=hardware1
SOURCE=hardware
DEVICE_ID=ESP32-HW-01
LAN_IP=192.168.100.223
LAN_PORT=1885
```

The launcher reads this file automatically and fills in defaults from `.env.example`. The hardware profile keeps its database separate from the simulator. Leave `./preview sim` stopped.

### 3. Create the broker account once

Run this in the project root. The check protects an existing password file from being overwritten.

```bash
mkdir -m 700 -p .runtime/hardware1
if [ ! -e .runtime/hardware1/lan.passwd ]; then
  mosquitto_passwd -c .runtime/hardware1/lan.passwd probe
fi
```

When prompted, enter a new MQTT password twice. Save it for step 6. The terminal may show no characters while you type. The username is `probe`. The separate device ID `ESP32-HW-01` is already in the sketch.

If the file exists and you need to reset the password, use `mosquitto_passwd .runtime/hardware1/lan.passwd probe` without `-c`. Restart the backend and update and upload the firmware after changing the password.

### 4. Start the backend in Terminal 1

```bash
./preview start
```

Leave it running. In a browser, open [the latest readings](http://127.0.0.1:8001/api/latest). Expect the hardware profile and an offline device until the ESP32 connects. Check the broker before troubleshooting the board if startup fails.

```bash
tail -n 40 .runtime/hardware1/broker.log
```

If the log reports a configuration or password file access error, the project's Ubuntu test host had an AppArmor restriction on these paths. Have the host administrator review Mosquitto's access to the two files in `.runtime/hardware1/` or use a host that permits this configuration. If the address cannot be assigned, repeat step 1 and correct `LAN_IP`.

### 5. Connect the sensors

Disconnect power first. Verify the board pinout and the supply and signal voltage requirements of your exact modules. The [sketch](firmware/SoilMonitor/SoilMonitor.ino) uses these defaults.

| Connection | Classic ESP32 pin |
|---|---|
| Zone 1 capacitive probe analog output | GPIO34 |
| Zone 2 capacitive probe analog output | GPIO35 |
| DHT22 data | GPIO4 |
| All sensor grounds | GND |

Connect each sensor's power according to its module documentation. Check whether your DHT22 module already includes the data pull-up. If your board or sensor type differs, adjust the sketch before uploading.

### 6. Give the ESP32 its connection settings

In Terminal 2, create the local header without overwriting an existing file.

```bash
cp -n firmware/SoilMonitor/secrets.example.h firmware/SoilMonitor/secrets.h
```

Edit `firmware/SoilMonitor/secrets.h`. Replace the three placeholders with your Wi-Fi name, Wi-Fi password and the MQTT password from step 3.

```cpp
#pragma once
#define WIFI_NAME "YOUR_WIFI_NAME"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
#define MQTT_HOST "192.168.100.223"
#define MQTT_PORT 1885
#define MQTT_USER "probe"
#define MQTT_PASSWORD "YOUR_MQTT_PASSWORD"
```

The computer reads `.env`. The ESP32 uses the settings compiled from `secrets.h`. Keep both files private.

### 7. Upload and verify the firmware

1. Connect the ESP32 to the computer with a USB data cable.
2. In Arduino IDE, install **esp32 by Espressif Systems** through Boards Manager. The project was compiled with version 4.0.0.
3. In Library Manager install **DHT sensor library by Adafruit** 1.4.7 and **Adafruit Unified Sensor** 1.1.15.
4. Open `firmware/SoilMonitor/SoilMonitor.ino`. Select **ESP32 Dev Module** and the board's serial port.
5. Click **Verify**, then **Upload**. Open Serial Monitor at **115200 baud**. Press the board's reset button if you missed startup messages.
6. Look for `MQTT connected`, then `Queued id=...` and matching `PUBACK id=...`. These acknowledgments confirm broker receipt. Check the API separately for stored readings.

If MQTT stays disconnected, check Wi-Fi, the host address, the username and password, and whether the LAN allows the ESP32 to reach TCP port 1885 on the computer.

### 8. Confirm real data before opening the app

In Terminal 2, optionally watch the broker's local listener.

```bash
mosquitto_sub -h 127.0.0.1 -p 1884 -q 1 -t 'irrigation/#' -v
```

The board publishes through port 1885. The local subscriber sees the same topics through port 1884. Every five seconds expect availability, two soil readings, temperature and humidity. If only soil readings appear, check the DHT22 wiring and sensor type. The sketch skips invalid DHT readings.

Press Ctrl+C to stop the subscriber. Refresh [latest readings](http://127.0.0.1:8001/api/latest) and check for `hardware`, `ESP32-HW-01`, and fresh readings. Check [history](http://127.0.0.1:8001/api/history) for saved samples. Use raw ADC values until each probe has been calibrated. The default percentages use demo reference values.

### 9. Open the finished app on Android

Connect the unlocked phone using a USB data cable. Enable USB debugging and accept the authorization prompt. In Terminal 2 run these commands.

```bash
cd mobile
adb devices
```

Expect one phone with status `device`. The development build was already installed on the original test phone. Only for a fresh checkout or new ARM64 phone, install missing dependencies and build and install the APK as needed.

```bash
npm ci
npm run phone:build
npm run phone:install
```

With Fieldview installed, start the finished dashboard.

```bash
npm run phone
```

Keep USB connected. Look for **Connected**, **Hardware**, **Online**, temperature, humidity and two zones. Tap the device row to check broker and database status. **Connected** alone means the app can reach FastAPI. The device status and fresh values confirm the ESP32 is reporting.

If the development launcher appears, enter `http://127.0.0.1:8082`. If the phone cannot fetch readings, open `http://127.0.0.1:8001/api/latest` in its browser while the USB forwards are active. After reconnecting USB, restart `npm run phone` to restore both forwards.

## Daily startup

1. In Terminal 1 from the project root, run `./preview start`.
2. Power on the ESP32. It reconnects using its saved firmware.
3. Connect the Android phone over USB. In Terminal 2 from the project root, run `cd mobile && npm run phone`.
4. Confirm **Hardware**, **Online** and changing readings.

No credential creation, firmware upload or APK installation is needed for ordinary restarts. If the computer gets a new LAN address, update both configuration files, restart the backend and upload the sketch again.

## Shutdown

Stop any MQTT subscriber with Ctrl+C. Stop Metro with Ctrl+C in Terminal 2, then stop the preview with Ctrl+C in Terminal 1. Power off the ESP32 when finished. To remove the USB forwards while the phone is still connected, run these optional commands.

```bash
adb -d reverse --remove tcp:8001
adb -d reverse --remove tcp:8082
```

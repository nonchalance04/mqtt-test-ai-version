# Fieldview mobile

For the finished dashboard on a USB-connected phone, follow [Android development build over USB](#android-development-build-over-usb). Use `npm run phone` for the full app. The practice screen is optional.

<img src="dashboard.png" alt="Fieldview dashboard with readings from the simulator" width="300">

## Run in the browser

Open three terminals in `mqtt-test-preview`. Keep the first two running. The [preview setup guide](../README.md) lists the backend requirements.

1. Start FastAPI, PostgreSQL, and the MQTT broker.

   ```bash
   ./preview start
   ```

2. Publish simulated readings.

   ```bash
   ./preview sim
   ```

3. Open the finished dashboard on your computer using React Native Web. Dependencies are already installed in this workspace. For a fresh checkout run `npm ci` in `mobile` first.

   ```bash
   cd mobile
   npm run web
   ```

You should see **Connected**, air temperature, humidity, and two soil moisture cards. For the optional code-along, stop Expo with Ctrl+C and run `npm run learn`.

## Code along

### 1. Follow one value

Open [Practice.js](Practice.js) and change **My garden** to your own title. Save it and check the screen. Look at [the latest snapshot](http://127.0.0.1:8001/api/latest) and find the entry with `"sensor_type": "temperature"`.

[useSensors.js](useSensors.js) opens the WebSocket at `/ws` once when the screen mounts. Each message contains the same snapshot structure as `/api/latest`. Calling `setSnapshot` makes React render the screen with the new readings. Until the first message arrives, `snapshot?.latest ?? []` gives you an empty array.

### 2. Add relative humidity

Under the line that defines `temperature`, find the humidity reading.

```js
const humidity = readings.find(item => item.sensor_type === 'humidity');
```

Inside the existing `<View>`, under the temperature, add this element.

```jsx
<Text>Humidity: {humidity?.value ?? '—'}%</Text>
```

Save and compare both values with the simulator. The `??` operator preserves a real zero.

### 3. Show one row per zone

After the humidity element, paste this expression inside the same `<View>`.

```jsx
{snapshot?.zones.map(zone => {
  const soil = readings.find(item =>
    item.sensor_type === 'soil_moisture' && item.zone_id === zone
  );

  return (
    <Text key={zone}>
      Zone {zone} · {soil?.value ?? '—'} ADC
    </Text>
  );
})}
```

The two probes share a sensor type. The zone ID picks the right probe, and the React `key` keeps each row associated with its zone.

### 4. Make a reusable card

Write this component below the closing brace of `Practice`.

```jsx
function SoilCard({ zone, reading }) {
  const percent = reading?.calibration?.value;

  return (
    <View style={{ backgroundColor: '#e3f3e9', padding: 16, borderRadius: 16 }}>
      <Text style={{ fontWeight: 'bold' }}>Zone {zone}</Text>
      <Text>{reading?.value ?? '—'} ADC</Text>
      <Text>
        {!reading ? 'Waiting for data' : percent == null
          ? 'Uncalibrated' : percent + '% relative moisture (demo)'}
      </Text>
    </View>
  );
}
```

Inside the `map` callback, replace the whole `return (...);` for the text row with this line.

```jsx
return <SoilCard key={zone} zone={zone} reading={soil} />;
```

Check both cards against the API. Raw ADC and calibrated percentages are different measurements. The backend supplies the demo calibration.

### 5. Try a live change

In the simulator type `pause`, then `step`. You should see a single new batch. Type `resume` for continuous updates. In the finished dashboard, pausing for over 30 seconds with the default settings marks the readings stale even while the stream stays connected. Tap the info icon for the calibration explanation or the device row to inspect the broker and database.

## Android development build over USB

Fieldview installs as its own app with Expo's development client. It loads the JavaScript you edit from Metro on your computer. The USB commands target one connected Android phone and the preview's default ports.

### First installation

Use the Android SDK, JDK 17, and ADB on your computer. Enable USB debugging on the phone, connect with a USB data cable, unlock it, and accept the debugging prompt. Run these commands in `mobile`.

```bash
adb devices
npm run phone:build
npm run phone:install
```

Look for the status `device` in the ADB output. On a fresh checkout, run `npm ci` first. The build command generates the native Android project and compiles an ARM64 debug APK. The install command uses `adb -d install -r` so it can also update an existing development build signed with the same key. Only repeat the build and installation after native dependency or native configuration changes.

### Daily coding

1. From the preview directory, keep `./preview start` and `./preview sim` running in separate terminals.
2. In a third terminal, go to `mobile` and run **`npm run phone`** to open the finished dashboard. For the code-along, run **`npm run phone:learn`** instead. Stop the previous Expo session with Ctrl+C before switching.
3. Keep the USB cable connected. Save [App.js](App.js) for the dashboard or [Practice.js](Practice.js) for the exercise. Fast Refresh shows your edits on the phone without rebuilding the APK.

Both commands forward FastAPI (8001) and Metro (8082) over USB and launch Fieldview. If you see the development launcher, enter `http://127.0.0.1:8082` as the server URL. If you unplug the phone, reconnect and restart the command. Check the backend from the phone browser at `http://127.0.0.1:8001/api/latest`. With the USB forwards active, the app connects to `ws://127.0.0.1:8001/ws`.

To stop, press Ctrl+C in Metro, enter `quit` in the simulator, then press Ctrl+C in the preview server terminal. To remove the forwards while connected, run `adb -d reverse --remove tcp:8001` and `adb -d reverse --remove tcp:8082`.

### Other targets

- **Android emulator** — Launch an Android Studio emulator and run `npm run android`. The default WebSocket address is `ws://10.0.2.2:8001/ws`.
- **iOS simulator** — On a Mac running the backend, use `npm run ios`. The default is `ws://127.0.0.1:8001/ws`.
- **Browser** — Use `npm run web` for the finished screen or `npm run learn` for practice.

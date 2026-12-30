// Run with a clean profile and the matching ports. See README.
const { chromium } = require("playwright");
const { execFileSync, spawn } = require("node:child_process");
const assert = require("node:assert/strict");
const addr = "http://127.0.0.1:" + (process.env.HTTP_PORT || 8001);
const port = process.env.MQTT_PORT || "1884";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const api = async (path) => (await fetch(addr + "/api/" + path)).json();
const pub = (topic, value, retain = false) =>
  execFileSync("mosquitto_pub", [
    "-h",
    "127.0.0.1",
    "-p",
    port,
    "-q",
    "1",
    "-t",
    "irrigation/" + topic,
    "-m",
    String(value),
    ...(retain ? ["-r"] : []),
  ]);
const control = (name) => execFileSync("./preview", [name]);
async function eventually(condition, ms = 15000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try {
      if (await condition()) return;
    } catch {}
    await sleep(250);
  }
  throw Error("Timeout " + condition);
}
let browser, sim;
(async () => {
  browser = await chromium.launch({
    executablePath: process.env.BROWSER_BIN,
    headless: true,
    args: ["--disable-dev-shm-usage"],
  });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 940 },
  });
  const errors = [];
  page.on("pageerror", (e) => {
    console.error(e);
    errors.push(String(e));
  });
  page.on("console", (m) => {
    if (m.type() === "error") console.log("browser:", m.text());
  });
  await page.route("**/*", (route) => {
    if (!route.request().url().startsWith(addr)) {
      errors.push("external request");
      return route.abort();
    }
    return route.continue();
  });
  await eventually(async () => (await api("status")).broker);
  await page.goto(addr + "/docs");
  await page.waitForSelector(".opblock");
  await page.goto(addr + "/dashboard");
  const contains = async (id, sub) =>
    (await page.locator("#" + id).innerText()).includes(sub);
  await eventually(() => contains("health", "WebSocket online"));
  assert.equal((await api("history")).length, 0);
  assert(await contains("cards", "— ADC"));
  assert.equal(errors.length, 0);
  console.log("PASS empty dashboard");
  const topic = "zone1/soil-moisture";
  [
    topic,
    "zone2/soil-moisture",
    "environment/temperature",
    "environment/humidity",
  ].forEach((t, i) => pub(t, [2500, 2800, 31.5, 78.4][i]));
  await eventually(async () => (await page.locator("#rows tr").count()) === 4);
  for (const n of [2500, 2800, 31.5, 78.4])
    assert(await contains("cards", String(n)));
  assert.equal((await api("latest")).latest.length, 4);
  console.log("PASS four live legacy readings");
  sim = spawn("./preview", ["sim", "--paused"], {
    stdio: ["pipe", "inherit", "inherit"],
  });
  const command = (name) => sim.stdin.write(name + "\n");
  await eventually(() => contains("health", "Device online"));
  command("step");
  await eventually(async () => (await api("history")).length === 8);
  command("step");
  await eventually(async () => (await api("history")).length === 12);
  const before = await api("history");
  for (const c of [
    "duplicate",
    "delayed",
    "invalid",
    "historical",
    "downgrade",
  ])
    command(c);
  await sleep(1200);
  const stable = (rows) => rows.map((r) => [r.id, r.value, r.received_at]);
  assert.deepEqual(stable(await api("history")), stable(before));
  command("restart");
  await eventually(async () => (await api("history")).length === 16);
  command("older");
  await sleep(1000);
  const latest = await api("history");
  assert.equal(latest.length, 16);
  assert.equal(latest[0].boot_counter, 2);
  assert.equal(latest[0].sequence_number, 1);
  command("quit");
  await eventually(() => contains("health", "Device offline"));
  console.log("PASS simulator ordering and heartbeat");
  await page.selectOption("#zone", "1");
  await eventually(() =>
    page.evaluate(
      () =>
        Chart.getChart("chart").data.datasets[0].data.length === 4 &&
        Chart.getChart("chart").data.datasets.length === 1,
    ),
  );
  await page.selectOption("#metric", "humidity");
  await page.selectOption("#period", "15");
  await eventually(() => contains("legend", "Humidity"));
  assert(await page.isDisabled("#zone"));
  await page.selectOption("#metric", "soil_moisture");
  await page.selectOption("#zone", "");
  await eventually(() => contains("legend", "Zone 2"));
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 940 });
    await sleep(400);
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page.screenshot({
      path: "/tmp/preview-" + width + ".png",
      fullPage: true,
    });
  }
  console.log("PASS chart filters, desktop and mobile");
  pub(topic, "1234", true);
  control("restart-api");
  await eventually(() => contains("health", "WebSocket offline"));
  await eventually(() => contains("health", "WebSocket online"), 30000);
  await eventually(async () => (await api("status")).counts.retained >= 1);
  commandSafePublish();
  await sleep(1000);
  assert.deepEqual(stable(await api("history")), stable(latest));
  control("restart-broker");
  await eventually(async () => (await api("status")).broker);
  await sleep(4000);
  const r = latest.find((r) => r.zone_id === 1);
  pub(
    topic,
    JSON.stringify({
      device_id: r.device_id,
      sensor_id: r.sensor_id,
      boot_counter: 2,
      sequence_number: 2,
      value: 2333,
    }),
  );
  await eventually(() => contains("cards", "2333"));
  assert.equal((await api("history")).length, 17);
  console.log("PASS retained replay, restart, reconnect, one new reading");
  await eventually(() => contains("cards", "STALE"), 35000);
  await eventually(() => contains("cards", "NO RECENT DATA"), 35000);
  assert.deepEqual(errors, []);
  console.log("PASS stopped-publisher freshness and no JS errors");
  function commandSafePublish() {
    pub(topic, 2222);
    pub(
      topic,
      JSON.stringify({
        device_id: "ESP32-01",
        sensor_id: "SOIL-01",
        boot_counter: 1,
        sequence_number: 9999,
        value: 100,
      }),
    );
  }
})()
  .catch((e) => {
    console.error(e);
    process.exitCode = 1;
  })
  .finally(async () => {
    if (sim && !sim.exitCode) sim.kill();
    await browser?.close();
  });

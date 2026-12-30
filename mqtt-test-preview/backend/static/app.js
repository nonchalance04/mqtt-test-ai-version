"use strict";
const $ = (id) => document.getElementById(id);
const formatter = (options) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Manila", ...options });
const clock = formatter({
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});
const date = formatter({ month: "short", day: "numeric" });
const time = (stamp) => (stamp ? clock.format(new Date(stamp)) : "—");
const full = (stamp) =>
  stamp ? date.format(new Date(stamp)) + " " + time(stamp) : "Unknown";
const labels = {
  temperature: "Temperature",
  humidity: "Humidity",
  soil_moisture: "Soil moisture",
};
const colors = ["#14775f", "#426eaa"];
const chart = new Chart($("chart"), {
  type: "line",
  data: { datasets: [] },
  options: {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    normalized: false,
    interaction: { mode: "nearest", intersect: false },
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { title: (items) => full(items[0].parsed.x) } },
    },
    scales: {
      x: {
        type: "linear",
        ticks: { maxTicksLimit: 7, callback: (x) => time(x) },
        grid: { display: false },
      },
      y: {
        grace: "10%",
        ticks: { maxTicksLimit: 6 },
        grid: { color: "#e9efeb" },
      },
    },
  },
});
let zones = [],
  state,
  socket,
  retry = 500,
  generation = 0,
  previous = "",
  historyError = "",
  backend = false;
let lastFrame = 0,
  lastLoad = 0,
  loading = false;

function icon(air) {
  const path = air
    ? "M3 8h12a3 3 0 1 0-3-3M2 12h17a3 3 0 1 0-3-3M4 16h9a3 3 0 1 1-3 3"
    : "M12 2C10 6 5 11 5 15a7 7 0 0 0 14 0c0-4-5-9-7-13ZM9 15q0 3 3 3";
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="${path}"/></svg>`;
}
function ages(r) {
  return ["Received", "Measured"]
    .map((label, i) => {
      const age = i ? r?.measurement : r?.reception,
        status = age?.status || "UNKNOWN";
      const stamp = i ? r?.measured_at : r?.received_at;
      const value = i && r?.clock === "suspect" ? "Suspect clock" : time(stamp);
      return `<div class="line" title="${full(stamp)} · ${age?.age ?? "Unknown"} seconds"><span>${label} ${value}</span><span class="badge ${status}">${status.replaceAll("_", " ")}</span></div>`;
    })
    .join("");
}
function cards() {
  const rows = state.latest;
  $("cards").innerHTML =
    zones
      .map((z) => {
        const r = rows.find((r) => r.zone_id === z),
          pct = r?.calibration?.value;
        return `<article><h3>${icon(false)}Zone ${z}</h3><div class="raw">${r?.value ?? "—"} <small>ADC</small></div>
    <div class="line">Demo relative moisture<strong>${pct != null ? pct + "%" : r ? "Uncalibrated" : "—"}</strong></div>
    <div class="bar"><div style="width:${pct ?? 0}%"></div></div><div class="ages">${ages(r)}</div></article>`;
      })
      .join("") +
    "<article><h3>" +
    icon(true) +
    "Shared air</h3>" +
    ["temperature", "humidity"]
      .map((k) => {
        const r = rows.find((r) => r.sensor_type === k);
        return `<div class="air"><div class="line">${labels[k]}<b>${r?.value ?? "—"} <small>${k === "humidity" ? "%" : "°C"}</small></b></div>${ages(r)}</div>`;
      })
      .join("") +
    "</article>";
}
function health() {
  const s = state?.status,
    ws = socket?.readyState === 1 && !!lastFrame;
  $("health").innerHTML = Object.entries({
    Backend: backend,
    Database: backend && s?.database,
    Broker: backend && s?.broker,
    WebSocket: ws,
    Device: backend && s?.device,
  })
    .map(
      ([name, ok]) =>
        `<span class="dot ${ok ? "ok" : ""}">${name} ${ok ? "online" : !backend && !["Backend", "WebSocket"].includes(name) ? "unknown" : "offline"}</span>`,
    )
    .join("");
  $("warning").textContent = [
    !ws ? "Live feed disconnected. Retrying… Ages may be outdated." : "",
    backend && s && !s.database
      ? "Database offline. Displaying cached readings."
      : "",
    backend && s && !s.broker ? "MQTT disconnected. Reconnecting…" : "",
    s?.counts.dropped ? "Queue full · dropped " + s.counts.dropped : "",
    s?.counts.errors ? "Storage errors · " + s.counts.errors : "",
    historyError,
  ]
    .filter(Boolean)
    .join(" ");
}
function render(data) {
  // Ignore an older REST fallback completing after a newer snapshot.
  if (state && Date.parse(data.now) < Date.parse(state.now)) return;
  backend = true;
  state = data;
  if (!zones.length) {
    zones = data.zones;
    $("zone").replaceChildren(
      new Option("Both zones", ""),
      ...zones.map((z) => new Option("Zone " + z, z)),
    );
  }
  $("source").textContent =
    (data.status.source === "simulator"
      ? "Simulator profile"
      : "Physical hardware profile") +
    " · " +
    data.status.device_id +
    " · MQTT";
  $("time").textContent = full(data.now);
  cards();
  health();
  const key = data.latest
    .map((r) => r.id)
    .sort()
    .join(",");
  if (
    !loading &&
    (previous !== key || Date.now() - lastLoad > 15000 || historyError)
  )
    loadHistory();
}
async function get(url) {
  const response = await fetch(url, {
    signal: AbortSignal.timeout(4500),
    cache: "no-store",
  });
  if (!response.ok) throw Error(response.status);
  return response.json();
}
async function loadHistory() {
  const version = ++generation;
  loading = true;
  const key = state.latest
    .map((r) => r.id)
    .sort()
    .join(",");
  const kind = $("metric").value,
    soil = kind === "soil_moisture",
    range = Number($("period").value);
  $("zone").disabled = !soil;
  const zone = soil ? Number($("zone").value) : 0;
  const params = new URLSearchParams({ kind, limit: 500 });
  if (zone) params.set("zone", zone);
  if (range)
    params.set(
      "start",
      new Date(Date.parse(state.now) - range * 60000).toISOString(),
    );
  try {
    const [rows, recent] = await Promise.all([
      get("/api/history?" + params),
      get("/api/history?limit=12"),
    ]);
    if (version !== generation) return;
    const groups = soil ? zones.filter((z) => !zone || zone === z) : [null];
    chart.data.datasets = groups.map((z) => {
      const color = colors[Math.max(0, zones.indexOf(z))];
      const data = rows
        .filter((r) => r.zone_id === z)
        .reverse()
        .map((r) => ({ x: Date.parse(r.received_at), y: r.value }));
      return {
        label: z ? "Zone " + z : labels[kind],
        data,
        borderColor: color,
        backgroundColor: color,
        pointRadius: data.length > 70 ? 1 : 3,
        pointHoverRadius: 5,
        borderWidth: 2,
      };
    });
    $("legend").innerHTML = chart.data.datasets
      .map(
        (d) =>
          `<span class="dot" style="--dot:${d.borderColor}">${d.label}</span>`,
      )
      .join("");
    $("empty").hidden = !!rows.length;
    $("empty").textContent = "No readings in this range";
    $("chart").style.visibility = rows.length ? "visible" : "hidden";
    const xs = rows.map((r) => Date.parse(r.received_at));
    const axis = chart.options.scales.x;
    if (rows.length) {
      axis.min = Math.min(...xs) - 1000;
      axis.max = Math.max(...xs) + 1000;
      chart.update();
    }
    $("rows").replaceChildren();
    for (const r of recent) {
      const tr = $("rows").insertRow();
      for (const text of [
        full(r.received_at),
        r.zone_id ? "Zone " + r.zone_id : labels[r.sensor_type],
        r.value + " " + r.unit,
        full(r.measured_at) + (r.clock === "suspect" ? " ⚠" : ""),
        [r.device_id, r.sensor_id].filter(Boolean).join(" / ") || "Anonymous",
        r.boot_counter == null
          ? "—"
          : r.boot_counter + " / " + r.sequence_number,
      ]) {
        tr.insertCell().textContent = text;
      }
    }
    if (!recent.length)
      $("rows").insertRow().insertCell().textContent = "Waiting for readings";
    previous = key;
    lastLoad = Date.now();
    historyError = "";
  } catch {
    if (version === generation) historyError = "History unavailable. Retrying…";
  } finally {
    if (version === generation) {
      loading = false;
      health();
    }
  }
}
for (const id of ["metric", "period", "zone"])
  $(id).onchange = () => {
    if (state) loadHistory();
  };
function connect() {
  const current = (socket = new WebSocket(
    (location.protocol === "https:" ? "wss://" : "ws://") +
      location.host +
      "/ws",
  ));
  current.onmessage = (e) => {
    if (socket !== current) return;
    lastFrame = Date.now();
    retry = 500;
    render(JSON.parse(e.data));
  };
  current.onclose = () => {
    if (socket !== current) return;
    lastFrame = 0;
    health();
    setTimeout(connect, retry);
    retry = Math.min(8000, retry * 2);
  };
}
async function fallback() {
  if (lastFrame) return;
  try {
    const data = await get("/api/latest");
    if (!lastFrame) render(data);
  } catch {
    if (!lastFrame) {
      backend = false;
      health();
    }
  }
}
connect();
fallback();
setInterval(() => {
  if (lastFrame && Date.now() - lastFrame > 6000) {
    lastFrame = 0;
    socket.close();
    health();
  }
  fallback();
}, 3000);

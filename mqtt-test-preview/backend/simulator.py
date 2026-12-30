"""Interactive MQTT publisher. Each command targets soil probe 1 unless stated."""

import argparse
import fcntl
import json
import os
import random
import select
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import paho.mqtt.client as mqtt
from app.core import config

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--interval", type=float, default=5)
parser.add_argument("--mode", choices=("legacy", "structured"), default="structured")
parser.add_argument("--seed", type=int, default=42)
parser.add_argument("--paused", action="store_true")
args = parser.parse_args()
if not 0.25 <= args.interval <= 86400:
    parser.error("Use an interval from 0.25 to 86400 seconds")

state = Path(os.environ["PREVIEW_DIR"])
lock = (state / "sim.lock").open("w")
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
port = int((state / "active").read_text())
boot_file = state / "boot"
rng = random.Random(args.seed)
topics = [f"irrigation/zone{z}/soil-moisture" for z in config.ZONES] + [
    "irrigation/environment/temperature",
    "irrigation/environment/humidity",
]
sensors = ["SOIL-01", "SOIL-02", "DHT-01", "DHT-01"]
availability = f"irrigation/devices/{config.DEVICE}/availability"
client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    "preview-sim-" + uuid4().hex,
    protocol=mqtt.MQTTv311,
)
client.will_set(availability, "offline", 1, False)
client.connect("127.0.0.1", port, 60)
client.loop_start()
paused = args.paused
next_batch = next_ping = 0
last = {}


def reboot():
    global boot, sequence
    boot = int(boot_file.read_text() if boot_file.exists() else 0) + 1
    tmp = boot_file.with_suffix(".tmp")
    tmp.write_text(str(boot))
    tmp.replace(boot_file)
    sequence = [0] * 4
    last.clear()
    print("Boot", boot, flush=True)


def packet(i, value, b, seq):
    return dict(
        value=value,
        device_id=config.DEVICE,
        sensor_id=sensors[i],
        message_id=f"{config.DEVICE}-{i}-{b}-{seq}",
        boot_counter=b,
        sequence_number=seq,
        measured_at=datetime.now(UTC).isoformat(),
    )


def send(topic, data, retain=False):
    payload = json.dumps(data) if isinstance(data, dict) else str(data)
    client.publish(topic, payload, qos=1, retain=retain)
    print(topic, payload, flush=True)


def batch():
    values = [
        rng.randint(1800, 2900),
        rng.randint(2100, 3100),
        round(rng.uniform(27, 33), 1),
        round(rng.uniform(65, 90), 1),
    ]
    for i, value in enumerate(values):
        sequence[i] += 1
        last[i] = (
            value if args.mode == "legacy" else packet(i, value, boot, sequence[i])
        )
        send(topics[i], last[i])


help_text = (
    "pause | resume | step | restart | duplicate | delayed | older | downgrade | "
    "invalid | historical | retained | clear | quit"
)
reboot()
print(help_text, flush=True)
try:
    interactive = True
    while (state / "active").exists():
        if client.is_connected():
            now = time.monotonic()
            if now >= next_ping:
                client.publish(availability, "online", 1)
                next_ping = now + 4
            if not paused and now >= next_batch:
                batch()
                next_batch = now + args.interval
        if not select.select([sys.stdin] if interactive else [], [], [], 0.1)[0]:
            continue
        line = sys.stdin.readline()
        if not line:
            interactive = False
            continue
        command = line.strip()
        topic = topics[0]
        if command == "quit":
            break
        elif command == "pause":
            paused = True
        elif command == "resume":
            paused = False
            next_batch = 0
        elif not client.is_connected():
            print("Broker disconnected")
        elif command == "restart":
            reboot()
            batch()
        elif command == "step":
            batch()
        elif command == "duplicate" and 0 in last:
            send(topic, last[0])
        elif command in ("delayed", "older"):
            sample = packet(
                0,
                1111,
                boot - 1 if command == "older" else boot,
                9999 if command == "older" else max(0, sequence[0] - 1),
            )
            sample["measured_at"] = (
                datetime.now(UTC) - timedelta(minutes=2)
            ).isoformat()
            sample["message_id"] += "-delayed"
            send(topic, sample)
        elif command == "downgrade":
            send(topic, 2222)
        elif command == "invalid":
            send(topic, 4096)
        elif command == "historical":
            send(topic.replace("irrigation/", "irrigation/history/"), 1234)
        elif command in ("retained", "clear"):
            # Deliberately invalid live sample: v3.1.1 clears RETAIN on initial delivery.
            send(topic, "4096" if command == "retained" else "", True)
        else:
            print(help_text)
except KeyboardInterrupt:
    pass
finally:
    if client.is_connected():
        client.publish(availability, "offline", 1).wait_for_publish(2)
    client.disconnect()
    client.loop_stop()

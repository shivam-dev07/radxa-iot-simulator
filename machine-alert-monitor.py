#!/usr/bin/env python3
"""
Machine threshold monitor — MQTT subscriber + predictive alerting.
Polled via cron; outputs alert messages to stdout for delivery.

Threshold config: machine-thresholds.yaml
State tracking:  /tmp/machine-monitor-state.json (prev readings + sent alerts)
"""

import paho.mqtt.client as mqtt
import json
import os
import sys
import time
import yaml

CONFIG_PATH = os.path.expanduser("~/machine-thresholds.yaml")
STATE_PATH = "/tmp/machine-monitor-state.json"
BROKER = "localhost"
TIMEOUT = 12  # seconds to wait for all machine readings

# Load thresholds
with open(CONFIG_PATH) as f:
    config = yaml.safe_load(f)

machine_thresholds = config["machines"]

# ── State persistence ──────────────────────────────────────────────

def load_state():
    try:
        with open(STATE_PATH) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"previous": {}, "sent_alerts": {}}

def save_state(state):
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, indent=2)

# ── MQTT collector ─────────────────────────────────────────────────

readings = {}

def on_message(client, userdata, msg):
    topic = msg.topic  # machine/<id>/telemetry
    parts = topic.split("/")
    if len(parts) < 2:
        return
    mid = parts[1]
    try:
        readings[mid] = json.loads(msg.payload)
    except json.JSONDecodeError:
        pass

def collect_readings(timeout=TIMEOUT):
    global readings
    readings = {}
    client = mqtt.Client(client_id="machine-monitor")
    client.on_message = on_message
    client.connect(BROKER, 1883, 60)
    client.subscribe("machine/+/telemetry")
    client.loop_start()

    deadline = time.time() + timeout
    expected = set(machine_thresholds.keys())
    while time.time() < deadline:
        if expected.issubset(set(readings.keys())):
            break
        time.sleep(0.3)

    client.loop_stop()
    client.disconnect()
    return readings

# ── Threshold check helpers ────────────────────────────────────────

def check_value(value, param_thresholds):
    """
    Returns (alert_level, alert_dir) or (None, None).
    alert_level: "WARNING" or "CRITICAL"
    alert_dir: "high" or "low"
    """
    mode = param_thresholds.get("mode", "high")  # default high=bad for temp/vib/power

    if mode == "both":
        # Check high side
        if "crit_high" in param_thresholds and value >= param_thresholds["crit_high"]:
            return "CRITICAL", "high"
        if "warn_high" in param_thresholds and value >= param_thresholds["warn_high"]:
            return "WARNING", "high"
        # Check low side
        if "crit_low" in param_thresholds and value <= param_thresholds["crit_low"]:
            return "CRITICAL", "low"
        if "warn_low" in param_thresholds and value <= param_thresholds["warn_low"]:
            return "WARNING", "low"
    elif mode == "low":
        # Low value is bad (e.g. coolant/pump pressure loss)
        if "crit" in param_thresholds and value <= param_thresholds["crit"]:
            return "CRITICAL", "low"
        if "warn" in param_thresholds and value <= param_thresholds["warn"]:
            return "WARNING", "low"
    else:
        # High value is bad (default: temp, vibration, power)
        if "crit" in param_thresholds and value >= param_thresholds["crit"]:
            return "CRITICAL", "high"
        if "warn" in param_thresholds and value >= param_thresholds["warn"]:
            return "WARNING", "high"

    return None, None


def get_threshold_text(param_thresholds, alert_level, alert_dir):
    """Return the numeric threshold value for display."""
    if alert_dir == "low":
        if alert_level == "CRITICAL":
            return param_thresholds.get("crit_low", param_thresholds.get("crit"))
        return param_thresholds.get("warn_low", param_thresholds.get("warn"))
    else:
        if alert_level == "CRITICAL":
            return param_thresholds.get("crit_high", param_thresholds.get("crit"))
        return param_thresholds.get("warn_high", param_thresholds.get("warn"))


def format_number(val):
    """Format a number nicely, avoiding trailing zeros."""
    if val == int(val):
        return str(int(val))
    return str(val)


# ── Alert engine ───────────────────────────────────────────────────

def check_thresholds(readings, state):
    alerts = []
    prev = state.get("previous", {})
    sent = state.get("sent_alerts", {})

    for mid, data in sorted(readings.items()):
        if mid not in machine_thresholds:
            continue
        cfg = machine_thresholds[mid]
        thresholds = cfg["thresholds"]
        name = cfg["name"]
        status = data.get("status", "unknown")

        for param in ["temperature", "vibration", "pressure", "power"]:
            if param not in data:
                continue
            value = data[param]
            t = thresholds.get(param)
            if t is None:
                continue

            alert_level, alert_dir = check_value(value, t)
            if alert_level is None:
                continue

            unit = t.get("unit", "")
            setpoint = t.get("setpoint")
            consequence = t.get("consequence", "")
            threshold_val = get_threshold_text(t, alert_level, alert_dir)

            # Alert dedup key
            alert_key = f"{mid}/{param}"
            last_sent = sent.get(alert_key, {})

            # ── Rate-of-change from previous reading ─────────────
            prev_val = prev.get(mid, {}).get(param)
            rate = None
            time_to_action = None
            if prev_val is not None and abs(value - prev_val) >= 0.01:
                rate = value - prev_val
                # Estimate time to critical (minutes, assuming ~1min poll interval)
                if alert_level == "WARNING":
                    if alert_dir == "high":
                        remaining = t.get("crit", 9999) - value
                        if rate > 0 and remaining > 0:
                            time_to_action = remaining / rate
                    else:
                        remaining = value - t.get("crit", t.get("crit_low", 0))
                        if rate < 0 and remaining > 0:
                            time_to_action = remaining / abs(rate)

            # ── Should we send this alert? ───────────────────────
            should_send = True
            if last_sent:
                last_level = last_sent.get("level")
                last_val = last_sent.get("value", 0)
                # Don't re-alert for same level unless value changed meaningfully
                if last_level == alert_level:
                    change = abs(value - last_val)
                    significant = change > 0.15 * max(abs(last_val), 0.1)
                    if not significant:
                        should_send = False

            # ── Build alert message ──────────────────────────────
            direction_arrow = "↑" if (alert_dir == "high" and (rate or 0) >= 0) else (
                "↓" if (alert_dir == "low" and (rate or 0) <= 0) else "→"
            )
            severity_icon = "🔴" if alert_level == "CRITICAL" else "🟡"

            lines = []
            lines.append(f"⚠️  *{name} — {param.upper()} {alert_level}*")
            lines.append("")
            lines.append(f"  Current:  **{format_number(value)}{unit}** {direction_arrow}")
            lines.append(f"  Status:   {status}")
            lines.append(f"  Threshold: {alert_dir} {format_number(threshold_val)}{unit}")
            if setpoint:
                lines.append(f"  Setpoint:  {format_number(setpoint)}{unit}")

            if rate is not None:
                trend = f"{rate:+.2f}{unit}/cycle"
                lines.append(f"  Trend:    {trend}")
            if time_to_action is not None and time_to_action > 0:
                est_cycles = int(time_to_action)
                lines.append(f"  ETA crit: ~{est_cycles} min at current rate")
            elif alert_level == "CRITICAL":
                lines.append(f"  ETA crit: **NOW** — immediate action required")
            elif alert_level == "WARNING" and (rate is None or abs(rate) < 0.01):
                lines.append(f"  ETA crit: stable at this level — schedule inspection")
            elif alert_level == "WARNING":
                if (alert_dir == "high" and (rate or 0) < 0) or (alert_dir == "low" and (rate or 0) > 0):
                    lines.append(f"  ETA crit: improving, no escalation expected")

            lines.append("")
            lines.append(f"  🔮 *Prediction & consequence:*")
            lines.append(f"  {consequence}")

            # Format consequence with actual values
            fmt_args = {
                "warn": format_number(t.get("warn", t.get("warn_high", t.get("warn_low", "N/A")))),
                "crit": format_number(t.get("crit", t.get("crit_high", t.get("crit_low", "N/A")))),
                "value": format_number(value),
                "setpoint": format_number(setpoint) if setpoint else "N/A",
            }
            formatted_consequence = consequence.format(**fmt_args)

            # Only include in output if we should send
            if should_send:
                lines[-1] = f"  {formatted_consequence}"
                alerts.append("\n".join(lines))

                # Update sent state
                sent[alert_key] = {
                    "level": alert_level,
                    "value": value,
                    "time": time.time(),
                }

    return alerts, sent


def main():
    state = load_state()

    readings = collect_readings()
    if not readings:
        print("❌ *Machine Monitor: No telemetry received*")
        print("")
        print("The MQTT broker returned no readings. Check that:")
        print("1. Mosquitto is running on localhost:1883")
        print("2. Machine simulator is publishing to machine/+/telemetry")
        sys.exit(0)

    # Report offline machines
    missed = set(machine_thresholds.keys()) - set(readings.keys())
    for m in sorted(missed):
        cfg = machine_thresholds[m]
        print(f"⚠️  _{cfg['name']}_ — no telemetry received. Machine may be offline.")

    alerts, sent = check_thresholds(readings, state)

    # Update persistent state
    save_state({
        "previous": readings,
        "sent_alerts": sent,
    })

    for alert in alerts:
        print(alert)
        print("")

    # If nothing to report, stay completely silent (no news is good news)


if __name__ == "__main__":
    main()

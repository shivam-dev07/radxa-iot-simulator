#!/usr/bin/env python3
"""
Industrial machine simulator v2 — physics-aware realistic telemetry.

Each machine follows an autonomous operating cycle with smooth transitions,
thermal inertia, and load-dependent behaviour. Data publishes to
machine/<id>/telemetry every N seconds.
"""

import paho.mqtt.client as mqtt
import json
import time
import random
import math
import sys

# ── Machine specifications (realistic industrial parameters) ──────────────
MACHINES = {
    "cnc-mill-01": {
        "name": "CNC Mill #1",
        "type": "cnc",
        "max_power_kw": 30,
        "max_rpm": 12000,
        "no_load_rpm": 200,
        "coolant_pressure_bar": 6.0,
        "ambient_temp": 28.0,
        "operating_temp_min": 40.0,
        "operating_temp_max": 55.0,
        "overheat_temp": 75.0,
        "vibration_base": 0.35,       # mm/s RMS
        "vibration_max": 1.5,
        "thermal_time_constant": 120,  # seconds to reach 63% of target
    },
    "cnc-mill-02": {
        "name": "CNC Mill #2",
        "type": "cnc",
        "max_power_kw": 22,
        "max_rpm": 10000,
        "no_load_rpm": 150,
        "coolant_pressure_bar": 5.5,
        "ambient_temp": 28.0,
        "operating_temp_min": 42.0,
        "operating_temp_max": 58.0,
        "overheat_temp": 78.0,
        "vibration_base": 0.50,
        "vibration_max": 2.0,
        "thermal_time_constant": 130,
    },
    "injection-molder-01": {
        "name": "Injection Molder #1",
        "type": "molder",
        "max_power_kw": 45,
        "max_rpm": 150,              # screw RPM
        "no_load_rpm": 0,
        "injection_pressure_bar": 150,
        "ambient_temp": 28.0,
        "operating_temp_min": 180.0, # barrel temp
        "operating_temp_max": 230.0,
        "overheat_temp": 260.0,
        "vibration_base": 0.7,
        "vibration_max": 3.0,
        "thermal_time_constant": 300, # barrel heats slowly
    },
    "compressor-01": {
        "name": "Air Compressor #1",
        "type": "compressor",
        "max_power_kw": 37,
        "max_rpm": 1475,             # near-fixed (mains frequency)
        "no_load_rpm": 1475,
        "discharge_pressure_bar": 8.0,
        "ambient_temp": 28.0,
        "operating_temp_min": 60.0,  # discharge air temp
        "operating_temp_max": 80.0,
        "overheat_temp": 95.0,
        "vibration_base": 1.1,
        "vibration_max": 3.5,
        "thermal_time_constant": 90,
    },
    "pump-station-01": {
        "name": "Coolant Pump Station",
        "type": "pump",
        "max_power_kw": 15,
        "max_rpm": 2900,
        "no_load_rpm": 500,
        "head_pressure_bar": 4.5,
        "ambient_temp": 28.0,
        "operating_temp_min": 30.0,
        "operating_temp_max": 42.0,
        "overheat_temp": 55.0,
        "vibration_base": 0.8,
        "vibration_max": 2.5,
        "thermal_time_constant": 80,
    },
}

# ── Operating states ──────────────────────────────────────────────────────
STANDBY = "standby"
STARTUP = "startup"     # transitional: machine warming up
RUNNING = "running"
COOLDOWN = "cooldown"   # transitional: cooling after production
ALARM = "alarm"

# ── Per-machine runtime state ─────────────────────────────────────────────
machine_state = {}

def init_machine(mid, cfg):
    """Initialise runtime state for a machine."""
    t = time.time()
    return {
        # Physical state
        "temperature": cfg["ambient_temp"],
        "temperature_target": cfg["ambient_temp"],
        "rpm": 0,
        "rpm_target": 0,
        "load": 0.0,       # 0.0 – 1.0
        "load_target": 0.0,
        "vibration": cfg["vibration_base"],
        "pressure": 0.0,

        # Operational
        "status": STANDBY,
        "power_kw": 0.0,
        "energy_kwh": random.uniform(5000, 80000),
        "cycle_start": t,
        "cycle_duration": random.uniform(90, 300),  # seconds in current state
        "fault_timer": 0,

        # Smoothing
        "temp_rate": 0.0,
    }

# ── Physics models per machine type ───────────────────────────────────────

def physics_cnc(mid, cfg, state, dt):
    """Physics for CNC mills: spindle-driven, coolant pressure."""
    s = state
    # Temperature: spindle heat + friction → coolant carries heat away
    heat_gen = s["load"] * cfg["max_power_kw"] * 0.85  # 85% of power → heat
    temp_rise_rate = heat_gen / (cfg["max_power_kw"] * 2.0)  # normalised
    s["temp_rate"] += (temp_rise_rate - s["temp_rate"]) * min(1, dt / 30)

    # Target temp based on load
    s["temperature_target"] = (
        cfg["ambient_temp"] +
        (cfg["operating_temp_max"] - cfg["ambient_temp"]) * s["load"] * 0.9
    )
    s["temperature_target"] = max(cfg["ambient_temp"], s["temperature_target"])

    # RPM proportional to load, with no-load floor
    s["rpm_target"] = cfg["no_load_rpm"] + (cfg["max_rpm"] - cfg["no_load_rpm"]) * s["load"]

    # Coolant pressure follows load
    s["pressure"] = cfg["coolant_pressure_bar"] * max(0.3, s["load"])

    # Vibration: increases with RPM^1.5 and load
    rpm_ratio = s["rpm"] / cfg["max_rpm"]
    s["vibration"] = cfg["vibration_base"] + rpm_ratio**1.5 * (cfg["vibration_max"] - cfg["vibration_base"])
    s["vibration"] += random.gauss(0, 0.05)


def physics_molder(mid, cfg, state, dt):
    """Injection molder: barrel heaters, screw drive, hydraulic pressure."""
    s = state
    # Barrel temperature: massive thermal inertia
    heat_power = s["load"] * cfg["max_power_kw"] * 0.92  # heaters + friction
    s["temperature_target"] = (
        cfg["operating_temp_min"] +
        (cfg["operating_temp_max"] - cfg["operating_temp_min"]) * s["load"] * 0.85
    )
    if s["load"] < 0.05:
        s["temperature_target"] = cfg["ambient_temp"] + 20  # keep warm in standby

    # Screw RPM: very slow in standby, up to 150 when running
    s["rpm_target"] = cfg["max_rpm"] * s["load"]

    # Injection pressure: proportional to load (screw forward stroke)
    s["pressure"] = cfg["injection_pressure_bar"] * max(0.3, s["load"])

    # Vibration: mostly from screw rotation + clamp
    s["vibration"] = cfg["vibration_base"] + (s["rpm"] / cfg["max_rpm"]) * 1.5
    s["vibration"] += random.gauss(0, 0.1)


def physics_compressor(mid, cfg, state, dt):
    """Screw compressor: near-constant RPM, load/unload cycling."""
    s = state
    # Discharge temperature rises with compression ratio
    s["temperature_target"] = (
        cfg["ambient_temp"] +
        (cfg["operating_temp_max"] - cfg["ambient_temp"]) * s["load"] * 0.95
    )

    # RPM nearly constant (mains-driven), slight slip under load
    s["rpm_target"] = cfg["max_rpm"] * (1 - 0.02 * s["load"])

    # Discharge pressure: regulated to setpoint
    s["pressure"] = cfg["discharge_pressure_bar"] * max(0.4, s["load"])

    # Vibration: mainly from screw elements, increases with load
    s["vibration"] = cfg["vibration_base"] + s["load"] * 1.5
    s["vibration"] += random.gauss(0, 0.08)


def physics_pump(mid, cfg, state, dt):
    """Centrifugal pump: affinity laws (flow ∝ RPM, pressure ∝ RPM², power ∝ RPM³)."""
    s = state
    # Speed ratio
    rpm_ratio = s["rpm"] / cfg["max_rpm"] if s["rpm"] > 0 else 0

    # Temperature: motor heat + fluid friction
    s["temperature_target"] = (
        cfg["ambient_temp"] +
        (cfg["operating_temp_max"] - cfg["ambient_temp"]) * rpm_ratio * 0.9
    )

    # RPM variable (VFD-driven), follows load
    s["rpm_target"] = cfg["no_load_rpm"] + (cfg["max_rpm"] - cfg["no_load_rpm"]) * s["load"]

    # Head pressure ∝ RPM² (affinity law)
    s["pressure"] = cfg["head_pressure_bar"] * rpm_ratio**2
    s["pressure"] = max(0.1, s["pressure"])

    # Vibration: mechanical + cavitation noise
    s["vibration"] = cfg["vibration_base"] + rpm_ratio * 1.2
    s["vibration"] += random.gauss(0, 0.06)


# Dispatch table
PHYSICS = {
    "cnc": physics_cnc,
    "molder": physics_molder,
    "compressor": physics_compressor,
    "pump": physics_pump,
}

# ── Status lifecycle transitions ──────────────────────────────────────────

def choose_next_state(current, cfg):
    """Pick the next state in the machine's operating cycle."""
    r = random.random()
    if current == STANDBY:
        return STARTUP if r < 0.85 else STANDBY
    elif current == STARTUP:
        return RUNNING
    elif current == RUNNING:
        # 70% chance to keep running, 20% cooldown, 10% straight to standby
        if r < 0.70:
            return RUNNING
        elif r < 0.90:
            return COOLDOWN
        else:
            return STANDBY
    elif current == COOLDOWN:
        return STANDBY
    elif current == ALARM:
        # Recover from alarm back to running
        return RUNNING if r < 0.85 else ALARM
    return STANDBY


def update_machine_state(mid, cfg, state, dt):
    """Advance one tick of machine physics and lifecycle."""
    s = state
    now = time.time()

    # ── Cycle timer ──────────────────────────────────────────────────
    elapsed = now - s["cycle_start"]
    if elapsed >= s["cycle_duration"]:
        # Transition to next state
        next_state = choose_next_state(s["status"], cfg)
        s["status"] = next_state
        s["cycle_start"] = now
        s["cycle_duration"] = {
            STANDBY:    random.uniform(20, 60),
            STARTUP:    random.uniform(15, 30),
            RUNNING:    random.uniform(120, 300),
            COOLDOWN:   random.uniform(20, 45),
            ALARM:      random.uniform(10, 30),
        }.get(next_state, 30)

    # ── Fault injection (1% per tick) ────────────────────────────────
    if s["status"] != ALARM and random.random() < 0.008:
        s["status"] = ALARM
        s["cycle_start"] = now
        s["cycle_duration"] = random.uniform(10, 25)

    # ── Set load target based on state ───────────────────────────────
    if s["status"] == STANDBY:
        s["load_target"] = random.uniform(0.0, 0.10)
    elif s["status"] == STARTUP:
        # Ramp up over the startup cycle
        progress = min(1.0, elapsed / s["cycle_duration"])
        s["load_target"] = 0.1 + 0.8 * progress * random.uniform(0.9, 1.1)
    elif s["status"] == RUNNING:
        s["load_target"] = random.uniform(0.65, 0.95)
    elif s["status"] == COOLDOWN:
        progress = min(1.0, elapsed / s["cycle_duration"])
        s["load_target"] = 0.8 * (1 - progress)
    elif s["status"] == ALARM:
        s["load_target"] = random.uniform(0.1, 0.4)  # reduced operation or idle

    # Clamp load
    s["load_target"] = max(0.0, min(1.0, s["load_target"]))

    # ── Smooth load changes (first-order lag) ────────────────────────
    tau_load = 15  # seconds time constant for load change
    alpha = min(1.0, dt / tau_load)
    s["load"] += (s["load_target"] - s["load"]) * alpha

    # ── Run machine-type physics ─────────────────────────────────────
    PHYSICS[cfg["type"]](mid, cfg, state, dt)

    # ── Smooth actual temperature toward target ──────────────────────
    tau_temp = cfg["thermal_time_constant"]
    alpha_temp = min(1.0, dt / tau_temp)
    s["temperature"] += (s["temperature_target"] - s["temperature"]) * alpha_temp
    # Add sensor noise (±0.5°C)
    s["temperature"] += random.gauss(0, 0.3)

    # ── Smooth RPM ───────────────────────────────────────────────────
    tau_rpm = max(3, dt * 2)
    alpha_rpm = min(1.0, dt / tau_rpm)
    s["rpm"] += (s["rpm_target"] - s["rpm"]) * alpha_rpm

    # ── Power calculation ────────────────────────────────────────────
    # P = P_base + P_load * load + P_fixed_losses
    if s["status"] == STANDBY:
        s["power_kw"] = cfg["max_power_kw"] * 0.05  # 5% standby power
    elif s["status"] == STARTUP:
        s["power_kw"] = cfg["max_power_kw"] * (0.05 + 0.60 * s["load"])
    elif s["status"] == RUNNING:
        # Power follows load with efficiency curve
        efficiency = 0.85 + 0.10 * (1 - s["load"])  # less efficient at low load
        s["power_kw"] = cfg["max_power_kw"] * s["load"] / efficiency
        s["power_kw"] = min(s["power_kw"], cfg["max_power_kw"] * 1.05)
    elif s["status"] == COOLDOWN:
        s["power_kw"] = cfg["max_power_kw"] * (0.05 + 0.40 * s["load"])
    elif s["status"] == ALARM:
        s["power_kw"] = cfg["max_power_kw"] * (0.05 + 0.30 * s["load"])
    s["power_kw"] += random.gauss(0, cfg["max_power_kw"] * 0.02)

    # ── Energy accumulation (kWh) ────────────────────────────────────
    s["energy_kwh"] += s["power_kw"] * (dt / 3600.0)

    # ── Clamp values ─────────────────────────────────────────────────
    s["temperature"] = max(cfg["ambient_temp"] - 2, min(cfg["overheat_temp"] + 10, s["temperature"]))
    s["rpm"] = max(0, s["rpm"])
    s["vibration"] = max(0.1, s["vibration"])
    s["power_kw"] = max(0, s["power_kw"])


def generate_reading(mid, cfg, state):
    """Build the MQTT payload from current machine state."""
    s = state
    return {
        "temperature":     round(s["temperature"], 1),
        "vibration":       round(s["vibration"], 2),
        "rpm":             int(round(s["rpm"])),
        "pressure":        round(s["pressure"], 1),
        "power_kw":        round(s["power_kw"], 1),
        "load_percent":    round(s["load"] * 100, 1),
        "status":          s["status"],
        "energy_kwh":      round(s["energy_kwh"], 1),
    }


def main():
    broker = sys.argv[1] if len(sys.argv) > 1 else "localhost"
    interval = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 0  # 0 = infinite

    client = mqtt.Client(client_id="machine-simulator", clean_session=True)
    client.connect(broker, 1883, 60)
    client.loop_start()

    # Initialise all machines
    for mid, cfg in MACHINES.items():
        machine_state[mid] = init_machine(mid, cfg)
        # Give each machine a randomised starting state
        machine_state[mid]["status"] = random.choice([STANDBY, RUNNING, STANDBY, RUNNING, RUNNING])
        machine_state[mid]["cycle_start"] = time.time()
        if machine_state[mid]["status"] == RUNNING:
            machine_state[mid]["load"] = random.uniform(0.6, 0.9)
            machine_state[mid]["load_target"] = machine_state[mid]["load"]

    print(f"Machine simulator v2 connected to {broker}:1883")
    print(f"Publishing every {interval}s to {len(MACHINES)} machines")
    if count:
        print(f"Will publish {count} cycles")
    else:
        print("Running indefinitely (Ctrl+C to stop)")
    print()
    print(f"{'Machine':25s} Status      Temp    Vibration    RPM    Pressure   Power    Load")
    print(f"{'─'*90}")

    cycle = 0
    try:
        while True:
            cycle += 1
            ts = time.strftime("%H:%M:%S")

            for mid, cfg in MACHINES.items():
                state = machine_state[mid]
                update_machine_state(mid, cfg, state, interval)
                data = generate_reading(mid, cfg, state)

                topic = f"machine/{mid}/telemetry"
                payload = json.dumps(data)
                client.publish(topic, payload, qos=1)

                alarm_icon = " ⚠️" if state["status"] == ALARM else " "
                print(f"  {cfg['name']:25s} {data['status']:8s}  "
                      f"{data['temperature']:6.1f}°C  "
                      f"{data['vibration']:4.2f}mm/s  "
                      f"{data['rpm']:5d}  "
                      f"{data['pressure']:5.1f}bar  "
                      f"{data['power_kw']:5.1f}kW  "
                      f"{data['load_percent']:5.1f}%{alarm_icon}")

            if count and cycle >= count:
                break
            time.sleep(interval)

    except KeyboardInterrupt:
        print("\nSimulator stopped.")
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()

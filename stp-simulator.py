#!/usr/bin/env python3
"""STP Water Treatment Plant Simulator — publishes realistic telemetry to MQTT.

Publishes to stp/<plant_id>/telemetry every INTERVAL seconds.
Mimics real STP process physics: diurnal flow, treatment efficiency,
aeration cycles, and random fault injection.
"""

import paho.mqtt.client as mqtt
import json
import time
import random
import math
import sys

INTERVAL = 30  # seconds between publishes

# ── Plant specifications ────────────────────────────────────────────────
PLANTS = {
    "stp-south-01": {"name": "South Zone STP", "capacity_mld": 45},
    "stp-north-01": {"name": "North Zone STP", "capacity_mld": 35},
    "stp-east-01":  {"name": "East Zone STP",  "capacity_mld": 30},
    "stp-west-01":  {"name": "West Zone STP",  "capacity_mld": 40},
    "stp-newcity-01": {"name": "New City STP", "capacity_mld": 25},
}

# ── Per-plant state machine ─────────────────────────────────────────────
class PlantState:
    def __init__(self, plant_id):
        self.plant_id = plant_id
        self.capacity = PLANTS[plant_id]["capacity_mld"]
        self.status = "operational"
        self.status_timer = random.randint(60, 300)  # ticks until status change
        self.time_of_day = random.uniform(0, 24)

        # Process variables with realistic base values
        self.inlet_bod = random.uniform(200, 400)
        self.inlet_cod = self.inlet_bod * random.uniform(1.8, 2.5)
        self.inlet_tss = random.uniform(200, 500)
        self.inlet_ph = random.gauss(7.2, 0.5)
        self.inlet_do = random.uniform(0.2, 0.8)

        # Treatment efficiency (0-100%) — drifts slowly
        self.efficiency = random.uniform(55, 85)

        # Aeration system
        self.aeration_do = random.uniform(1.5, 3.5)
        self.aeration_temp = random.uniform(26, 34)
        self.aeration_ph = random.gauss(7.2, 0.4)
        self.aeration_orp = random.uniform(100, 250)

        # Secondary treatment
        self.secondary_do = random.uniform(1.8, 3.5)
        self.secondary_ph = random.gauss(7.2, 0.4)
        self.secondary_tss = random.uniform(200, 500)

        # Sludge metrics
        self.mlss = random.uniform(2300, 3000)
        self.svi = random.uniform(60, 200)

        # Cumulative counters
        self.flow_today = 0.0
        self.energy_today = random.uniform(10, 50)

        # Diurnal flow pattern (peak at 10am and 8pm)
        self.base_flow = self.capacity * random.uniform(0.3, 0.6)

    def tick(self):
        self.time_of_day = (self.time_of_day + INTERVAL / 3600) % 24

        # ── Status transitions ──
        self.status_timer -= 1
        if self.status_timer <= 0:
            r = random.random()
            if self.status == "operational":
                if r < 0.05:
                    self.status = "maintenance"
                    self.status_timer = random.randint(12, 48)  # 6-24 min
                elif r < 0.08:
                    self.status = "alarm"
                    self.status_timer = random.randint(6, 24)   # 3-12 min
                else:
                    self.status_timer = random.randint(60, 300)
            elif self.status == "maintenance":
                self.status = "operational" if r < 0.5 else "alarm"
                self.status_timer = random.randint(30, 120)
            elif self.status == "alarm":
                self.status = "operational" if r < 0.7 else "maintenance"
                self.status_timer = random.randint(30, 120)

        # ── Diurnal inflow pattern ──
        hour_factor = 0.5 + 0.5 * math.sin(math.pi * (self.time_of_day - 6) / 12)
        if self.time_of_day < 6 or self.time_of_day > 22:
            hour_factor *= 0.3  # night-time lull
        flow = self.base_flow * max(0.1, hour_factor) * random.uniform(0.85, 1.15)

        # ── Effluent quality (driven by efficiency) ──
        eff = self.efficiency / 100.0
        if self.status == "maintenance":
            eff *= 0.7
        elif self.status == "alarm":
            eff *= 0.4

        removal_bod = eff * random.uniform(0.92, 0.98)
        removal_cod = eff * random.uniform(0.85, 0.95)
        removal_tss = eff * random.uniform(0.88, 0.96)

        effluent_bod = self.inlet_bod * (1 - removal_bod) + random.gauss(0, 1)
        effluent_cod = self.inlet_cod * (1 - removal_cod) + random.gauss(0, 2)
        effluent_tss = self.inlet_tss * (1 - removal_tss) + random.gauss(0, 10)
        effluent_do = self.aeration_do * random.uniform(0.6, 1.0) + random.gauss(0, 0.2)
        effluent_ph = self.inlet_ph + random.gauss(0, 0.1)
        effluent_nh3n = max(0.1, self.inlet_bod * 0.01 * (1 - eff * 0.85) + random.gauss(0, 0.3))
        effluent_po4p = max(0.1, random.uniform(0.2, 2.0))
        effluent_turbidity = effluent_tss * random.uniform(0.6, 0.9) + random.gauss(0, 10)

        # ── Aeration drift ──
        self.aeration_do += random.gauss(0, 0.15)
        self.aeration_do = max(0.5, min(5.0, self.aeration_do))
        self.aeration_temp += random.gauss(0, 0.3)
        self.aeration_temp = max(22, min(40, self.aeration_temp))
        self.aeration_ph += random.gauss(0, 0.03)
        self.aeration_ph = max(6.0, min(8.5, self.aeration_ph))
        self.aeration_orp += random.gauss(0, 5)
        self.aeration_orp = max(50, min(400, self.aeration_orp))

        # ── Secondary treatment drift ──
        self.secondary_do += random.gauss(0, 0.1)
        self.secondary_do = max(1.0, min(5.0, self.secondary_do))
        self.secondary_ph += random.gauss(0, 0.03)
        self.secondary_ph = max(6.0, min(8.5, self.secondary_ph))
        self.secondary_tss += random.gauss(0, 15)
        self.secondary_tss = max(100, min(700, self.secondary_tss))

        # ── Sludge drift ──
        self.mlss += random.gauss(0, 30)
        self.mlss = max(2000, min(3500, self.mlss))
        self.svi += random.gauss(0, 5)
        self.svi = max(40, min(250, self.svi))

        # ── Efficiency drift ──
        self.efficiency += random.gauss(0, 0.5)
        self.efficiency = max(10, min(100, self.efficiency))

        # ── Inlet drift ──
        self.inlet_bod += random.gauss(0, 10)
        self.inlet_bod = max(100, min(600, self.inlet_bod))
        self.inlet_cod = self.inlet_bod * random.uniform(1.8, 2.5)
        self.inlet_tss += random.gauss(0, 15)
        self.inlet_tss = max(100, min(700, self.inlet_tss))
        self.inlet_ph += random.gauss(0, 0.03)
        self.inlet_ph = max(6.0, min(8.5, self.inlet_ph))
        self.inlet_do += random.gauss(0, 0.05)
        self.inlet_do = max(0.1, min(2.0, self.inlet_do))

        # ── Energy and flow accumulators ──
        energy = self.base_flow * random.uniform(0.3, 0.8) + random.gauss(0, 2)
        self.energy_today += energy * (INTERVAL / 3600)
        self.flow_today += flow * (INTERVAL / 3600)

        # ── Compliance score ──
        compliance = 75 if self.status == "operational" else (50 if self.status == "maintenance" else 25)
        compliance += random.uniform(-5, 5)

        # Clamp values to realistic ranges
        effluent_bod = max(0.5, min(50, effluent_bod))
        effluent_cod = max(2, min(200, effluent_cod))
        effluent_tss = max(5, min(1000, effluent_tss))
        effluent_do = max(0.5, min(8, effluent_do))
        effluent_ph = max(5.5, min(9.0, effluent_ph))
        effluent_nh3n = max(0.05, min(20, effluent_nh3n))
        effluent_po4p = max(0.05, min(10, effluent_po4p))
        effluent_turbidity = max(1, min(1000, effluent_turbidity))

        telemetry = {
            "plant_id": self.plant_id,
            "status": self.status,
            "timestamp": int(time.time()),
            "flow_mld": round(flow, 2),
            "energy_kwh": round(energy, 1),
            "efficiency_pct": round(self.efficiency, 1),
            "compliance_score": round(compliance, 0),

            "inlet_ph": round(self.inlet_ph, 2),
            "inlet_bod": round(self.inlet_bod, 1),
            "inlet_cod": round(self.inlet_cod, 1),
            "inlet_tss": round(self.inlet_tss, 1),
            "inlet_do": round(self.inlet_do, 2),

            "aeration_do": round(self.aeration_do, 2),
            "aeration_temp": round(self.aeration_temp, 1),
            "aeration_ph": round(self.aeration_ph, 2),
            "aeration_orp_mv": round(self.aeration_orp, 0),

            "secondary_ph": round(self.secondary_ph, 2),
            "secondary_tss": round(self.secondary_tss, 1),
            "secondary_do": round(self.secondary_do, 2),

            "mlss_mgl": round(self.mlss, 0),
            "svi": round(self.svi, 0),

            "effluent_ph": round(effluent_ph, 2),
            "effluent_do": round(effluent_do, 2),
            "effluent_bod": round(effluent_bod, 1),
            "effluent_cod": round(effluent_cod, 1),
            "effluent_tss": round(effluent_tss, 1),
            "effluent_nh3n": round(effluent_nh3n, 2),
            "effluent_po4p": round(effluent_po4p, 2),
            "effluent_turbidity_ntu": round(effluent_turbidity, 1),
        }
        return telemetry


def main():
    broker = sys.argv[1] if len(sys.argv) > 1 else "localhost"
    machines = sys.argv[2] if len(sys.argv) > 2 else "0"  # ignored, all plants
    
    print(f"STP Simulator starting — broker: {broker}")
    print(f"Plants: {', '.join(PLANTS.keys())}")
    print(f"Interval: {INTERVAL}s")

    client = mqtt.Client(client_id="stp-simulator", protocol=mqtt.MQTTv311)
    client.connect(broker, 1883, 60)
    client.loop_start()

    states = {pid: PlantState(pid) for pid in PLANTS}

    tick = 0
    while True:
        for pid, state in states.items():
            telemetry = state.tick()
            topic = f"stp/{pid}/telemetry"
            client.publish(topic, json.dumps(telemetry), qos=1)
            
        tick += 1
        if tick % 20 == 0:  # every ~10 min
            active = sum(1 for s in states.values() if s.status == "operational")
            alarms = sum(1 for s in states.values() if s.status == "alarm")
            maint = sum(1 for s in states.values() if s.status == "maintenance")
            print(f"[{time.strftime('%H:%M:%S')}] Published {len(PLANTS)} plants"
                  f" — {active} ok, {alarms} alarm, {maint} maint")

        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nSTP Simulator stopped.")

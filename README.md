# Radxa IoT Simulator Stack

> **Industrial IoT simulation environment** running on Radxa SBC — MQTT-based factory and water treatment plant simulators with full Grafana/InfluxDB/Node-RED observability stack.

[![Python](https://img.shields.io/badge/python-3.7+-blue.svg)](https://python.org)
[![MQTT](https://img.shields.io/badge/MQTT-v3.1.1-orange)](https://mqtt.org)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

---

## 📋 Overview

This project runs on a **Radxa SBC** and simulates **two industrial environments**:

1. **🏭 Factory Floor** — CNC mills, injection molders, compressors, coolant pumps with physics-aware telemetry
2. **💧 STP (Sewage Treatment Plant)** — 5 plants with diurnal flow, treatment efficiency, aeration cycles, fault injection

### Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                      Radxa SBC (100.x.x.x)                     │
│                                                                │
│  ┌──────────────────────┐        ┌────────────────────────┐   │
│  │  machine-simulator   │        │    stp-simulator       │   │
│  │  ┌─────────────────┐ │  MQTT  │  ┌──────────────────┐  │   │
│  │  │ CNC Mill #1     │─┼───────┼─▶│ South Zone STP   │  │   │
│  │  │ CNC Mill #2     │ │        │  │ North Zone STP   │  │   │
│  │  │ Injection Molder│ │        │  │ East Zone STP    │  │   │
│  │  │ Air Compressor  │ │        │  │ West Zone STP    │  │   │
│  │  │ Pump Station    │ │        │  │ New City STP     │  │   │
│  │  └─────────────────┘ │        │  └──────────────────┘  │   │
│  └──────────┬───────────┘        └───────────┬────────────┘   │
│             │                                │                │
│             ▼              MQTT              ▼                │
│     ┌──────────────────────────────────────────────┐         │
│     │              Mosquitto (:1883)                │         │
│     │   machine/+/telemetry    stp/+/telemetry      │         │
│     └──────────┬───────────────────────┬───────────┘         │
│                │                       │                      │
│                ▼                       ▼                      │
│     ┌─────────────────┐    ┌────────────────────┐            │
│     │   Node-RED       │    │   InfluxDB (:8086) │            │
│     │  MQTT→DB bridge │    │   + machine/STP    │            │
│     │  Alert triggers  │───▶│   measurements     │            │
│     └─────────────────┘    └─────────┬──────────┘            │
│                                       │                       │
│                                       ▼                       │
│                             ┌────────────────────┐            │
│                             │   Grafana (:3000)   │            │
│                             │  ┌──────────────┐  │            │
│                             │  │ Machine Ops  │  │            │
│                             │  │ Dashboard    │  │            │
│                             │  ├──────────────┤  │            │
│                             │  │ STP Process  │  │            │
│                             │  │ Dashboard    │  │            │
│                             │  └──────────────┘  │            │
│                             └────────────────────┘            │
└────────────────────────────────────────────────────────────────┘
```

---

## 🏭 Machine Simulator

**Script:** `machine-simulator.py`

Each machine follows an autonomous operating cycle with physics-aware behaviour:

| Machine | Type | Specs |
|---------|------|-------|
| CNC Mill #1 | `cnc-mill-01` | 30kW, 12,000 RPM, coolant 6 bar |
| CNC Mill #2 | `cnc-mill-02` | 22kW, 10,000 RPM, coolant 5.5 bar |
| Injection Molder #1 | `injection-molder-01` | 45kW, 150 bar hydraulic |
| Air Compressor #1 | `compressor-01` | 37kW, 8 bar discharge |
| Coolant Pump Station | `pump-station-01` | 15kW, 4.5 bar |

**Topics:** `machine/<id>/telemetry`

**Telemetry:** temperature, vibration, pressure, power, load %, spindle RPM, coolant flow, runtime hours

**Features:** physics-aware thermal inertia, load-dependent behaviour, smooth state transitions, random fault injection

### Thresholds (ISO 10816-3)

Defined in `machine-thresholds.yaml` — industry-standard alarm/critical thresholds per machine with consequences documented.

---

## 💧 STP Simulator

**Script:** `stp-simulator.py`

| Plant | ID | Capacity |
|-------|-----|----------|
| South Zone STP | `stp-south-01` | 45 MLD |
| North Zone STP | `stp-north-01` | 35 MLD |
| East Zone STP | `stp-east-01` | 30 MLD |
| West Zone STP | `stp-west-01` | 40 MLD |
| New City STP | `stp-newcity-01` | 25 MLD |

**Topics:** `stp/<plant_id>/telemetry`

**Telemetry:** inlet BOD/COD/TSS/flow, effluent BOD/COD/TSS/pH/DO, aeration tank DO/MLSS, power consumption, efficiency %, fault codes

**Features:** diurnal flow patterns (morning peak, night low), aeration cycling, random efficiency dips, scheduled maintenance mode, bio-culture health model

---

## ⚙️ Stack Components

| Service | Port | Role |
|---------|------|------|
| **Mosquitto** | `:1883` | MQTT message broker |
| **InfluxDB** | `:8086` | Time-series data storage |
| **Grafana** | `:3000` | Visualization dashboards |
| **Node-RED** | `:1880` | Flow-based MQTT→InfluxDB bridge + alerts |

### Key Scripts

| File | Purpose |
|------|---------|
| `machine-simulator.py` | Factory machine telemetry simulator |
| `stp-simulator.py` | Water treatment plant simulator |
| `machine-thresholds.yaml` | ISO-standard alert thresholds |
| `machine-alert-monitor.py` | Real-time alert monitoring service |
| `stp-export-service.py` | Data export service for STP |
| `predictor.py` | ML prediction (e.g., failure prediction) |
| `predictor_http.py` | HTTP-wrapped ML prediction service |
| `blink_leds.py` | Hardware LED status indicators |
| `read_boot_button.py` | Hardware boot button handler |

### Dashboard Generators

| File | Output |
|------|--------|
| `gen_stp_v2.py` / `v3.py` / `v4.py` | STP dashboard JSON generators (versions) |
| `gen_stp_dashboard.py` / `v2.py` | STP Grafana dashboard builders |
| `gen_fleet_v2.py` / `v21.py` | Fleet-wide dashboard generators |
| `build_stp_dashboard.py` | Combined STP dashboard builder |

### Pre-built Dashboards

| File | Size | Description |
|------|------|-------------|
| `stp-dashboard.json` | 130 KB | Full STP process dashboard (5 plants) |
| `stp-dashboard-v2.json` | 65 KB | Alternative STP dashboard layout |
| `iot-dashboard.json` | 61 KB | General IoT overview dashboard |

### Node-RED Flows

| File | Description |
|------|-------------|
| `stp-nodered-flow.json` | MQTT→InfluxDB ingestion + basic alerts |
| `stp-alert-influx-flow.json` | Alert-to-InfluxDB flow |

### Utilities

| File | Purpose |
|------|---------|
| `fix_ds.py` | Fix InfluxDB datasource config in Grafana |
| `fix_datasource.py` | Alternative datasource fixer |
| `fix_dashboard.py` | Dashboard repair utility |
| `check_ds.py` | Datasource connectivity check |
| `check_machine.py` | Machine health check |
| `run_predictor.py` | Wrapper for ML predictor with InfluxDB token |

---

## 🚀 Getting Started

### Prerequisites

- Radxa SBC (or any Linux machine)
- Python 3.7+
- Mosquitto MQTT broker
- InfluxDB 2.x
- Grafana 9.x+

### Installation

```bash
# Clone this repo
git clone https://github.com/shivam-dev07/radxa-iot-simulator.git
cd radxa-iot-simulator

# Install dependencies
pip install -r requirements.txt

# Start the machine simulator
python3 machine-simulator.py

# In another terminal, start the STP simulator
python3 stp-simulator.py
```

### MQTT Topics

```
machine/cnc-mill-01/telemetry        # CNC Mill #1 telemetry
machine/cnc-mill-02/telemetry        # CNC Mill #2 telemetry
machine/injection-molder-01/telemetry # Injection Molder
machine/compressor-01/telemetry      # Air Compressor
machine/pump-station-01/telemetry    # Coolant Pump
stp/stp-south-01/telemetry           # South Zone STP
stp/stp-north-01/telemetry           # North Zone STP
stp/stp-east-01/telemetry            # East Zone STP
stp/stp-west-01/telemetry            # West Zone STP
stp/stp-newcity-01/telemetry         # New City STP
```

### Viewing Data

```bash
# Subscribe to all telemetry
mosquitto_sub -h localhost -t "machine/+/telemetry" -v
mosquitto_sub -h localhost -t "stp/+/telemetry" -v

# Check InfluxDB
curl http://localhost:8086/query?db=iot --data-urlencode "q=SHOW MEASUREMENTS"
```

### Grafana Dashboards

Import the pre-built dashboards via Grafana UI (`:3000`):
1. Login (default: admin/admin)
2. → Configuration → Data Sources → Add InfluxDB
3. → + Import → Upload `stp-dashboard.json` or `iot-dashboard.json`

---

## 🧪 ML Predictor

The `predictor.py` service uses historical InfluxDB data to predict:
- Equipment failure probability
- Remaining useful life (RUL)
- Anomaly detection on vibration patterns

```bash
python3 run_predictor.py
```

---

## 📁 Project Structure

```
radxa-iot-simulator/
├── machine-simulator.py          # Factory machine simulator
├── stp-simulator.py              # STP water treatment simulator
├── machine-thresholds.yaml       # ISO threshold definitions
├── machine-alert-monitor.py      # Alert monitor service
├── stp-export-service.py         # STP data export
├── predictor.py / predictor_http.py  # ML predictor
├── requirements.txt              # Python deps
├── gen_stp_*.py                  # Dashboard generators
├── gen_fleet_*.py                # Fleet generators
├── gen_stp_dashboard*.py         # STP dashboard builders
├── stp-dashboard*.json           # Pre-built Grafana dashboards
├── iot-dashboard.json            # IoT overview dashboard
├── stp-nodered-flow.json         # Node-RED ingestion flow
├── stp-alert-influx-flow.json    # Alert flow
├── fix_*.py                      # Grafana fix utilities
├── check_*.py                    # Health check scripts
├── blink_leds.py                 # Hardware LED indicator
├── read_boot_button.py           # Hardware boot button
├── build_stp_dashboard.py        # Dashboard builder
└── README.md                     # This file
```

---

## 📄 License

MIT License — feel free to use, modify, and share.

---

## 👨‍💻 Author

**Shivam Vishwakarma**  
IoT Solutions Engineer | Embedded Systems  
[GitHub](https://github.com/shivam-dev07)

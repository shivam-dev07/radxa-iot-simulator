#!/usr/bin/env python3
"""
STP Grafana Dashboard Builder — generates a modern IoT dashboard JSON.

Creates a comprehensive STP monitoring dashboard with:
  - Executive summary KPI cards
  - Plant health overview + state timeline
  - Process flow visualization
  - Per-plant metric grid
  - Trend charts (BOD, COD, DO, pH, Flow, TSS)
  - Compliance & performance panels
  - Energy monitoring
  - Daily performance summary

Usage:
    python3 build_stp_dashboard.py
    # Output: stp-dashboard.json
    # Deploy: curl -X POST http://localhost:3000/api/dashboards/db \
    #   -H "Content-Type: application/json" -u admin:admin -d @stp-dashboard.json
"""

import json
import random

# ── Configuration ──────────────────────────────────────────────────────────

DS_UID = "afn8b91axntvkf"   # InfluxDB IoT data source UID
BUCKET = "sensor_data"
MEASUREMENT = "stp"
PLANTS = [
    "stp-south-01", "stp-north-01", "stp-east-01",
    "stp-west-01", "stp-newcity-01",
]
PLANT_NAMES = {
    "stp-south-01": "South Zone",
    "stp-north-01": "North Zone",
    "stp-east-01": "East Zone",
    "stp-west-01": "West Zone",
    "stp-newcity-01": "New City",
}

# ── Flux Query Helpers ─────────────────────────────────────────────────────

def q_last(field, plant_id=None, extra_filter=""):
    """Flux query to get the latest value of a field."""
    f = f'r._field == "{field}"'
    if plant_id:
        f += f' and r.plant_id == "{plant_id}"'
    q = f"""from(bucket: "{BUCKET}")
  |> range(start: -10m)
  |> filter(fn: (r) => r._measurement == "{MEASUREMENT}" and {f})
  |> last()
  |> group()"""
    return q

def q_last_all(field, extra_filter=""):
    """Get the latest value per plant for aggregation."""
    f = f'r._field == "{field}"'
    q = f"""from(bucket: "{BUCKET}")
  |> range(start: -10m)
  |> filter(fn: (r) => r._measurement == "{MEASUREMENT}" and {f})
  |> group(columns: ["plant_id"])
  |> last()
  |> group()"""
    return q

def q_ts(field, plants=None, dur="-2h"):
    """Time series query for a field across plants."""
    f = f'r._field == "{field}"'
    if plants:
        plant_filter = "(" + " or ".join(f'r.plant_id == "{p}"' for p in plants) + ")"
        f = f"{plant_filter} and " + f
    q = f"""from(bucket: "{BUCKET}")
  |> range(start: {dur})
  |> filter(fn: (r) => r._measurement == "{MEASUREMENT}" and {f})
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)"""
    return q

def q_count_status(status_expr):
    """Count plants with a given status expression."""
    q = f"""from(bucket: "{BUCKET}")
  |> range(start: -10m)
  |> filter(fn: (r) => r._measurement == "{MEASUREMENT}" and r._field == "efficiency_pct")
  |> group(columns: ["plant_id"])
  |> last()
  |> filter(fn: (r) => r.status {status_expr})
  |> group()
  |> count()"""
    return q

# ── Panel Factory ──────────────────────────────────────────────────────────

panel_id_counter = [0]

def new_id():
    panel_id_counter[0] += 1
    return panel_id_counter[0]

def stat_panel(title, query, unit="none", decimals=1, color_steps=None, 
               graph_mode="none", color_mode="value", text_mode="auto",
               x=0, y=0, w=4, h=3, links=None):
    """Create a stat panel."""
    if color_steps is None:
        color_steps = [{"color": "green", "value": None}]
    
    panel = {
        "id": new_id(),
        "type": "stat",
        "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {
            "defaults": {
                "unit": unit,
                "decimals": decimals,
                "color": {"mode": "thresholds"},
                "thresholds": {
                    "mode": "absolute",
                    "steps": color_steps,
                },
                "mappings": [{"type": "value", "options": {"0": {"text": "N/A"}}}],
            },
            "overrides": [],
        },
        "options": {
            "colorMode": color_mode,
            "graphMode": graph_mode,
            "textMode": text_mode,
            "orientation": "auto",
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
        },
        "targets": [{
            "refId": "A",
            "rawQuery": True,
            "query": query,
            "datasource": {"type": "influxdb", "uid": DS_UID},
        }],
    }
    if links:
        panel["links"] = links
    return panel


def timeseries_panel(title, targets, unit="none", decimals=1, 
                     x=0, y=0, w=12, h=8, color_steps=None,
                     legend_display="table", legend_placement="bottom",
                     line_width=1, fill_opacity=20, stack=False):
    """Create a time series panel with multiple queries."""
    if color_steps is None:
        color_steps = [{"color": "green", "value": None}]
    
    built_targets = []
    for t in targets:
        built_targets.append({
            "refId": t["refId"],
            "rawQuery": True,
            "query": t["query"],
            "datasource": {"type": "influxdb", "uid": DS_UID},
        })
    
    panel = {
        "id": new_id(),
        "type": "timeseries",
        "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {
            "defaults": {
                "unit": unit,
                "decimals": decimals,
                "color": {"mode": "palette-classic"},
                "thresholds": {
                    "mode": "absolute",
                    "steps": color_steps,
                },
                "custom": {
                    "lineInterpolation": "smooth",
                    "lineWidth": line_width,
                    "fillOpacity": fill_opacity,
                    "stacking": {"mode": "none" if not stack else "normal"},
                    "showPoints": "never",
                    "axisCenteredZero": False,
                    "pointSize": 3,
                },
            },
        },
        "options": {
            "legend": {
                "displayMode": legend_display,
                "placement": legend_placement,
                "showLegend": True,
            },
            "tooltip": {"mode": "multi", "sort": "desc"},
        },
        "targets": built_targets,
    }
    return panel


def gauge_panel(title, query, unit="percent", decimals=0, 
                x=0, y=0, w=4, h=4, max_val=100, color_steps=None):
    """Create a gauge panel."""
    if color_steps is None:
        color_steps = [
            {"color": "green", "value": None},   # base
            {"color": "orange", "value": 70},
            {"color": "red", "value": 90},
        ]

    panel = {
        "id": new_id(),
        "type": "gauge",
        "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {
            "defaults": {
                "unit": unit,
                "decimals": decimals,
                "min": 0,
                "max": max_val,
                "color": {"mode": "thresholds"},
                "thresholds": {
                    "mode": "absolute",
                    "steps": color_steps,
                },
            },
        },
        "options": {
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "showThresholdLabels": True,
            "showThresholdMarkers": True,
            "orientation": "auto",
        },
        "targets": [{
            "refId": "A",
            "rawQuery": True,
            "query": query,
            "datasource": {"type": "influxdb", "uid": DS_UID},
        }],
    }
    return panel


def bar_gauge_panel(title, query, unit="none", decimals=0, 
                    x=0, y=0, w=8, h=5, display_mode="gradient",
                    color_steps=None):
    """Create a bar gauge (horizontal/vertical) panel."""
    if color_steps is None:
        color_steps = [
            {"color": "green", "value": 0},
            {"color": "orange", "value": 70},
            {"color": "red", "value": 90},
        ]
    
    panel = {
        "id": new_id(),
        "type": "bargauge",
        "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {
            "defaults": {
                "unit": unit,
                "decimals": decimals,
                "min": 0,
                "max": 100,
                "color": {"mode": "thresholds"},
                "thresholds": {
                    "mode": "absolute",
                    "steps": color_steps,
                },
            },
        },
        "options": {
            "orientation": "horizontal",
            "displayMode": display_mode,
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "showUnfilled": True,
        },
        "targets": [{
            "refId": "A",
            "rawQuery": True,
            "query": query,
            "datasource": {"type": "influxdb", "uid": DS_UID},
        }],
    }
    return panel


def table_panel(title, query, x=0, y=0, w=12, h=6):
    """Create a table panel."""
    panel = {
        "id": new_id(),
        "type": "table",
        "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {
            "defaults": {
                "color": {"mode": "thresholds"},
                "custom": {
                    "align": "auto",
                    "cellOptions": {"type": "auto"},
                    "inspect": False,
                },
                "mappings": [],
                "thresholds": {
                    "mode": "absolute",
                    "steps": [
                        {"color": "green", "value": None},
                    ],
                },
            },
        },
        "options": {
            "footer": {"show": False},
            "frameIndex": 0,
            "showHeader": True,
            "sortBy": [{"displayName": "Plant", "desc": False}],
        },
        "targets": [{
            "refId": "A",
            "rawQuery": True,
            "query": query,
            "datasource": {"type": "influxdb", "uid": DS_UID},
            "format": "table",
        }],
    }
    return panel


# ── Dashboard Builder ──────────────────────────────────────────────────────

def build_dashboard():
    panels = []
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 0: Executive Summary KPI Cards (y=0, h=4)
    # ═══════════════════════════════════════════════════════════════════════
    y = 0
    
    # Total Plants
    panels.append(stat_panel(
        "🏭 Total Plants",
        q_last_all("flow_mld") + "|> count()",
        unit="none", decimals=0, w=2, h=4, x=0, y=y,
        color_steps=[{"color": "blue", "value": None}],
    ))
    
    # Operational Plants
    panels.append(stat_panel(
        "✅ Operational",
        q_count_status('== "operational"'),
        unit="none", decimals=0, w=2, h=4, x=2, y=y,
        color_steps=[{"color": "green", "value": 0}],
    ))
    
    # Maintenance
    panels.append(stat_panel(
        "🟡 Maintenance",
        q_count_status('== "maintenance"'),
        unit="none", decimals=0, w=2, h=4, x=4, y=y,
        color_steps=[{"color": "orange", "value": 0}],
    ))
    
    # Alarms
    panels.append(stat_panel(
        "🔴 Alarms",
        q_count_status('== "alarm"'),
        unit="none", decimals=0, w=2, h=4, x=6, y=y,
        color_steps=[{"color": "green", "value": 0}, {"color": "red", "value": 1}],
    ))
    
    # Total Flow Treated
    q_flow_sum = f"""{q_last_all("flow_mld")}
  |> sum()"""
    panels.append(stat_panel(
        "🌊 Total Flow",
        q_flow_sum,
        unit="m³h", decimals=1, w=3, h=4, x=8, y=y,
        color_steps=[{"color": "blue", "value": None}],
    ))
    
    # Average Efficiency
    q_eff_avg = f"""{q_last_all("efficiency_pct")}
  |> mean()"""
    panels.append(stat_panel(
        "📊 Avg Efficiency",
        q_eff_avg,
        unit="percent", decimals=1, w=3, h=4, x=11, y=y,
        color_steps=[
            {"color": "red", "value": 0},
            {"color": "orange", "value": 75},
            {"color": "green", "value": 90},
        ],
    ))
    
    # Avg Compliance
    q_comp_avg = f"""{q_last_all("compliance_score")}
  |> mean()"""
    panels.append(stat_panel(
        "✅ Avg Compliance",
        q_comp_avg,
        unit="none", decimals=0, w=2, h=4, x=14, y=y,
        color_steps=[
            {"color": "red", "value": 0},
            {"color": "orange", "value": 60},
            {"color": "green", "value": 80},
        ],
    ))
    
    # Total Energy
    q_eng_sum = f"""{q_last_all("energy_kwh")}
  |> sum()"""
    panels.append(stat_panel(
        "⚡ Total Energy",
        q_eng_sum,
        unit="kwh", decimals=0, w=2, h=4, x=16, y=y,
        color_steps=[{"color": "yellow", "value": None}],
    ))
    
    # Process Flow Overview (text panel)
    panels.append({
        "id": new_id(),
        "type": "text",
        "title": "",
        "gridPos": {"h": 4, "w": 4, "x": 18, "y": y},
        "options": {
            "mode": "markdown",
            "content": """### 🚰 STP Process Flow

```
⬇️ RAW → 🔵 PRIMARY → 💨 AERATION → ⏺️ SECONDARY → ✅ EFFLUENT
```
> Real-time treatment monitoring  
> 5 plants • 24/7 operation  
> Reports • Alerts • Analytics""",
        },
    })
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 1: Plant State Timeline (y=4, h=6)
    # ═══════════════════════════════════════════════════════════════════════
    y = 4
    
    q_timeline = f"""from(bucket: "{BUCKET}")
  |> range(start: -2h)
  |> filter(fn: (r) => r._measurement == "{MEASUREMENT}" and r._field == "efficiency_pct")
  |> map(fn: (r) => ({{ r with _value:
    if r.status == "operational" then 1.0
    else if r.status == "maintenance" then 2.0
    else if r.status == "alarm" then 3.0
    else 0.0
  }}))
  |> pivot(rowKey: ["_time"], columnKey: ["plant_id"], valueColumn: "_value")
  |> fill(usePrevious: true)"""
    
    panels.append({
        "id": new_id(),
        "type": "state-timeline",
        "title": "📍 Plant Status Timeline (last 2h)",
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": 6, "w": 22, "x": 0, "y": y},
        "fieldConfig": {
            "defaults": {
                "color": {"mode": "thresholds"},
                "thresholds": {
                    "mode": "absolute",
                    "steps": [
                        {"color": "green", "value": 0},
                        {"color": "super-light-green", "value": 0.5},
                        {"color": "green", "value": 1},
                        {"color": "orange", "value": 1.5},
                        {"color": "orange", "value": 2},
                        {"color": "red", "value": 2.5},
                        {"color": "red", "value": 3},
                    ],
                },
                "mappings": [
                    {"type": "value", "options": {
                        "1": {"text": "Operational", "color": "green"},
                        "2": {"text": "Maintenance", "color": "orange"},
                        "3": {"text": "Alarm", "color": "red"},
                    }},
                ],
            },
        },
        "options": {
            "legend": {
                "displayMode": "list",
                "placement": "bottom",
                "showLegend": True,
            },
            "mergeValues": True,
            "rowHeight": 0.5,
            "showValue": "never",
            "tooltip": {"mode": "multi"},
        },
        "targets": [{
            "refId": "A",
            "rawQuery": True,
            "query": q_timeline,
            "datasource": {"type": "influxdb", "uid": DS_UID},
        }],
    })
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 2: Per-Plant KPI Grid (y=10, h=12) — 5 plants × 4 metrics
    # ═══════════════════════════════════════════════════════════════════════
    y = 10
    
    metrics_config = [
        ("effluent_ph", "pH", "none", 2, [
            {"color": "red", "value": 0},
            {"color": "red", "value": 6.5},
            {"color": "green", "value": 7.0},
            {"color": "green", "value": 8.0},
            {"color": "red", "value": 8.5},
        ]),
        ("aeration_do", "DO", "mg/m3", 2, [
            {"color": "red", "value": 0},
            {"color": "orange", "value": 1.0},
            {"color": "green", "value": 2.0},
            {"color": "green", "value": 3.0},
            {"color": "orange", "value": 5.0},
        ]),
        ("efficiency_pct", "Efficiency", "percent", 1, [
            {"color": "red", "value": 0},
            {"color": "orange", "value": 75},
            {"color": "green", "value": 90},
        ]),
        ("compliance_score", "Compliance", "none", 0, [
            {"color": "red", "value": 0},
            {"color": "orange", "value": 60},
            {"color": "green", "value": 80},
        ]),
    ]
    
    for mi, (field, label, unit, decimals, thresholds) in enumerate(metrics_config):
        for pi, plant in enumerate(PLANTS):
            name_short = PLANT_NAMES[plant]
            panels.append(stat_panel(
                f"{name_short} — {label}",
                q_last(field, plant),
                unit=unit, decimals=decimals,
                x=pi * 4, y=y + mi * 3, w=4, h=3,
                color_steps=thresholds,
            ))
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 3: Trend Charts — Effluent Quality (y=22, h=8)
    # ═══════════════════════════════════════════════════════════════════════
    y = 22
    
    # Effluent BOD Trend
    panels.append(timeseries_panel(
        "📉 Effluent BOD (mg/L)",
        [{"refId": p[:10], "query": q_ts("effluent_bod", [p])} for p in PLANTS],
        unit="mg/m3", decimals=1, x=0, y=y, w=11, h=8,
        color_steps=[{"color": "green", "value": 0}, {"color": "orange", "value": 30}, {"color": "red", "value": 50}],
    ))
    
    # Effluent COD Trend
    panels.append(timeseries_panel(
        "📈 Effluent COD (mg/L)",
        [{"refId": p[:10], "query": q_ts("effluent_cod", [p])} for p in PLANTS],
        unit="mg/m3", decimals=0, x=11, y=y, w=11, h=8,
        color_steps=[{"color": "green", "value": 0}, {"color": "orange", "value": 250}, {"color": "red", "value": 400}],
    ))
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 4: Trend Charts — DO & pH (y=30, h=8)
    # ═══════════════════════════════════════════════════════════════════════
    y = 30
    
    # DO Trend
    panels.append(timeseries_panel(
        "💨 Dissolved Oxygen (mg/L) — Aeration Tank",
        [{"refId": p[:10], "query": q_ts("aeration_do", [p])} for p in PLANTS],
        unit="mg/m3", decimals=1, x=0, y=y, w=11, h=8,
        color_steps=[
            {"color": "red", "value": 0},
            {"color": "orange", "value": 1.0},
            {"color": "green", "value": 2.0},
        ],
    ))
    
    # pH Trend
    panels.append(timeseries_panel(
        "🧪 pH Trend — Effluent",
        [{"refId": p[:10], "query": q_ts("effluent_ph", [p])} for p in PLANTS],
        unit="none", decimals=2, x=11, y=y, w=11, h=8,
        color_steps=[
            {"color": "red", "value": 0},
            {"color": "red", "value": 6.5},
            {"color": "green", "value": 7.0},
            {"color": "green", "value": 8.0},
            {"color": "red", "value": 8.5},
        ],
    ))
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 5: TSS & NH3-N + Flow Rate Trends (y=38, h=8)
    # ═══════════════════════════════════════════════════════════════════════
    y = 38
    
    # TSS Trend
    panels.append(timeseries_panel(
        "🧫 Effluent TSS (mg/L)",
        [{"refId": p[:10], "query": q_ts("effluent_tss", [p])} for p in PLANTS],
        unit="mg/m3", decimals=0, x=0, y=y, w=8, h=8,
        color_steps=[{"color": "green", "value": 0}, {"color": "orange", "value": 100}, {"color": "red", "value": 200}],
    ))
    
    # NH3-N + PO4-P Trend
    panels.append(timeseries_panel(
        "🧪 Ammonia & Phosphate (mg/L)",
        [
            {"refId": "nh3", "query": q_ts("effluent_nh3n", ["stp-south-01"])},
            {"refId": "po4", "query": q_ts("effluent_po4p", ["stp-south-01"])},
        ],
        unit="mg/m3", decimals=2, x=8, y=y, w=7, h=8,
    ))
    
    # Flow Rate Trend
    panels.append(timeseries_panel(
        "🌊 Flow Rate (MLD)",
        [{"refId": p[:10], "query": q_ts("flow_mld", [p])} for p in PLANTS],
        unit="m³h", decimals=1, x=15, y=y, w=7, h=8,
    ))
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 6: Compliance & Efficiency Gauges (y=46, h=8)
    # ═══════════════════════════════════════════════════════════════════════
    y = 46
    
    # Efficiency Gauges per plant
    for pi, plant in enumerate(PLANTS):
        panels.append(gauge_panel(
            f"{PLANT_NAMES[plant]} — Efficiency",
            q_last("efficiency_pct", plant),
            unit="percent", decimals=1,
            x=pi * 4, y=y, w=4, h=4,
        ))
    
    # Compliance Gauges per plant
    for pi, plant in enumerate(PLANTS):
        panels.append(gauge_panel(
            f"{PLANT_NAMES[plant]} — Compliance",
            q_last("compliance_score", plant),
            unit="none", decimals=0, max_val=100,
            x=pi * 4, y=y + 4, w=4, h=4,
            color_steps=[
                {"color": "red", "value": 0},
                {"color": "orange", "value": 60},
                {"color": "green", "value": 80},
            ],
        ))
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 7: Inlet vs Effluent — Treatment Effectiveness (y=54, h=8)
    # ═══════════════════════════════════════════════════════════════════════
    y = 54
    
    # BOD Remove (inlet vs effluent) — show all plants
    panels.append(timeseries_panel(
        "📊 BOD Removal Effectiveness (South Zone)",
        [
            {"refId": "in", "query": q_ts("inlet_bod", ["stp-south-01"])},
            {"refId": "out", "query": q_ts("effluent_bod", ["stp-south-01"])},
        ],
        unit="mg/m3", decimals=1, x=0, y=y, w=8, h=8,
        line_width=2, fill_opacity=30,
    ))
    
    # COD Removal
    panels.append(timeseries_panel(
        "📊 COD Removal Effectiveness (South Zone)",
        [
            {"refId": "in", "query": q_ts("inlet_cod", ["stp-south-01"])},
            {"refId": "out", "query": q_ts("effluent_cod", ["stp-south-01"])},
        ],
        unit="mg/m3", decimals=0, x=8, y=y, w=8, h=8,
        line_width=2, fill_opacity=30,
    ))
    
    # TSS Removal
    panels.append(timeseries_panel(
        "📊 TSS Removal Effectiveness (South Zone)",
        [
            {"refId": "in", "query": q_ts("inlet_tss", ["stp-south-01"])},
            {"refId": "out", "query": q_ts("effluent_tss", ["stp-south-01"])},
        ],
        unit="mg/m3", decimals=0, x=16, y=y, w=6, h=8,
        line_width=2, fill_opacity=30,
    ))
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 8: Energy & Performance Summary (y=62, h=6)
    # ═══════════════════════════════════════════════════════════════════════
    y = 62
    
    # Energy bar chart
    for pi, plant in enumerate(PLANTS):
        panels.append(stat_panel(
            f"⚡ {PLANT_NAMES[plant]}",
            q_last("energy_kwh", plant),
            unit="kwh", decimals=0, x=pi * 4, y=y, w=4, h=3,
            color_steps=[{"color": "yellow", "value": None}],
        ))
    
    # Inlet BOD vs Effluent BOD comparison
    for pi, plant in enumerate(PLANTS):
        panels.append(stat_panel(
            f"{PLANT_NAMES[plant]} — Removal",
            f"""from(bucket: "{BUCKET}")
  |> range(start: -10m)
  |> filter(fn: (r) => r._measurement == "{MEASUREMENT}" and r.plant_id == "{plant}")
  |> filter(fn: (r) => r._field == "inlet_bod" or r._field == "effluent_bod")
  |> last()
  |> group()
  |> pivot(rowKey: ["plant_id"], columnKey: ["_field"], valueColumn: "_value")
  |> map(fn: (r) => ({{ r with _value: (r.inlet_bod - r.effluent_bod) / r.inlet_bod * 100.0 }}))""",
            unit="percent", decimals=0, x=pi * 4, y=y + 3, w=4, h=3,
            color_steps=[
                {"color": "red", "value": 0},
                {"color": "orange", "value": 75},
                {"color": "green", "value": 90},
            ],
        ))
    
    # ═══════════════════════════════════════════════════════════════════════
    # ROW 9: STP Dashboard Text Footer (y=68, h=2)
    # ═══════════════════════════════════════════════════════════════════════
    y = 68
    
    panels.append({
        "id": new_id(),
        "type": "text",
        "title": "",
        "gridPos": {"h": 2, "w": 22, "x": 0, "y": y},
        "options": {
            "mode": "markdown",
            "content": f"""### 🚰 STP Monitoring System — Real-Time Dashboard
> **5 Sewage Treatment Plants** • Data refreshes every 10s • Data source: InfluxDB • Generated: deploying now  
> *CPCB/MoEF compliant monitoring system • Excel reports available via report generator*""",
        },
    })
    
    # ── Assemble Dashboard ──────────────────────────────────────────────
    
    # Renumber all panel IDs
    for i, p in enumerate(panels):
        p["id"] = i + 1
    
    dashboard = {
        "dashboard": {
            "title": "STP Monitoring System",
            "description": "Real-time Sewage Treatment Plant monitoring — 5 plants, water quality, compliance, and performance analytics",
            "tags": ["stp", "iot", "water-treatment", "compliance"],
            "timezone": "browser",
            "time": {"from": "now-2h", "to": "now"},
            "refresh": "10s",
            "editable": True,
            "graphTooltip": 0,
            "panels": panels,
            "schemaVersion": 39,
            "version": 1,
            "links": [],
            "templating": {
                "list": [
                    {
                        "name": "plant",
                        "type": "custom",
                        "label": "Plant",
                        "query": ", ".join(PLANTS),
                        "allValue": ".*",
                        "current": {"text": "All", "value": "$__all"},
                        "includeAll": True,
                        "multi": True,
                        "sort": 1,
                    },
                    {
                        "name": "status",
                        "type": "custom",
                        "label": "Status",
                        "query": "operational, maintenance, alarm",
                        "allValue": ".*",
                        "current": {"text": "All", "value": "$__all"},
                        "includeAll": True,
                        "multi": True,
                        "sort": 1,
                    },
                ],
            },
            "annotations": {
                "list": [
                    {
                        "builtIn": 1,
                        "datasource": {"type": "grafana", "uid": "-- Grafana --"},
                        "enable": True,
                        "hide": True,
                        "iconColor": "rgba(0, 211, 255, 1)",
                        "name": "Annotations & Alerts",
                        "type": "dashboard",
                    },
                ],
            },
        },
        "overwrite": True,
        "folderUid": "",
        "message": "Deployed by STP Dashboard Builder",
    }
    
    return dashboard


if __name__ == "__main__":
    dashboard = build_dashboard()
    
    with open("/home/radxa/stp-dashboard.json", "w") as f:
        json.dump(dashboard, f, indent=2)
    
    print(f"✅ STP dashboard generated: stp-dashboard.json")
    print(f"   Panels: {len(dashboard['dashboard']['panels'])}")
    print()
    print("   Deploy with:")
    print("   curl -s -X POST http://localhost:3000/api/dashboards/db \\")
    print("     -H 'Content-Type: application/json' -u admin:admin \\")
    print("     -d @stp-dashboard.json")

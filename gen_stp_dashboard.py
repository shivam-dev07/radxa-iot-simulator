#!/usr/bin/env python3
"""Generate a modern, clean STP Monitoring Grafana dashboard."""
import json

DS_UID = "afn8b91axntvkf"
PLANTS = ["stp-south-01", "stp-north-01", "stp-east-01", "stp-west-01", "stp-newcity-01"]
PLANT_LABELS = ["South Zone", "North Zone", "East Zone", "West Zone", "New City"]

def stat(title, query, unit="none", decimals=1, w=3, h=3, x=0, y=0,
         color_mode="background", sparkline=True, steps=None):
    tsteps = [{"color": "rgba(0,0,0,0)", "value": None}]
    if steps:
        tsteps = steps
    p = {
        "id": None, "type": "stat", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {
            "defaults": {
                "unit": unit, "decimals": decimals,
                "color": {"mode": "thresholds"},
                "thresholds": {"mode": "absolute", "steps": tsteps},
                "mappings": [], "min": 0
            }, "overrides": []
        },
        "options": {
            "colorMode": color_mode,
            "graphMode": "sparkline" if sparkline else "none",
            "justifyMode": "auto", "orientation": "auto",
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "textMode": "auto"
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                      "datasource": {"type": "influxdb", "uid": DS_UID}}]
    }
    return p

def timeseries(title, query, w=8, h=6, x=0, y=0, unit="none", fill=10):
    p = {
        "id": None, "type": "timeseries", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {
            "defaults": {
                "unit": unit, "decimals": 1,
                "color": {"mode": "palette-classic"},
                "custom": {
                    "lineInterpolation": "smooth", "lineWidth": 2,
                    "fillOpacity": fill, "gradientMode": "opacity",
                    "showPoints": "never", "spanNulls": True,
                    "stacking": {"mode": "none", "group": "A"},
                    "axisPlacement": "auto", "axisLabel": ""
                },
                "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}]},
                "min": 0
            }, "overrides": []
        },
        "options": {
            "legend": {"displayMode": "table", "placement": "bottom",
                       "calcs": ["last", "max", "mean"]},
            "tooltip": {"mode": "multi", "sort": "desc"}
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                      "datasource": {"type": "influxdb", "uid": DS_UID}}]
    }
    return p

def text_md(content, w=24, h=1, x=0, y=0):
    return {
        "id": None, "type": "text", "title": "",
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "mode": "html", "content": content, "transparent": True
    }

panels = []
pid = 1
def nid():
    global pid; p = pid; pid += 1; return p

def header(title, y):
    return text_md(
        '<div style="border-left:4px solid #4fc3f7;padding-left:12px;margin:8px 0 4px;">'
        '<h3 style="color:#e0e0e0;margin:0;font-weight:500;">%s</h3></div>' % title,
        w=24, h=2, x=0, y=y)

y = 0

# ===== ROW 1: TOP STATS =====
y = 0
p = stat("Plants",
    'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>count()|>map(fn:(r)=>({r with _value:float(v:r._value)}))',
    unit="none", decimals=0, w=2, h=3, x=0, y=y, sparkline=False,
    steps=[{"color":"blue","value":None}])
p["id"] = nid(); panels.append(p)

p = stat("Active",
    'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>filter(fn:(r)=>r.status=="operational")|>group()|>count()|>map(fn:(r)=>({r with _value:float(v:r._value)}))',
    unit="none", decimals=0, w=2, h=3, x=2, y=y, sparkline=False,
    steps=[{"color":"green","value":None}])
p["id"] = nid(); panels.append(p)

p = stat("Alarms",
    'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>filter(fn:(r)=>r.status=="alarm")|>group()|>count()|>map(fn:(r)=>({r with _value:float(v:r._value)}))',
    unit="none", decimals=0, w=2, h=3, x=4, y=y, sparkline=False,
    steps=[{"color":"red","value":None}])
p["id"] = nid(); panels.append(p)

p = stat("Total Flow",
    'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>sum()',
    unit="none", decimals=1, w=3, h=3, x=6, y=y,
    steps=[{"color":"blue","value":None}])
p["id"] = nid(); panels.append(p)

p = stat("Efficiency",
    'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    unit="percent", decimals=1, w=3, h=3, x=9, y=y,
    steps=[{"color":"red","value":None},{"color":"#fb8c00","value":60},{"color":"green","value":80}])
p["id"] = nid(); panels.append(p)

p = stat("Compliance",
    'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    unit="percent", decimals=1, w=3, h=3, x=12, y=y,
    steps=[{"color":"red","value":None},{"color":"#fb8c00","value":70},{"color":"green","value":85}])
p["id"] = nid(); panels.append(p)

p = stat("Energy",
    'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="energy_kwh")|>group(columns:["plant_id"])|>last()|>group()|>sum()',
    unit="none", decimals=0, w=3, h=3, x=15, y=y,
    steps=[{"color":"purple","value":None}])
p["id"] = nid(); panels.append(p)

# Status bg
p = stat("Status",
    'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>group()|>count()|>map(fn:(r)=>({r with _value:float(v:r._value)}))',
    unit="none", decimals=0, w=4, h=3, x=18, y=y, sparkline=False,
    steps=[{"color":"semi-dark-green","value":None}])
p["id"] = nid(); p["fieldConfig"]["defaults"]["mappings"] = [
    {"type": 1, "options": {"5": {"text": "All Operational ✓", "color": "green"}}}
]
p["options"]["colorMode"] = "background"
p["options"]["graphMode"] = "none"
p["title"] = ""
# Remove the count query and use a static mapping
p["targets"][0]["query"] = 'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>count()|>map(fn:(r)=>({r with _value:float(v:r._value)}))'
p["fieldConfig"]["defaults"]["mappings"] = [{"type": 1, "options": {"5": {"text": "All 5 Operational ✓"}}}]
panels.append(p)

y += 3

# ===== ROW 2: COMPLIANCE KPIs =====
header("Effluent Compliance — Key Discharge Parameters", y); y += 2

compliance = [
    ("Effluent BOD", "effluent_bod", "mg/L", 1, [{"color":"green","value":None},{"color":"green","value":0},{"color":"#fb8c00","value":20},{"color":"red","value":30}]),
    ("Effluent COD", "effluent_cod", "mg/L", 0, [{"color":"green","value":None},{"color":"green","value":0},{"color":"#fb8c00","value":150},{"color":"red","value":250}]),
    ("Effluent TSS", "effluent_tss", "mg/L", 0, [{"color":"green","value":None},{"color":"green","value":0},{"color":"#fb8c00","value":30},{"color":"red","value":50}]),
    ("Efficient pH", "effluent_ph", "none", 1, [{"color":"red","value":None},{"color":"red","value":0},{"color":"red","value":5.5},{"color":"green","value":6.5},{"color":"green","value":8.0},{"color":"red","value":9.5}]),
]
for i, (label, field, unit, dec, steps) in enumerate(compliance):
    q = ('from(bucket:"sensor_data")|>range(start:-30m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="%s")'
         '|>group(columns:["plant_id"])|>last()|>group()|>mean()' % field)
    p = stat(label, q, unit=unit, decimals=dec, w=6, h=4, x=i*6, y=y,
             steps=steps, color_mode="background")
    p["id"] = nid(); panels.append(p)

y += 4

# ===== ROW 3: COMPLIANCE TRENDS =====
header("Effluent Trends — All Plants", y); y += 2

for i, (label, field, unit) in enumerate([
    ("BOD Trend", "effluent_bod", "mg/L"),
    ("COD Trend", "effluent_cod", "mg/L"),
    ("TSS Trend", "effluent_tss", "mg/L"),
]):
    q = ('from(bucket:"sensor_data")|>range(start:-2h)'
         '|>filter(fn:(r)=>r._measurement=="stp" and r._field=="%s")'
         '|>aggregateWindow(every:1m,fn:mean,createEmpty:false)'
         '|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")' % field)
    p = timeseries(label, q, w=8, h=6, x=i*8, y=y, unit=unit)
    p["id"] = nid(); panels.append(p)

y += 6

for i, (label, field, unit) in enumerate([
    ("pH Trend", "effluent_ph", "none"),
    ("Aeration DO", "aeration_do", "mg/L"),
    ("Ammonia NH₃-N", "effluent_nh3n", "mg/L"),
]):
    q = ('from(bucket:"sensor_data")|>range(start:-2h)'
         '|>filter(fn:(r)=>r._measurement=="stp" and r._field=="%s")'
         '|>aggregateWindow(every:1m,fn:mean,createEmpty:false)'
         '|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")' % field)
    p = timeseries(label, q, w=8, h=6, x=i*8, y=y, unit=unit)
    p["id"] = nid(); panels.append(p)

y += 6

# ===== ROW 4: PLANT PERFORMANCE =====
header("Plant Performance — Efficiency & Compliance", y); y += 2

# Efficiency gauge per plant
for i, (plant, label) in enumerate(zip(PLANTS, PLANT_LABELS)):
    q = ('from(bucket:"sensor_data")|>range(start:-10m)'
         '|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct" and r.plant_id=="%s")'
         '|>last()' % plant)
    p = {
        "id": nid(), "type": "gauge", "title": label,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": 5, "w": 3, "x": i*3, "y": y},
        "fieldConfig": {
            "defaults": {
                "unit": "percent", "decimals": 0,
                "color": {"mode": "thresholds"},
                "thresholds": {"mode": "absolute", "steps": [
                    {"color": "semi-dark-red", "value": None},
                    {"color": "semi-dark-orange", "value": 60},
                    {"color": "semi-dark-green", "value": 80}
                ]},
                "min": 0, "max": 100
            }, "overrides": []
        },
        "options": {
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "showThresholdLabels": False, "showThresholdMarkers": True,
            "orientation": "auto"
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": q,
                      "datasource": {"type": "influxdb", "uid": DS_UID}}]
    }
    panels.append(p)

# Compliance gauge per plant
for i, (plant, label) in enumerate(zip(PLANTS, PLANT_LABELS)):
    q = ('from(bucket:"sensor_data")|>range(start:-10m)'
         '|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score" and r.plant_id=="%s")'
         '|>last()' % plant)
    p = {
        "id": nid(), "type": "gauge", "title": label + " Compliance",
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": 5, "w": 3, "x": i*3 + 12, "y": y},
        "fieldConfig": {
            "defaults": {
                "unit": "percent", "decimals": 0,
                "color": {"mode": "thresholds"},
                "thresholds": {"mode": "absolute", "steps": [
                    {"color": "semi-dark-red", "value": None},
                    {"color": "semi-dark-orange", "value": 70},
                    {"color": "semi-dark-green", "value": 85}
                ]},
                "min": 0, "max": 100
            }, "overrides": []
        },
        "options": {
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "showThresholdLabels": False, "showThresholdMarkers": True,
            "orientation": "auto"
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": q,
                      "datasource": {"type": "influxdb", "uid": DS_UID}}]
    }
    panels.append(p)

y += 5

# ===== ROW 5: FLOW + ENERGY =====
header("Process & Energy Metrics", y); y += 2

q = ('from(bucket:"sensor_data")|>range(start:-2h)'
     '|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")'
     '|>aggregateWindow(every:1m,fn:mean,createEmpty:false)'
     '|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")')
p = timeseries("Flow Rate (MLD)", q, w=12, h=5, x=0, y=y, unit="none")
p["id"] = nid(); panels.append(p)

q = ('from(bucket:"sensor_data")|>range(start:-2h)'
     '|>filter(fn:(r)=>r._measurement=="stp" and r._field=="energy_kwh")'
     '|>aggregateWindow(every:1m,fn:mean,createEmpty:false)'
     '|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")')
p = timeseries("Energy Consumption (kWh)", q, w=12, h=5, x=12, y=y, unit="none")
p["id"] = nid(); panels.append(p)

y += 5

# ===== ROW 6: ALERTS =====
header("Alerts & Status Timeline", y); y += 2

q_state = ('from(bucket:"sensor_data")|>range(start:-2h)'
           '|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")'
           '|>keep(columns:["_time","_value","plant_id","status"])')
p = {
    "id": nid(), "type": "state-timeline",
    "title": "Plant Status Timeline",
    "datasource": {"type": "influxdb", "uid": DS_UID},
    "gridPos": {"h": 5, "w": 12, "x": 0, "y": y},
    "fieldConfig": {
        "defaults": {
            "color": {"mode": "thresholds"},
            "thresholds": {"mode": "absolute", "steps": [
                {"color": "#e53935", "value": None},
                {"color": "#fb8c00", "value": 0},
                {"color": "#43a047", "value": 80}
            ]}
        }, "overrides": []
    },
    "options": {"alignMode": "center", "mergeValues": True, "rowHeight": 0.9, "showLegend": True},
    "targets": [{"refId": "A", "rawQuery": True, "query": q_state,
                  "datasource": {"type": "influxdb", "uid": DS_UID}}]
}
panels.append(p)

# Alert count stat
q_alerts = ('from(bucket:"sensor_data")|>range(start:-2h)'
            '|>filter(fn:(r)=>r._measurement=="stp_alert")'
            '|>group(columns:["plant_id","severity","parameter"])|>count()'
            '|>group()|>sum()'
            '|>map(fn:(r)=>({r with _value:float(v:r._value)}))')
p = stat("Alerts (Last 2h)", q_alerts, unit="none", decimals=0, w=4, h=5, x=12, y=y,
         sparkline=False, steps=[{"color":"semi-dark-green","value":None},
                                  {"color":"semi-dark-orange","value":1},
                                  {"color":"semi-dark-red","value":10}])
p["id"] = nid(); panels.append(p)

# Recent alert text panel as a quick reference
alert_html = (
    '<div style="padding:8px;height:100%;display:flex;flex-direction:column;">'
    '<h4 style="margin:0 0 8px;color:#f44336;font-size:14px;">Active Thresholds</h4>'
    '<div style="font-size:12px;color:#888;flex:1;display:flex;flex-direction:column;gap:4px;">'
    '<div><span style="color:#ff5252;">●</span> BOD 〉30 mg/L</div>'
    '<div><span style="color:#ff5252;">●</span> COD 〉250 mg/L</div>'
    '<div><span style="color:#ff9800;">●</span> TSS 〉50 mg/L</div>'
    '<div><span style="color:#ff9800;">●</span> pH ∉ 6.0–9.0</div>'
    '<div><span style="color:#4caf50;">●</span> DO &lt;2.0 mg/L</div>'
    '<div><span style="color:#4caf50;">●</span> Eff. &lt;60%</div>'
    '<div style="margin-top:auto;border-top:1px solid #333;padding-top:6px;">'
    '<a href="http://localhost:8090/report?hours=24" target="_blank" '
    'style="color:#4fc3f7;text-decoration:none;font-size:13px;">📋 Full Report →</a></div></div></div>'
)
p = text_md(alert_html, w=8, h=5, x=16, y=y)
p["id"] = nid(); panels.append(p)

y += 5

# ===== FOOTER =====
p = text_md(
    '<div style="display:flex;justify-content:space-between;padding:4px 8px;'
    'border-top:1px solid #333;margin-top:4px;font-size:12px;color:#888;">'
    '<div><span style="color:#4caf50;">●</span> Pipeline: MQTT → Node-RED → InfluxDB → Grafana</div>'
    '<div><span style="color:#4fc3f7;">●</span> <a href="http://localhost:8090/" target="_blank" '
    'style="color:#4fc3f7;text-decoration:none;">CSV Export & Compliance Report</a></div>'
    '<div><span style="color:#4fc3f7;">●</span> 5 STP Plants</div>'
    '<div>STP Monitoring v2.0</div></div>',
    w=24, h=2, x=0, y=y)
p["id"] = nid(); panels.append(p)

y += 2

# ===== BUILD =====
dashboard = {
    "dashboard": {
        "__inputs": [],
        "__requires": [{"type": "grafana", "id": "grafana", "name": "Grafana", "version": "10.0.0"}],
        "annotations": {
            "list": [{
                "name": "STP Alerts",
                "type": "query",
                "datasource": {"type": "influxdb", "uid": DS_UID},
                "query": ('from(bucket:"sensor_data")'
                          '|>range(start:$timeRange.from,stop:$timeRange.to)'
                          '|>filter(fn:(r)=>r._measurement=="stp_alert")'
                          '|>filter(fn:(r)=>r._field=="value")'
                          '|>group(columns:["plant_id","severity","parameter"])'),
                "iconColor": "red", "enable": True, "showIn": 0, "showLine": False
            }]
        },
        "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1,
        "id": None, "links": [], "panels": panels,
        "refresh": "10s", "schemaVersion": 38, "style": "dark",
        "tags": ["stp", "iot", "water-treatment", "compliance"],
        "templating": {"list": []},
        "time": {"from": "now-2h", "to": "now"},
        "timepicker": {}, "timezone": "browser",
        "title": "STP Water Quality Monitoring",
        "description": "Real-time Sewage Treatment Plant monitoring — effluent compliance, plant performance, and process analytics",
        "version": 0
    }
}

output = json.dumps(dashboard, indent=2)
with open('/home/radxa/stp-dashboard-v2.json', 'w') as f:
    f.write(output)

print(f"Dashboard generated: {len(panels)} panels, {len(output)} bytes")
for p in panels:
    gp = p.get('gridPos', {})
    print(f"  [{p.get('type','?'):15s}] x={gp.get('x',0):2d} y={gp.get('y',0):2d} "
          f"w={gp.get('w',0):2d} h={gp.get('h',0):2d}  {p.get('title','')[:50]}")

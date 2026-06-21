#!/usr/bin/env python3
"""IIoT Machine Fleet Monitor - v2.1 - fixed headers, bigger, cleaner"""
import urllib.request, json, base64, sys

DS_UID = "afn8b91axntvkf"
BUCKET = "sensor_data"
MACHINES = [
    ("cnc-mill-01", "CNC Mill #1"),
    ("cnc-mill-02", "CNC Mill #2"),
    ("compressor-01", "Compressor #1"),
    ("injection-molder-01", "Inj. Molder #1"),
    ("pump-station-01", "Pump Station #1"),
]
MW = [5, 5, 5, 5, 4]  # machine block widths

panels = []
nid = 300
def nxt(): global nid; i = nid; nid += 1; return i

def section(title, y):
    panels.append({
        "id": nxt(), "type": "text", "transparent": True,
        "gridPos": {"h": 1.5, "w": 24, "x": 0, "y": y},
        "options": {
            "content": f'<div style="border-left:4px solid #4fc3f7;padding-left:12px;margin:4px 0;">'
                       f'<h3 style="color:#e0e0e0;margin:0;font-weight:500;font-size:16px;">{title}</h3></div>',
            "mode": "html"
        }
    })

def stat_panel(title, query, unit, dec, x, y, w, h, steps, color_mode="background", text_mode="auto", sparkline=True):
    panels.append({
        "id": nxt(), "type": "stat", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {
            "unit": unit, "decimals": dec,
            "color": {"mode": "thresholds"},
            "thresholds": {"mode": "absolute", "steps": steps},
            "mappings": [], "min": 0
        }, "overrides": []},
        "options": {
            "colorMode": color_mode, "graphMode": "sparkline" if sparkline else "none",
            "justifyMode": "auto", "orientation": "auto",
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "textMode": text_mode
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                     "datasource": {"type": "influxdb", "uid": DS_UID}}]
    })

def ts_panel(title, query, x, y, w, h, unit):
    panels.append({
        "id": nxt(), "type": "timeseries", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {
            "unit": unit, "decimals": 1,
            "color": {"mode": "palette-classic"},
            "custom": {
                "lineInterpolation": "smooth", "lineWidth": 2,
                "fillOpacity": 12, "gradientMode": "opacity",
                "showPoints": "never", "spanNulls": True,
                "stacking": {"mode": "none", "group": "A"},
                "axisPlacement": "auto", "axisLabel": "", "axisWidth": 80
            },
            "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}]}, "min": 0
        }, "overrides": []},
        "options": {
            "legend": {"displayMode": "list", "placement": "bottom", "showLegend": True, "calcs": []},
            "tooltip": {"mode": "multi", "sort": "desc"}
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                     "datasource": {"type": "influxdb", "uid": DS_UID}}]
    })

# ============ SECTION 1: FLEET OVERVIEW ============
y = 0
section("\u2699 Fleet Overview", y); y += 1.5

stat_panel("Total Machines",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 0, y, 3, 4, [{"color":"blue","value":None}])
stat_panel("Running",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>filter(fn:(r)=>r.status=="running")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 3, y, 3, 4, [{"color":"green","value":None}])
stat_panel("Idle",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>filter(fn:(r)=>r.status=="idle")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 6, y, 3, 4, [{"color":"orange","value":None}])
stat_panel("Alarm",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>filter(fn:(r)=>r.status=="alarm")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 9, y, 3, 4, [{"color":"red","value":None}])
stat_panel("Avg Temp",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>group()|>mean()',
    "celsius", 1, 12, y, 3, 4, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":60},{"color":"red","value":80}])
stat_panel("Total Power",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="power_kw")|>group(columns:["machine_id"])|>last()|>group()|>sum()',
    "kW", 1, 15, y, 3, 4, [{"color":"purple","value":None}])
stat_panel("Avg Load",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="load_percent")|>group(columns:["machine_id"])|>last()|>group()|>mean()',
    "percent", 1, 18, y, 6, 4, [{"color":"red","value":None},{"color":"orange","value":0},{"color":"green","value":10},{"color":"green","value":85},{"color":"orange","value":95}])
y += 4

# ============ SECTION 2: STATUS TIMELINE ============
section("\u23f1 Machine Status Timeline", y); y += 1.5

state_q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature" and r.machine_id=~/.+/)|>last()'
           f'|>map(fn:(r)=>({{r with _value: if r.status=="running" then 1.0 else if r.status=="startup" then 2.0 '
           f'else if r.status=="idle" then 3.0 else if r.status=="alarm" then 4.0 else if r.status=="maintenance" then 5.0 else 0.0}}))')
panels.append({
    "id": nxt(), "type": "state-timeline", "title": "",
    "datasource": {"type": "influxdb", "uid": DS_UID},
    "gridPos": {"h": 7, "w": 24, "x": 0, "y": y},
    "fieldConfig": {"defaults": {
        "color": {"mode": "thresholds"},
        "thresholds": {"mode": "absolute", "steps": [
            {"color":"text","value":None},
            {"color":"#00e676","value":1},
            {"color":"#69f0ae","value":2},
            {"color":"#ffab40","value":3},
            {"color":"#ff5252","value":4},
            {"color":"#ce93d8","value":5}
        ]}
    }, "overrides": []},
    "options": {"alignMode": "center", "mergeValues": True, "rowHeight": 0.9, "showLegend": True,
                "legend": {"displayMode": "list", "placement": "bottom"}},
    "targets": [{"refId": "A", "rawQuery": True, "query": state_q,
                 "datasource": {"type": "influxdb", "uid": DS_UID}}]
})
y += 7

# ============ SECTION 3: PER-MACHINE METRICS ============
section("\U0001f4ca Per-Machine Live Values", y); y += 1.5

# Machine headers on their own row (y)
mx = 0
for mi, (mk, ml) in enumerate(MACHINES):
    mw = MW[mi]
    panels.append({
        "id": nxt(), "type": "text", "transparent": True, "title": ml,
        "gridPos": {"h": 1, "w": mw, "x": mx, "y": y},
        "options": {
            "content": f'<div style="text-align:center;font-weight:700;color:#4fc3f7;font-size:15px;'
                       f'background:#1a2332;padding:10px 0;border-radius:4px;">\u2699 {ml}</div>',
            "mode": "html"
        }
    })
    mx += mw
y += 1  # headers row done

# Stats rows - 4 rows (Temp, Vib, RPM, Power) × 5 machines
MEASURE = [
    ("temperature", "celsius", "Temp (\u00b0C)", 1, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":60},{"color":"red","value":80}]),
    ("vibration", "mm/s", "Vib (mm/s)", 2, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":2},{"color":"red","value":5}]),
    ("rpm", "none", "RPM", 0, [{"color":"green","value":None}]),
    ("power_kw", "kW", "Power (kW)", 1, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":2},{"color":"red","value":5}]),
]

for fi, (field, unit, label, dec, steps) in enumerate(MEASURE):
    mx = 0
    for mi, (mk, ml) in enumerate(MACHINES):
        mw = MW[mi]
        q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" '
             f'and r.machine_id=="{mk}" and r._field=="{field}")|>last()')
        stat_panel(label, q, unit, dec, mx, y, mw, 3, steps)
        mx += mw
    y += 3

# ============ SECTION 4: TREND CHARTS ============
section("\U0001f4c8 Trend Charts (click & drag to zoom, hover for values)", y); y += 1.5

def pivot_q(field):
    return (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="{field}")'
            f'|>aggregateWindow(every:1m,fn:mean,createEmpty:false)'
            f'|>pivot(rowKey:["_time"],columnKey:["machine_id"],valueColumn:"_value")')

TS = [
    ("Temperature (\u00b0C)", pivot_q("temperature"), 12, 7, "celsius"),
    ("Vibration (mm/s)", pivot_q("vibration"), 12, 7, "mm/s"),
    ("RPM", pivot_q("rpm"), 12, 7, "none"),
    ("Power (kW)", pivot_q("power_kw"), 12, 7, "kW"),
    ("Pressure (bar)", pivot_q("pressure"), 12, 7, "bar"),
    ("Load %", pivot_q("load_percent"), 12, 7, "percent"),
    ("Energy (kWh)", pivot_q("energy_kwh"), 24, 7, "kWh"),
]
for title, q, w, h, unit in TS:
    ts_panel(title, q, 0, y, w, h, unit)
    y += h

# ============ FOOTER ============
panels.append({
    "id": nxt(), "type": "text", "transparent": True, "title": "",
    "gridPos": {"h": 1.5, "w": 24, "x": 0, "y": y},
    "options": {
        "content": '<div style="display:flex;justify-content:space-between;padding:8px 12px;'
                   'border-top:1px solid #333;margin-top:8px;font-size:12px;color:#888;">'
                   '<div><span style="color:#4caf50;">\u25cf</span> MQTT \u2192 Node-RED \u2192 InfluxDB \u2192 Grafana</div>'
                   '<div><span style="color:#4fc3f7;">\u25cf</span> 5 Machines \u2022 7 Metrics \u2022 Auto-refresh 30s</div>'
                   '<div>IIoT Fleet Monitor v2.1</div></div>',
        "mode": "html"
    }
})

# ============ BUILD & DEPLOY ============
dashboard = {
    "__inputs": [], "__requires": [{"type":"grafana","id":"grafana","name":"Grafana","version":"10.0.0"}],
    "annotations": {"list": []}, "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1,
    "links": [], "panels": panels, "refresh": "30s", "schemaVersion": 38, "style": "dark",
    "tags": ["iiot", "machine-monitoring", "fleet"],
    "templating": {"list": []}, "time": {"from": "now-6h", "to": "now"}, "timepicker": {},
    "timezone": "browser",
    "title": "IIoT Machine Fleet Monitor",
    "description": "Real-time Industrial Machine Fleet Monitoring",
    "uid": "iot-fleet-monitor", "version": 0
}

# Validate grid
from collections import defaultdict
grid = defaultdict(list)
for p in panels:
    gp = p['gridPos']
    x, yp, w, h = int(gp['x']), int(gp['y']), int(gp['w']), int(gp['h'])
    for row in range(yp, yp + h):
        for col in range(x, x + w):
            grid[(row, col)].append(p.get('title','')[:20])
issues = [(pos, cells) for pos, cells in grid.items() if len(cells) > 1]
print(f"Panels: {len(panels)}")
for p in panels:
    gp = p['gridPos']
    print(f"  [{p.get('type','?'):14s}] x={gp['x']:2d} y={gp['y']:3.0f} w={gp['w']:2d} h={gp['h']:3.0f}  {p.get('title','')[:50]}")
print(f"\nOverlaps: {'NO' if not issues else str(len(issues)) + ' issues - ' + str(issues[:5])}")

# Deploy
creds = base64.b64encode(b"admin:admin").decode()
headers = {'Authorization': f'Basic {creds}', 'Content-Type': 'application/json'}
try:
    req = urllib.request.Request('http://localhost:3000/api/dashboards/uid/iot-fleet-monitor', headers=headers, method='DELETE')
    urllib.request.urlopen(req)
except: pass

req = urllib.request.Request('http://localhost:3000/api/dashboards/db',
    data=json.dumps({"dashboard": dashboard, "overwrite": True, "message": "Fleet v2.1"}).encode(), headers=headers)
try:
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        print(f"Deployed: {result.get('status','')} {result.get('url','')}")
except Exception as e:
    err = e.read().decode()[:500] if hasattr(e, 'read') else str(e)
    print(f"Error: {err}")

#!/usr/bin/env python3
"""IIoT Machine Fleet Monitor - v2 - Big, clean, no JSON in legends"""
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

panels = []
nid = 200
def nxt():
    global nid; i = nid; nid += 1; return i

def header_text(title, y):
    panels.append({
        "id": nxt(), "type": "text", "title": "", "transparent": True,
        "gridPos": {"h": 1.5, "w": 24, "x": 0, "y": y},
        "options": {
            "content": f'<div style="border-left:4px solid #4fc3f7;padding-left:12px;margin:4px 0;">'
                       f'<h3 style="color:#e0e0e0;margin:0;font-weight:500;font-size:16px;">{title}</h3></div>',
            "mode": "html"
        }
    })

def stat_panel(title, query, unit, decimals, x, y, w, h, steps, color_mode="background", text_mode="auto"):
    panels.append({
        "id": nxt(), "type": "stat", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {
            "unit": unit, "decimals": decimals,
            "color": {"mode": "thresholds"},
            "thresholds": {"mode": "absolute", "steps": steps},
            "mappings": [], "min": 0
        }, "overrides": []},
        "options": {
            "colorMode": color_mode,
            "graphMode": "sparkline",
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
            "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}]},
            "min": 0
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
header_text("\u2699 Fleet Overview", y); y += 1.5

# Top row: 7 stat panels (w=3 each, 7*3=21, 3 spare)
stat_panel("Total Machines",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 0, y, 3, 4,
    [{"color":"blue","value":None}])
stat_panel("Running",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>filter(fn:(r)=>r.status=="running")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 3, y, 3, 4,
    [{"color":"green","value":None}])
stat_panel("Idle",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>filter(fn:(r)=>r.status=="idle")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 6, y, 3, 4,
    [{"color":"orange","value":None}])
stat_panel("Alarm \u26a0",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>filter(fn:(r)=>r.status=="alarm")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 9, y, 3, 4,
    [{"color":"red","value":None}])
stat_panel("Avg Temp",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>group(columns:["machine_id"])|>last()|>group()|>mean()',
    "celsius", 1, 12, y, 3, 4,
    [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":60},{"color":"red","value":80}])
stat_panel("Total Power",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="power_kw")|>group(columns:["machine_id"])|>last()|>group()|>sum()',
    "kW", 1, 15, y, 3, 4,
    [{"color":"purple","value":None}])
stat_panel("Avg Load",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="load_percent")|>group(columns:["machine_id"])|>last()|>group()|>mean()',
    "percent", 1, 18, y, 6, 4,
    [{"color":"red","value":None},{"color":"orange","value":0},{"color":"green","value":10},{"color":"green","value":85},{"color":"orange","value":95}])
y += 4

# ============ SECTION 2: STATUS TIMELINE ============
header_text("\u23f1 Machine Status Timeline", y); y += 1.5

state_q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")'
           f'|>map(fn:(r)=>({{r with _value: if r.status=="running" then 1.0 else if r.status=="startup" then 2.0 '
           f'else if r.status=="idle" then 3.0 else if r.status=="alarm" then 4.0 else if r.status=="maintenance" then 5.0 else 0.0}}))')
panels.append({
    "id": nxt(), "type": "state-timeline",
    "title": "",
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
header_text("\U0001f4ca Per-Machine Live Values", y); y += 1.5

# Layout: 5 machines, each with 4 metrics (Temp, Vib, RPM, Power) stacked vertically
# Machine width: 4 machines at w=5, 1 at w=4 (5+5+5+5+4=24)
MW = [5, 5, 5, 5, 4]

MEASURE_STEPS = [
    ("temperature", "celsius", [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":60},{"color":"red","value":80}]),
    ("vibration", "mm/s", [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":2},{"color":"red","value":5}]),
    ("rpm", "none", [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":1000},{"color":"red","value":3000}]),
    ("power_kw", "kW", [{"color":"green","value":None}]),
]

mx = 0
for mi, (mk, ml) in enumerate(MACHINES):
    mw = MW[mi]
    # Machine header label
    panels.append({
        "id": nxt(), "type": "text", "title": "", "transparent": True,
        "gridPos": {"h": 1, "w": mw, "x": mx, "y": y},
        "options": {
            "content": f'<div style="text-align:center;font-weight:600;color:#4fc3f7;font-size:14px;'
                       f'background:#1a2332;padding:6px 0;border-radius:4px;">{ml}</div>',
            "mode": "html"
        }
    })
    my = y + 1
    for fi, (field, unit, steps) in enumerate(MEASURE_STEPS):
        q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" '
             f'and r.machine_id=="{mk}" and r._field=="{field}")|>last()')
        # Short label
        label = {"temperature":"Temp","vibration":"Vib","rpm":"RPM","power_kw":"kW"}[field]
        stat_panel(label, q, unit, 1 if field != "rpm" else 0, mx, my, mw, 3, steps)
        my += 3
    mx += mw
y = my

# ============ SECTION 4: TREND CHARTS (PIVOT - CLEAN NAMES) ============
header_text("\U0001f4c8 Trend Charts (click & drag to zoom)", y); y += 1.5

def pivot_ts_field(field):
    return (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="{field}")'
            f'|>aggregateWindow(every:1m,fn:mean,createEmpty:false)'
            f'|>pivot(rowKey:["_time"],columnKey:["machine_id"],valueColumn:"_value")')

ts_metrics = [
    ("Temperature (\u00b0C)", pivot_ts_field("temperature"), 12, 7, "celsius"),
    ("Vibration (mm/s)", pivot_ts_field("vibration"), 12, 7, "mm/s"),
    ("RPM", pivot_ts_field("rpm"), 12, 7, "none"),
    ("Power (kW)", pivot_ts_field("power_kw"), 12, 7, "kW"),
    ("Pressure (bar)", pivot_ts_field("pressure"), 12, 7, "bar"),
    ("Load %", pivot_ts_field("load_percent"), 12, 7, "percent"),
    ("Energy (kWh)", pivot_ts_field("energy_kwh"), 24, 7, "kWh"),
]

for title, q, w, h, unit in ts_metrics:
    ts_panel(title, q, 0, y, w, h, unit)
    y += h

# ============ FOOTER ============
panels.append({
    "id": nxt(), "type": "text", "title": "", "transparent": True,
    "gridPos": {"h": 2, "w": 24, "x": 0, "y": y},
    "options": {
        "content": '<div style="display:flex;justify-content:space-between;padding:8px 12px;'
                   'border-top:1px solid #333;margin-top:8px;font-size:12px;color:#888;">'
                   '<div><span style="color:#4caf50;">\u25cf</span> MQTT \u2192 Node-RED \u2192 InfluxDB \u2192 Grafana</div>'
                   '<div><span style="color:#4fc3f7;">\u25cf</span> 5 Machines \u2022 7 Metrics \u2022 Auto-refresh 30s</div>'
                   '<div>IIoT Fleet Monitor v2.0</div></div>',
        "mode": "html"
    }
})

# ============ BUILD ============
dashboard = {
    "__inputs": [], "__requires": [{"type":"grafana","id":"grafana","name":"Grafana","version":"10.0.0"}],
    "annotations": {"list": []}, "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1,
    "links": [], "panels": panels, "refresh": "30s", "schemaVersion": 38, "style": "dark",
    "tags": ["iiot", "machine-monitoring", "fleet"],
    "templating": {"list": []},
    "time": {"from": "now-6h", "to": "now"},
    "timepicker": {}, "timezone": "browser",
    "title": "IIoT Machine Fleet Monitor",
    "description": "Real-time Industrial Machine Fleet Monitoring",
    "uid": "iot-fleet-monitor",
    "version": 0
}

# Print layout
print(f"Panels: {len(panels)}")
for p in panels:
    gp = p['gridPos']
    t = p.get('type','?').ljust(14)
    print(f"  [{t}] x={gp['x']:2d} y={gp['y']:4.0f} w={gp['w']:2d} h={gp['h']:4.0f}  {p.get('title','')[:50]}")

# Check overlaps
from collections import defaultdict
grid = defaultdict(list)
for p in panels:
    gp = p['gridPos']
    x, yp, w, h = int(gp['x']), int(gp['y']), int(gp['w']), int(gp['h'])
    for row in range(yp, yp + h):
        for col in range(x, x + w):
            grid[(row, col)].append(p.get('title','')[:20])
issues = [(pos, cells) for pos, cells in grid.items() if len(cells) > 1]
if issues:
    print(f"\n\u26a0 Overlap issues: {len(issues)} cells")
    for pos, cells in issues[:10]:
        print(f"  Cell {pos}: {cells}")
else:
    print(f"\n\u2713 No overlaps detected")

# Deploy
creds = base64.b64encode(b"admin:admin").decode()
headers = {'Authorization': f'Basic {creds}', 'Content-Type': 'application/json'}

# Delete old
try:
    req = urllib.request.Request('http://localhost:3000/api/dashboards/uid/iot-fleet-monitor', headers=headers, method='DELETE')
    with urllib.request.urlopen(req) as r:
        print(f"Deleted old: {r.read().decode()[:80]}")
except:
    pass

# Create
req = urllib.request.Request('http://localhost:3000/api/dashboards/db',
    data=json.dumps({"dashboard": dashboard, "overwrite": True, "message": "Fleet v2 - clean redesign"}).encode(),
    headers=headers)
try:
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        print(f"Created: {result.get('status','')} {result.get('url','')}")
except Exception as e:
    err = e.read().decode()[:500] if hasattr(e, 'read') else str(e)
    print(f"Error: {err}")
    sys.exit(1)

# Verify data
test_q = {"queries": [{
    "datasource": {"type": "influxdb", "uid": DS_UID},
    "query": f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="machine" and r._field=="temperature")|>aggregateWindow(every:1m,fn:mean,createEmpty:false)|>pivot(rowKey:["_time"],columnKey:["machine_id"],valueColumn:"_value")|>last()',
    "rawQuery": True
}]}
req2 = urllib.request.Request('http://localhost:3000/api/ds/query', data=json.dumps(test_q).encode(), headers=headers)
try:
    with urllib.request.urlopen(req2) as r:
        r2 = json.loads(r.read())
        frames = r2.get('results',{}).get('A',{}).get('frames',[])
        if frames:
            print(f"Data OK: {frames[0].get('schema',{}).get('fields',[{}])[0].get('name','?')} + {len(frames[0].get('data',{}).get('values',[]))} cols")
        else:
            print("No frames in response")
except Exception as e:
    print(f"Data verify: {e}")

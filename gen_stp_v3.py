#!/usr/bin/env python3
"""STP Water Quality Monitoring - v3 - BIG panels, NO JSON, clean layout"""
import urllib.request, json, base64, sys
from collections import defaultdict

DS_UID = "afn8b91axntvkf"
BUCKET = "sensor_data"
PLANTS = [
    ("stp-south-01", "South Zone"),
    ("stp-north-01", "North Zone"),
    ("stp-east-01", "East Zone"),
    ("stp-west-01", "West Zone"),
    ("stp-newcity-01", "New City"),
]

panels = []
nid = 500
def nxt(): global nid; i = nid; nid += 1; return i

def section_heading(title, y):
    panels.append({
        "id": nxt(), "type": "text", "title": "", "transparent": True,
        "gridPos": {"h": 1.5, "w": 24, "x": 0, "y": y},
        "options": {
            "content": f'<div style="border-left:4px solid #00e676;padding-left:12px;margin:4px 0;">'
                       f'<h3 style="color:#e0e0e0;margin:0;font-weight:600;font-size:18px;">{title}</h3></div>',
            "mode": "html"
        }
    })

def make_stat(title, query, unit, decimals, x, y, w, h, steps):
    """BIG stat panel with background color."""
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
            "colorMode": "background", "graphMode": "none",
            "justifyMode": "auto", "orientation": "auto",
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "textMode": "auto"
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                     "datasource": {"type": "influxdb", "uid": DS_UID}}]
    })

def make_gauge(title, query, x, y, w, h, min_v=0, max_v=100, steps=None, dec=0):
    """BIG gauge panel with threshold labels."""
    steps = steps or [{"color":"green","value":None}]
    panels.append({
        "id": nxt(), "type": "gauge", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {
            "unit": "percent", "decimals": dec,
            "color": {"mode": "thresholds"},
            "thresholds": {"mode": "absolute", "steps": steps},
            "min": min_v, "max": max_v
        }, "overrides": []},
        "options": {
            "orientation": "auto",
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "showThresholdLabels": True,
            "showThresholdMarkers": True
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                     "datasource": {"type": "influxdb", "uid": DS_UID}}]
    })

def make_ts(title, query, x, y, w, h, unit):
    """Timeseries panel with NO legend (clean look, no JSON metadata)."""
    panels.append({
        "id": nxt(), "type": "timeseries", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {
            "unit": unit, "decimals": 1,
            "color": {"mode": "palette-classic"},
            "custom": {
                "lineInterpolation": "smooth", "lineWidth": 3,
                "fillOpacity": 18, "gradientMode": "opacity",
                "showPoints": "never", "spanNulls": True,
                "stacking": {"mode": "none", "group": "A"},
                "axisPlacement": "auto", "axisLabel": "", "axisWidth": 80
            },
            "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}]},
            "min": 0
        }, "overrides": []},
        "options": {
            "legend": {"displayMode": "hidden", "placement": "bottom", "showLegend": False},
            "tooltip": {"mode": "multi", "sort": "desc"}
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                     "datasource": {"type": "influxdb", "uid": DS_UID}}]
    })

def std_q(field, measurement="stp", every="1m"):
    """Standard query — simple, reliable, works with Grafana."""
    return (f'from(bucket:"{BUCKET}")|>range(start:-6h)'
            f'|>filter(fn:(r)=>r._measurement=="{measurement}" and r._field=="{field}")'
            f'|>aggregateWindow(every:{every},fn:mean,createEmpty:false)')

# ============ SECTION 1: FLEET OVERVIEW ============
y = 0
section_heading("STP Fleet Overview", y); y += 1.5

make_stat("Plants",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 0, y, 3, 5, [{"color":"blue","value":None}])
make_stat("Active",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>filter(fn:(r)=>r.status=="operational")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 3, y, 2, 5, [{"color":"green","value":None}])
make_stat("Alerts",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>filter(fn:(r)=>r.status=="alarm")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 5, y, 2, 5, [{"color":"red","value":None}])
make_stat("Total Flow",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>sum()',
    "mld", 2, 7, y, 3, 5, [{"color":"green","value":None}])
make_stat("Avg Efficiency",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "percent", 1, 10, y, 3, 5, [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":60},{"color":"green","value":80}])
make_stat("Compliance",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "percent", 1, 13, y, 3, 5, [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":70},{"color":"green","value":90}])
make_stat("Total Energy",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="energy_kwh")|>group(columns:["plant_id"])|>last()|>group()|>sum()',
    "kWh", 0, 16, y, 4, 5, [{"color":"purple","value":None}])
make_gauge("Compliance Score",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    20, y, 4, 5, 0, 100,
    [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":60},{"color":"green","value":80}], 0)
y += 5

# ============ SECTION 2: EFFLUENT PARAMETERS ============
section_heading("Effluent Quality Parameters — Avg Across Plants", y); y += 1.5

make_stat("BOD (mg/L)",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_bod")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mg/L", 1, 0, y, 6, 5, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":20},{"color":"red","value":30}])
make_stat("COD (mg/L)",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_cod")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mg/L", 0, 6, y, 6, 5, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":100},{"color":"red","value":250}])
make_stat("TSS (mg/L)",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_tss")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mg/L", 1, 12, y, 6, 5, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":30},{"color":"red","value":50}])
make_stat("pH",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_ph")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "none", 1, 18, y, 6, 5, [{"color":"red","value":None},{"color":"red","value":0},{"color":"red","value":6},{"color":"green","value":6.5},{"color":"green","value":7.5},{"color":"red","value":8.5}])
y += 5

# ============ SECTION 3: TREND CHARTS (NO LEGEND = NO JSON) ============
section_heading("Parameter Trends (hover for values, no legend clutter)", y); y += 1.5

make_ts("BOD (mg/L)", std_q("effluent_bod"), 0, y, 8, 8, "mg/L")
make_ts("COD (mg/L)", std_q("effluent_cod"), 8, y, 8, 8, "mg/L")
make_ts("TSS (mg/L)", std_q("effluent_tss"), 16, y, 8, 8, "mg/L")
y += 8

make_ts("pH Level", std_q("effluent_ph"), 0, y, 8, 8, "none")
make_ts("Dissolved Oxygen (mg/L)", std_q("effluent_do"), 8, y, 8, 8, "mg/L")
make_ts("NH\u2083-N (mg/L)", std_q("effluent_nh3n"), 16, y, 8, 8, "mg/L")
y += 8

# ============ SECTION 4: GAUGES (BIG!) ============
section_heading("Plant Performance Gauges", y); y += 1.5

# Efficiency gauges - 5 across, each BIG
for pi, (pk, pl) in enumerate(PLANTS):
    q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct" and r.plant_id=="{pk}")|>last()')
    make_gauge(f"{pl}\nEfficiency", q, pi*5, y, 5, 7, 0, 100,
        [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":60},{"color":"green","value":80}], 0)
y += 7

# Compliance gauges - 5 across
for pi, (pk, pl) in enumerate(PLANTS):
    q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score" and r.plant_id=="{pk}")|>last()')
    make_gauge(f"{pl}\nCompliance", q, pi*5, y, 5, 7, 0, 100,
        [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":70},{"color":"green","value":90}], 0)
y += 7

# ============ SECTION 5: FLOW & ENERGY ============
section_heading("Flow & Energy Trends", y); y += 1.5

make_ts("Flow Rate (MLD)", std_q("flow_mld"), 0, y, 12, 8, "mld")
make_ts("Energy (kWh)", std_q("energy_kwh"), 12, y, 12, 8, "kWh")
y += 8

# Status timeline
state_q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>last()'
           f'|>map(fn:(r)=>({{r with _value: if r.status=="operational" then 1.0 else if r.status=="alarm" then 4.0 else if r.status=="maintenance" then 5.0 else 0.0}}))')
panels.append({
    "id": nxt(), "type": "state-timeline", "title": "Plant Status Timeline",
    "datasource": {"type": "influxdb", "uid": DS_UID},
    "gridPos": {"h": 6, "w": 16, "x": 0, "y": y},
    "fieldConfig": {"defaults": {
        "color": {"mode": "thresholds"},
        "thresholds": {"mode": "absolute", "steps": [
            {"color":"text","value":None},
            {"color":"#00e676","value":1},
            {"color":"#ff5252","value":4},
            {"color":"#ce93d8","value":5}
        ]}
    }, "overrides": []},
    "options": {"alignMode": "center", "mergeValues": True, "rowHeight": 0.9, "showLegend": True,
                "legend": {"displayMode": "list", "placement": "bottom"}},
    "targets": [{"refId": "A", "rawQuery": True, "query": state_q,
                 "datasource": {"type": "influxdb", "uid": DS_UID}}]
})
make_stat("Alerts (24h)",
    f'from(bucket:"{BUCKET}")|>range(start:-24h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>filter(fn:(r)=>r.status=="alarm")|>group(columns:["plant_id"])|>distinct(column:"plant_id")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 16, y, 4, 6, [{"color":"green","value":None},{"color":"orange","value":1},{"color":"red","value":3}])
# Legend card
panels.append({
    "id": nxt(), "type": "text", "transparent": True, "title": "",
    "gridPos": {"h": 6, "w": 4, "x": 20, "y": y},
    "options": {
        "content": '<div style="padding:8px;height:100%;display:flex;flex-direction:column;justify-content:center;background:#1a2332;border-radius:4px;">'
                   '<div style="font-size:14px;color:#aaa;font-weight:600;margin-bottom:10px;">Status Key</div>'
                   '<div style="display:flex;flex-direction:column;gap:6px;font-size:13px;">'
                   '<div><span style="color:#00e676;">\u25cf</span> Operational</div>'
                   '<div><span style="color:#ff5252;">\u25cf</span> Alarm</div>'
                   '<div><span style="color:#ce93d8;">\u25cf</span> Maintenance</div>'
                   '</div>'
                   '<div style="margin-top:14px;font-size:12px;color:#666;border-top:1px solid #333;padding-top:8px;">'
                   'Export: <code>:8090/export</code><br>Report: <code>:8090/report</code></div></div>',
        "mode": "html"
    }
})
y += 6

# Footer
panels.append({
    "id": nxt(), "type": "text", "transparent": True, "title": "",
    "gridPos": {"h": 1.5, "w": 24, "x": 0, "y": y},
    "options": {
        "content": '<div style="display:flex;justify-content:space-between;padding:8px 12px;'
                   'border-top:1px solid #333;margin-top:8px;font-size:13px;color:#888;">'
                   '<div><span style="color:#00e676;">\u25cf</span> MQTT \u2192 Node-RED \u2192 InfluxDB \u2192 Grafana</div>'
                   '<div><span style="color:#4fc3f7;">\u25cf</span> 5 Plants \u2022 Auto-refresh 30s \u2022 6h window</div>'
                   '<div>STP Monitor v3.0</div></div>',
        "mode": "html"
    }
})

# ============ BUILD & DEPLOY ============
dashboard = {
    "__inputs": [], "__requires": [{"type":"grafana","id":"grafana","name":"Grafana","version":"10.0.0"}],
    "annotations": {"list": []}, "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1,
    "links": [], "panels": panels, "refresh": "30s", "schemaVersion": 38, "style": "dark",
    "tags": ["stp", "water-quality", "wastewater"],
    "templating": {"list": []},
    "time": {"from": "now-6h", "to": "now"}, "timepicker": {}, "timezone": "browser",
    "title": "STP Water Quality Monitoring",
    "description": "Real-time Sewage Treatment Plant Water Quality Monitoring",
    "uid": "stp-water-quality-monitor", "version": 0
}

# Validate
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
print(f"Overlaps: {'NO' if not issues else str(len(issues))}")

# Deploy without delete
creds = base64.b64encode(b"admin:admin").decode()
headers = {'Authorization': f'Basic {creds}', 'Content-Type': 'application/json'}
req = urllib.request.Request('http://localhost:3000/api/dashboards/db',
    data=json.dumps({"dashboard": dashboard, "overwrite": True, "message": "STP v3 - BIG panels, no legend JSON"}).encode(),
    headers=headers)
try:
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        print(f"\nDeployed: {result.get('status','')} {result.get('url','')}")
except Exception as e:
    err = e.read().decode()[:500] if hasattr(e, 'read') else str(e)
    print(f"Error: {err}")

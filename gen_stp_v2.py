#!/usr/bin/env python3
"""STP Water Quality Monitoring - v2 - Big gauges, clean legends, modern look"""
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

def section(title, y, icon=""):
    panels.append({
        "id": nxt(), "type": "text", "title": "", "transparent": True,
        "gridPos": {"h": 1.5, "w": 24, "x": 0, "y": y},
        "options": {
            "content": f'<div style="border-left:4px solid #00e676;padding-left:12px;margin:4px 0;">'
                       f'<h3 style="color:#e0e0e0;margin:0;font-weight:500;font-size:16px;">{icon} {title}</h3></div>',
            "mode": "html"
        }
    })

def stat_p(title, query, unit, dec, x, y, w, h, steps, color_mode="background", text_mode="auto", decimals=None):
    d = decimals if decimals is not None else dec
    panels.append({
        "id": nxt(), "type": "stat", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {
            "unit": unit, "decimals": d,
            "color": {"mode": "thresholds"},
            "thresholds": {"mode": "absolute", "steps": steps},
            "mappings": [], "min": 0
        }, "overrides": []},
        "options": {
            "colorMode": color_mode, "graphMode": "sparkline",
            "justifyMode": "auto", "orientation": "auto",
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "textMode": text_mode
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                     "datasource": {"type": "influxdb", "uid": DS_UID}}]
    })

def gauge_p(title, query, x, y, w, h, unit="percent", min_v=0, max_v=100, steps=None, dec=0):
    steps = steps or [{"color":"green","value":None}]
    panels.append({
        "id": nxt(), "type": "gauge", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {
            "unit": unit, "decimals": dec,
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

def ts_p(title, query, x, y, w, h, unit, legend="list"):
    panels.append({
        "id": nxt(), "type": "timeseries", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {
            "unit": unit, "decimals": 1,
            "color": {"mode": "palette-classic"},
            "custom": {
                "lineInterpolation": "smooth", "lineWidth": 2,
                "fillOpacity": 15, "gradientMode": "opacity",
                "showPoints": "never", "spanNulls": True,
                "stacking": {"mode": "none", "group": "A"},
                "axisPlacement": "auto", "axisLabel": "", "axisWidth": 80
            },
            "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}]}, "min": 0
        }, "overrides": []},
        "options": {
            "legend": {"displayMode": legend, "placement": "bottom", "showLegend": True, "calcs": []},
            "tooltip": {"mode": "multi", "sort": "desc"}
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                     "datasource": {"type": "influxdb", "uid": DS_UID}}]
    })

def pivot_q(field, measurement="stp", every="1m", group_col="plant_id"):
    return (f'from(bucket:"{BUCKET}")|>range(start:-6h)'
            f'|>filter(fn:(r)=>r._measurement=="{measurement}" and r._field=="{field}")'
            f'|>aggregateWindow(every:{every},fn:mean,createEmpty:false)'
            f'|>pivot(rowKey:["_time"],columnKey:["{group_col}"],valueColumn:"_value")')

# ===== ROW 0: TOP OVERVIEW STATS =====
y = 0
section("\U0001f30a STP Fleet Overview", y, ""); y += 1.5

stat_p("Plants",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 0, y, 2, 4, [{"color":"blue","value":None}])
stat_p("Active",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>filter(fn:(r)=>r.status=="operational")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 2, y, 2, 4, [{"color":"green","value":None}])
stat_p("Alerts",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>filter(fn:(r)=>r.status=="alarm")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 4, y, 2, 4, [{"color":"red","value":None}])
stat_p("Total Flow",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>sum()|>map(fn:(r)=>({{r with _value:r._value/1.0}}))',
    "mld", 2, 6, y, 3, 4, [{"color":"green","value":None}])
stat_p("Avg Efficiency",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "percent", 1, 9, y, 3, 4, [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":60},{"color":"green","value":80}])
stat_p("Overall Compliance",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "percent", 1, 12, y, 3, 4, [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":70},{"color":"green","value":90}])
stat_p("Total Energy",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="energy_kwh")|>group(columns:["plant_id"])|>last()|>group()|>sum()',
    "kWh", 1, 15, y, 3, 4, [{"color":"purple","value":None}])
# Right side - overall compliance gauge (large)
gauge_p("Compliance Score",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    18, y, 6, 4, "percent", 0, 100,
    [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":60},{"color":"green","value":80}])
y += 4

# ===== SECTION: KEY PARAMETERS =====
section("\U0001f9ea Effluent Quality Parameters", y, ""); y += 1.5

# Big stat panels for 4 key parameters
stat_p("BOD",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_bod")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mg/L", 1, 0, y, 6, 4, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":20},{"color":"red","value":30}])
stat_p("COD",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_cod")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mg/L", 1, 6, y, 6, 4, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":100},{"color":"red","value":250}])
stat_p("TSS",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_tss")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mg/L", 1, 12, y, 6, 4, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":30},{"color":"red","value":50}])
stat_p("pH",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_ph")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "none", 1, 18, y, 6, 4, [{"color":"red","value":None},{"color":"red","value":0},{"color":"red","value":6},{"color":"green","value":6.5},{"color":"green","value":7.5},{"color":"red","value":8.5}])
y += 4

# ===== SECTION: TREND CHARTS =====
section("\U0001f4c8 Parameter Trends (pivot — clean names)", y, ""); y += 1.5

# Timeseries using pivot() so legend shows plant names not JSON metadata
ts_p("BOD (mg/L)", pivot_q("effluent_bod"), 0, y, 8, 6, "mg/L")
ts_p("COD (mg/L)", pivot_q("effluent_cod"), 8, y, 8, 6, "mg/L")
ts_p("TSS (mg/L)", pivot_q("effluent_tss"), 16, y, 8, 6, "mg/L")
y += 6

ts_p("pH Level", pivot_q("effluent_ph"), 0, y, 8, 6, "none")
ts_p("DO (mg/L)", pivot_q("effluent_do"), 8, y, 8, 6, "mg/L")
ts_p("NH\u2083-N (mg/L)", pivot_q("effluent_nh3n"), 16, y, 8, 6, "mg/L")
y += 6

# ===== SECTION: GAUGES - Plant Performance =====
section("\U0001f3af Plant Performance Gauges", y, ""); y += 1.5

# 5 efficiency gauges - bigger now (w=4, h=6)
for pi, (pk, pl) in enumerate(PLANTS):
    q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct" and r.plant_id=="{pk}")|>last()')
    gauge_p(f"{pl} Efficiency", q, pi*5, y, 5, 6, "percent", 0, 100,
            [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":60},{"color":"green","value":80}])
y += 6

# 5 compliance gauges
for pi, (pk, pl) in enumerate(PLANTS):
    q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score" and r.plant_id=="{pk}")|>last()')
    gauge_p(f"{pl} Compliance", q, pi*5, y, 5, 6, "percent", 0, 100,
            [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":70},{"color":"green","value":90}])
y += 6

# ===== SECTION: FLOW & ENERGY =====
section("\U0001f4a7 Flow & Energy Trends", y, ""); y += 1.5

ts_p("Flow Rate (MLD)", pivot_q("flow_mld"), 0, y, 12, 6, "mld")
ts_p("Energy Consumption (kWh)", pivot_q("energy_kwh"), 12, y, 12, 6, "kWh")
y += 6

# Plant status timeline
state_q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>last()'
           f'|>map(fn:(r)=>({{r with _value: if r.status=="operational" then 1.0 else if r.status=="alarm" then 4.0 else if r.status=="maintenance" then 5.0 else 0.0}}))')
panels.append({
    "id": nxt(), "type": "state-timeline", "title": "Plant Status Timeline",
    "datasource": {"type": "influxdb", "uid": DS_UID},
    "gridPos": {"h": 5, "w": 14, "x": 0, "y": y},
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

# Summary stat panel
stat_p("Alerts (24h)",
    f'from(bucket:"{BUCKET}")|>range(start:-24h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>filter(fn:(r)=>r.status=="alarm")|>group(columns:["plant_id"])|>distinct(column:"plant_id")|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 14, y, 5, 5, [{"color":"green","value":None},{"color":"orange","value":1},{"color":"red","value":3}], "background")

# Additional info
panels.append({
    "id": nxt(), "type": "text", "transparent": True, "title": "",
    "gridPos": {"h": 5, "w": 5, "x": 19, "y": y},
    "options": {
        "content": '<div style="padding:12px;height:100%;display:flex;flex-direction:column;justify-content:center;">'
                   '<div style="font-size:13px;color:#aaa;margin-bottom:8px;">\U0001f4ca Plant Status</div>'
                   '<div style="display:flex;gap:12px;flex-wrap:wrap;">'
                   '<div><span style="color:#00e676;">\u25cf</span> Operational</div>'
                   '<div><span style="color:#ff5252;">\u25cf</span> Alarm</div>'
                   '<div><span style="color:#ce93d8;">\u25cf</span> Maint.</div>'
                   '</div>'
                   '<div style="margin-top:16px;font-size:12px;color:#666;">'
                   'Data from InfluxDB \u2022 Auto-refresh 30s</div></div>',
        "mode": "html"
    }
})
y += 5

# ===== SECTION: ALERTS & NOTES =====
panels.append({
    "id": nxt(), "type": "text", "transparent": True, "title": "",
    "gridPos": {"h": 1.5, "w": 24, "x": 0, "y": y},
    "options": {
        "content": '<div style="display:flex;justify-content:space-between;padding:8px 12px;'
                   'border-top:1px solid #333;margin-top:8px;font-size:12px;color:#888;">'
                   '<div><span style="color:#00e676;">\u25cf</span> Data: MQTT \u2192 Node-RED \u2192 InfluxDB \u2192 Grafana</div>'
                   '<div><span style="color:#4fc3f7;">\u25cf</span> Export: <code>http://{host}:8090/export?hours=6</code> (CSV) | <code>/report?hours=6</code> (HTML)</div>'
                   '<div>STP Monitor v2.0</div></div>',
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

# Validate grid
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
print(f"\nOverlaps: {'NO' if not issues else str(len(issues)) + ' issues'}")

# Delete old
creds = base64.b64encode(b"admin:admin").decode()
headers = {'Authorization': f'Basic {creds}', 'Content-Type': 'application/json'}
try:
    req = urllib.request.Request(f'http://localhost:3000/api/dashboards/uid/{dashboard["uid"]}', headers=headers, method='DELETE')
    urllib.request.urlopen(req)
except: pass

# Deploy
req = urllib.request.Request('http://localhost:3000/api/dashboards/db',
    data=json.dumps({"dashboard": dashboard, "overwrite": True, "message": "STP v2 - big gauges, clean legends"}).encode(),
    headers=headers)
try:
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        print(f"Deployed: {result.get('status','')} {result.get('url','')}")
except Exception as e:
    err = e.read().decode()[:500] if hasattr(e, 'read') else str(e)
    print(f"Error: {err}")

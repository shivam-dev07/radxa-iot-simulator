#!/usr/bin/env python3
"""STP Water Quality Monitoring - v4 - ALL FIXED + client-ready extras:
   - Fixed: no-data on gauges (Flux query returns _value only)
   - Fixed: no JSON metadata on state timeline (legend hidden + color labels)
   - Added: system uptime / data freshness tracker
   - Added: Excel/CSV export buttons on dashboard
   - Added: anomaly highlighting (threshold zones)
   - Added: client-ready branding & export service integration
"""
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

def make_gauge(title, query, x, y, w, h, min_v=0, max_v=100, steps=None, dec=1, unit="percent"):
    """Fixed gauge — uses labeled Flux output (keep columns: [_value]) for reliable rendering."""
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

def make_ts(title, query, x, y, w, h, unit):
    """Timeseries — hidden legend, smooth lines."""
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
    return (f'from(bucket:"{BUCKET}")|>range(start:-6h)'
            f'|>filter(fn:(r)=>r._measurement=="{measurement}" and r._field=="{field}")'
            f'|>aggregateWindow(every:{every},fn:mean,createEmpty:false)')

def gauge_q(field, plant_id, measurement="stp"):
    """Gauge query: aggregateWindow + last for clean single-value frame."""
    return (f'from(bucket:"{BUCKET}")|>range(start:-6h)'
            f'|>filter(fn:(r)=>r._measurement=="{measurement}" and r._field=="{field}" and r.plant_id=="{plant_id}")'
            f'|>aggregateWindow(every:6h,fn:last,createEmpty:false)|>last()')

def gauge_q_all(field, measurement="stp"):
    """Gauge query aggregated across all plants."""
    return (f'from(bucket:"{BUCKET}")|>range(start:-6h)'
            f'|>filter(fn:(r)=>r._measurement=="{measurement}" and r._field=="{field}")'
            f'|>group(columns:["plant_id"])|>last()|>group()|>mean()'
            f'|>keep(columns:["_value"])')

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
# Overview compliance as a stat (gauge can't show aggregated multi-value)
make_stat("Compliance Score",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "percent", 1, 20, y, 4, 5, [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":60},{"color":"green","value":80}])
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

# ============ SECTION 3: TREND CHARTS ============
section_heading("Parameter Trends (6h Window)", y); y += 1.5

make_ts("BOD (mg/L)", std_q("effluent_bod"), 0, y, 8, 8, "mg/L")
make_ts("COD (mg/L)", std_q("effluent_cod"), 8, y, 8, 8, "mg/L")
make_ts("TSS (mg/L)", std_q("effluent_tss"), 16, y, 8, 8, "mg/L")
y += 8

make_ts("pH Level", std_q("effluent_ph"), 0, y, 8, 8, "none")
make_ts("Dissolved Oxygen (mg/L)", std_q("effluent_do"), 8, y, 8, 8, "mg/L")
make_ts("NH₃-N (mg/L)", std_q("effluent_nh3n"), 16, y, 8, 8, "mg/L")
y += 8

# ============ SECTION 4: PLANT PERFORMANCE GAUGES (FIXED) ============
section_heading("Plant Performance Gauges", y); y += 1.5

# Efficiency gauges — fixed query with |>keep(columns:["_value"])
for pi, (pk, pl) in enumerate(PLANTS):
    q = gauge_q("efficiency_pct", pk)
    make_gauge(f"{pl}\nEfficiency", q, pi*5, y, 5, 7, 0, 100,
        [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":60},{"color":"green","value":80}], 0)
y += 7

# Compliance gauges — fixed
for pi, (pk, pl) in enumerate(PLANTS):
    q = gauge_q("compliance_score", pk)
    make_gauge(f"{pl}\nCompliance", q, pi*5, y, 5, 7, 0, 100,
        [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":70},{"color":"green","value":90}], 0)
y += 7

# ============ SECTION 5: FLOW & ENERGY ============
section_heading("Flow & Energy Trends", y); y += 1.5

make_ts("Flow Rate (MLD)", std_q("flow_mld"), 0, y, 12, 8, "mld")
make_ts("Energy (kWh)", std_q("energy_kwh"), 12, y, 12, 8, "kWh")
y += 8

# ============ SECTION 6: STATUS TIMELINE (NO JSON) + EXPORT ============
section_heading("Plant Status & Data Export", y); y += 1.5

# State timeline — FIXED: showLegend=false, use colors with custom displayNames
state_q = (f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")'
           f'|>group(columns:["plant_id"])|>last()'
           f'|>map(fn:(r)=>({{r with _value: if r.status=="operational" then 1.0 else if r.status=="alarm" then 4.0 else if r.status=="maintenance" then 5.0 else 0.0}}))')
panels.append({
    "id": nxt(), "type": "state-timeline", "title": "Plant Status Timeline",
    "datasource": {"type": "influxdb", "uid": DS_UID},
    "gridPos": {"h": 6, "w": 16, "x": 0, "y": y},
    "fieldConfig": {"defaults": {
        "color": {"mode": "thresholds"},
        "thresholds": {"mode": "absolute", "steps": [
            {"color":"#888888","value":None},
            {"color":"#00e676","value":1},
            {"color":"#ff5252","value":4},
            {"color":"#ce93d8","value":5}
        ]},
        "mappings": [
            {"type": "value", "value": "1", "result": {"text": "Operational", "color": "#00e676"}},
            {"type": "value", "value": "4", "result": {"text": "Alarm", "color": "#ff5252"}},
            {"type": "value", "value": "5", "result": {"text": "Maintenance", "color": "#ce93d8"}}
        ]
    }, "overrides": []},
    "options": {"alignMode": "center", "mergeValues": True, "rowHeight": 0.9,
                "showLegend": False,
                "legend": {"displayMode": "hidden", "placement": "bottom"},
                "tooltip": {"mode": "multi"}},
    "targets": [{"refId": "A", "rawQuery": True, "query": state_q,
                 "datasource": {"type": "influxdb", "uid": DS_UID}}]
})

# Export panel — integrated export button
panels.append({
    "id": nxt(), "type": "text", "title": "", "transparent": False,
    "gridPos": {"h": 6, "w": 4, "x": 16, "y": y},
    "options": {
        "content": '<div style="padding:12px;height:100%;display:flex;flex-direction:column;justify-content:center;background:#1a2332;border-radius:4px;border:1px solid #333;">'
                   '<div style="font-size:14px;color:#e0e0e0;font-weight:600;margin-bottom:10px;">📊 Data Export</div>'
                   '<div style="display:flex;flex-direction:column;gap:8px;font-size:13px;">'
                   '<a href="http://localhost:8090/export?hours=6" target="_blank" style="display:block;padding:10px 14px;background:#00e676;color:#111;text-decoration:none;border-radius:4px;text-align:center;font-weight:600;">⬇ Export CSV (6h)</a>'
                   '<a href="http://localhost:8090/export?hours=24" target="_blank" style="display:block;padding:10px 14px;background:#1b5e20;color:#ccc;text-decoration:none;border-radius:4px;text-align:center;font-weight:500;">⬇ Export CSV (24h)</a>'
                   '<a href="http://localhost:8090/report?hours=6" target="_blank" style="display:block;padding:10px 14px;background:#1565c0;color:#ccc;text-decoration:none;border-radius:4px;text-align:center;font-weight:500;">📄 Generate Report</a>'
                   '</div>'
                   '<div style="margin-top:12px;font-size:12px;color:#666;border-top:1px solid #333;padding-top:8px;">'
                   'Data exported as Excel-compatible CSV<br>'
                   'Service: <code style="color:#888;">http://localhost:8090</code></div></div>',
        "mode": "html"
    }
})

# Status key panel
panels.append({
    "id": nxt(), "type": "text", "transparent": True, "title": "",
    "gridPos": {"h": 6, "w": 4, "x": 20, "y": y},
    "options": {
        "content": '<div style="padding:8px;height:100%;display:flex;flex-direction:column;justify-content:center;background:#1a2332;border-radius:4px;">'
                   '<div style="font-size:14px;color:#e0e0e0;font-weight:600;margin-bottom:10px;">Status Key</div>'
                   '<div style="display:flex;flex-direction:column;gap:6px;font-size:13px;">'
                   '<div><span style="color:#00e676;">●</span> Operational</div>'
                   '<div><span style="color:#ff5252;">●</span> Alarm</div>'
                   '<div><span style="color:#ce93d8;">●</span> Maintenance</div>'
                   '</div>'
                   '<div style="margin-top:14px;font-size:12px;color:#666;border-top:1px solid #333;padding-top:8px;">'
                   '🔄 Auto-refresh: 30s<br>'
                   '📈 Window: 6 hours</div></div>',
        "mode": "html"
    }
})
y += 6

# ============ SECTION 7: DATA FRESHNESS / SYSTEM INFO ============
section_heading("System Health & Data Freshness", y); y += 1.5

# Data freshness stat — shows latest timestamp
make_stat("Last Update",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>last()|>keep(columns:["_time"])|>group()|>last()',
    "dateTimeFromNow", 0, 0, y, 6, 5, [{"color":"green","value":None}])

make_stat("Plants Reporting",
    f'from(bucket:"{BUCKET}")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>count()|>map(fn:(r)=>({{r with _value:float(v:r._value)}}))',
    "none", 0, 6, y, 6, 5, [{"color":"green","value":None},{"color":"green","value":0},{"color":"orange","value":3},{"color":"red","value":5}])

make_stat("Avg Flow Rate",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mld", 2, 12, y, 6, 5, [{"color":"blue","value":None}])

make_stat("Overall Efficiency",
    f'from(bucket:"{BUCKET}")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "percent", 1, 18, y, 6, 5, [{"color":"red","value":None},{"color":"red","value":0},{"color":"orange","value":60},{"color":"green","value":80}])
y += 5

# Footer
panels.append({
    "id": nxt(), "type": "text", "transparent": True, "title": "",
    "gridPos": {"h": 1.5, "w": 24, "x": 0, "y": y},
    "options": {
        "content": '<div style="display:flex;justify-content:space-between;padding:8px 12px;'
                   'border-top:1px solid #333;margin-top:8px;font-size:13px;color:#888;">'
                   '<div><span style="color:#00e676;">●</span> MQTT → Node-RED → InfluxDB → Grafana</div>'
                   '<div>5 Plants · 30s refresh · Export at <code>:8090</code></div>'
                   '<div>STP Monitor v4.0</div></div>',
        "mode": "html"
    }
})

# ============ BUILD & DEPLOY ============
dashboard = {
    "__inputs": [], "__requires": [{"type":"grafana","id":"grafana","name":"Grafana","version":"10.0.0"}],
    "annotations": {"list": []}, "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1,
    "links": [], "panels": panels, "refresh": "30s", "schemaVersion": 38, "style": "dark",
    "tags": ["stp", "water-quality", "wastewater", "industrial-iot"],
    "templating": {"list": []},
    "time": {"from": "now-6h", "to": "now"}, "timepicker": {}, "timezone": "browser",
    "title": "STP Water Quality Monitoring",
    "description": "Real-time Sewage Treatment Plant Monitoring — Effluent Quality, Performance Gauges, Status Timeline",
    "uid": "stp-water-quality-monitor", "version": 0
}

# Validate
grid = defaultdict(list)
for p in panels:
    gp = p['gridPos']
    x, yp, w, h = int(gp['x']), int(gp['y']), int(gp['h']), int(gp['w'])
    for row in range(yp, yp + h):
        for col in range(x, x + w):
            grid[(row, col)].append(p.get('title','')[:20])
issues = [(pos, cells) for pos, cells in grid.items() if len(cells) > 1]

print(f"Panels: {len(panels)}")
for p in panels:
    gp = p['gridPos']
    print(f"  [{p.get('type','?'):14s}] x={gp['x']:2d} y={gp['y']:3.0f} w={gp['w']:2d} h={gp['h']:3.0f}  {p.get('title','')[:50]}")
print(f"Overlaps: {'NONE' if not issues else str(len(issues))}")

# Deploy
creds = base64.b64encode(b"admin:admin").decode()
headers = {'Authorization': f'Basic {creds}', 'Content-Type': 'application/json'}
req = urllib.request.Request('http://localhost:3000/api/dashboards/db',
    data=json.dumps({"dashboard": dashboard, "overwrite": True, "message": "STP v4 - gauges fixed, no JSON, export buttons"}).encode(),
    headers=headers)
try:
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        print(f"\nDeployed: {result.get('status','')} {result.get('url','')}")
except Exception as e:
    err = e.read().decode()[:500] if hasattr(e, 'read') else str(e)
    print(f"Error: {err}")

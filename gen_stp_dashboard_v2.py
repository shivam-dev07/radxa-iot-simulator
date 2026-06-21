#!/usr/bin/env python3
"""Generate modern STP Monitoring Grafana dashboard — clean layout, 41 panels."""
import json

DS_UID = "afn8b91axntvkf"
PLANTS = ["stp-south-01", "stp-north-01", "stp-east-01", "stp-west-01", "stp-newcity-01"]
PLANT_LABELS = ["South Zone", "North Zone", "East Zone", "West Zone", "New City"]

panels = []
nid = 1
def nxt():
    global nid; i = nid; nid += 1; return i

def stat(title, query, unit="none", decimals=1, w=3, h=3, x=0, y=0,
         color_mode="background", sparkline=True, steps=None):
    steps = steps or [{"color": "rgba(0,0,0,0)", "value": None}]
    return {
        "id": nxt(), "type": "stat", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {"unit": unit, "decimals": decimals,
            "color": {"mode": "thresholds"},
            "thresholds": {"mode": "absolute", "steps": steps},
            "mappings": [], "min": 0
        }, "overrides": []},
        "options": {"colorMode": color_mode,
            "graphMode": "sparkline" if sparkline else "none",
            "justifyMode": "auto", "orientation": "auto",
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "textMode": "auto"},
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                      "datasource": {"type": "influxdb", "uid": DS_UID}}]
    }

def timeseries(title, query, w=8, h=6, x=0, y=0, unit="none"):
    return {
        "id": nxt(), "type": "timeseries", "title": title,
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "fieldConfig": {"defaults": {"unit": unit, "decimals": 1,
            "color": {"mode": "palette-classic"},
            "custom": {"lineInterpolation": "smooth", "lineWidth": 2,
                "fillOpacity": 10, "gradientMode": "opacity",
                "showPoints": "never", "spanNulls": True,
                "stacking": {"mode": "none", "group": "A"},
                "axisPlacement": "auto", "axisLabel": ""
            },
            "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}]},
            "min": 0
        }, "overrides": []},
        "options": {"legend": {"displayMode": "table", "placement": "bottom",
                       "calcs": ["last", "max", "mean"]},
            "tooltip": {"mode": "multi", "sort": "desc"}
        },
        "targets": [{"refId": "A", "rawQuery": True, "query": query,
                      "datasource": {"type": "influxdb", "uid": DS_UID}}]
    }

def section(title, y):
    p = {"id": nxt(), "type": "text", "title": "",
         "gridPos": {"h": 2, "w": 24, "x": 0, "y": y},
         "mode": "html",
         "content": '<div style="border-left:4px solid #4fc3f7;padding-left:12px;margin:8px 0 4px;">'
                    '<h3 style="color:#e0e0e0;margin:0;font-weight:500;">' + title + '</h3></div>',
         "transparent": True}
    panels.append(p)

def gauge(title, query, steps, y, x):
    p = {"id": nxt(), "type": "gauge", "title": title,
         "datasource": {"type": "influxdb", "uid": DS_UID},
         "gridPos": {"h": 5, "w": 3, "x": x, "y": y},
         "fieldConfig": {"defaults": {"unit": "percent", "decimals": 0,
             "color": {"mode": "thresholds"},
             "thresholds": {"mode": "absolute", "steps": steps},
             "min": 0, "max": 100
         }, "overrides": []},
         "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
             "showThresholdLabels": False, "showThresholdMarkers": True, "orientation": "auto"},
         "targets": [{"refId": "A", "rawQuery": True, "query": query,
                       "datasource": {"type": "influxdb", "uid": DS_UID}}]}
    panels.append(p)

def add(title, query, unit="none", decimals=1, w=3, h=3, x=0, y=0,
        color_mode="background", sparkline=True, steps=None):
    p = stat(title, query, unit, decimals, w, h, x, y, color_mode, sparkline, steps)
    panels.append(p)

def add_ts(title, query, w=8, h=6, x=0, y=0, unit="none"):
    p = timeseries(title, query, w, h, x, y, unit)
    panels.append(p)

def footer(content, y):
    panels.append({"id": nxt(), "type": "text", "title": "",
                   "gridPos": {"h": 2, "w": 24, "x": 0, "y": y},
                   "mode": "html", "content": content, "transparent": True})

y = 0

# ===== ROW 1: TOP STATS =====
add("Plants", 'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>count()|>map(fn:(r)=>({r with _value:float(v:r._value)}))',
    "none", 0, 2, 3, 0, y, "background", False, [{"color":"blue","value":None}])
add("Active", 'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>filter(fn:(r)=>r.status=="operational")|>group()|>count()|>map(fn:(r)=>({r with _value:float(v:r._value)}))',
    "none", 0, 2, 3, 2, y, "background", False, [{"color":"green","value":None}])
add("Alarms", 'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>filter(fn:(r)=>r.status=="alarm")|>group()|>count()|>map(fn:(r)=>({r with _value:float(v:r._value)}))',
    "none", 0, 2, 3, 4, y, "background", False, [{"color":"red","value":None}])
add("Total Flow", 'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>sum()',
    "none", 1, 3, 3, 6, y, "background", True, [{"color":"blue","value":None}])
add("Efficiency", 'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "percent", 1, 3, 3, 9, y, "background", True, [{"color":"red","value":None},{"color":"#fb8c00","value":60},{"color":"green","value":80}])
add("Compliance", 'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "percent", 1, 3, 3, 12, y, "background", True, [{"color":"red","value":None},{"color":"#fb8c00","value":70},{"color":"green","value":85}])
add("Energy", 'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="energy_kwh")|>group(columns:["plant_id"])|>last()|>group()|>sum()',
    "none", 0, 3, 3, 15, y, "background", True, [{"color":"purple","value":None}])

# Status panel with value mapping
q_stat = 'from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>group(columns:["plant_id"])|>last()|>group()|>count()|>map(fn:(r)=>({r with _value:float(v:r._value)}))'
p = stat("", q_stat, "none", 0, 4, 3, 18, y, "background", False, [{"color":"semi-dark-green","value":None}])
p["fieldConfig"]["defaults"]["mappings"] = [{"type": 1, "options": {"5": {"text": "All 5 Operational ✓"}}}]
panels.append(p)
y += 3

# ===== ROW 2: COMPLIANCE KPIs =====
section("Effluent Compliance — Key Discharge Parameters", y); y += 2

add("Effluent BOD", 'from(bucket:"sensor_data")|>range(start:-30m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_bod")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mg/L", 1, 6, 4, 0, y, "background", True,
    [{"color":"green","value":None},{"color":"green","value":0},{"color":"#fb8c00","value":20},{"color":"red","value":30}])
add("Effluent COD", 'from(bucket:"sensor_data")|>range(start:-30m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_cod")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mg/L", 0, 6, 4, 6, y, "background", True,
    [{"color":"green","value":None},{"color":"green","value":0},{"color":"#fb8c00","value":150},{"color":"red","value":250}])
add("Effluent TSS", 'from(bucket:"sensor_data")|>range(start:-30m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_tss")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "mg/L", 0, 6, 4, 12, y, "background", True,
    [{"color":"green","value":None},{"color":"green","value":0},{"color":"#fb8c00","value":30},{"color":"red","value":50}])
add("Efficient pH", 'from(bucket:"sensor_data")|>range(start:-30m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_ph")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
    "none", 1, 6, 4, 18, y, "background", True,
    [{"color":"red","value":None},{"color":"red","value":0},{"color":"red","value":5.5},{"color":"green","value":6.5},{"color":"green","value":8.0},{"color":"red","value":9.5}])
y += 4

# ===== ROW 3: EFFLUENT TRENDS =====
section("Effluent Trends — All Plants", y); y += 2

add_ts("BOD Trend", 'from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_bod")|>aggregateWindow(every:1m,fn:mean,createEmpty:false)|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")',
      8, 6, 0, y, "mg/L")
add_ts("COD Trend", 'from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_cod")|>aggregateWindow(every:1m,fn:mean,createEmpty:false)|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")',
      8, 6, 8, y, "mg/L")
add_ts("TSS Trend", 'from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_tss")|>aggregateWindow(every:1m,fn:mean,createEmpty:false)|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")',
      8, 6, 16, y, "mg/L")
y += 6

# ===== ROW 4: ADDITIONAL TRENDS =====
section("Process Parameters", y); y += 2

add_ts("pH Trend", 'from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_ph")|>aggregateWindow(every:1m,fn:mean,createEmpty:false)|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")',
      8, 6, 0, y, "none")
add_ts("Aeration DO", 'from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="aeration_do")|>aggregateWindow(every:1m,fn:mean,createEmpty:false)|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")',
      8, 6, 8, y, "mg/L")
add_ts("Ammonia NH₃-N", 'from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="effluent_nh3n")|>aggregateWindow(every:1m,fn:mean,createEmpty:false)|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")',
      8, 6, 16, y, "mg/L")
y += 6

# ===== ROW 5: EFFICIENCY GAUGES =====
section("Plant Efficiency", y); y += 2

for i, (plant, label) in enumerate(zip(PLANTS, PLANT_LABELS)):
    q = ('from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct" and r.plant_id=="%s")|>last()' % plant)
    gauge(label, q, [{"color":"semi-dark-red","value":None},{"color":"semi-dark-orange","value":60},{"color":"semi-dark-green","value":80}], y, i*3)
y += 5

# ===== ROW 6: COMPLIANCE GAUGES =====
section("Compliance Score", y); y += 2

for i, (plant, label) in enumerate(zip(PLANTS, PLANT_LABELS)):
    q = ('from(bucket:"sensor_data")|>range(start:-10m)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="compliance_score" and r.plant_id=="%s")|>last()' % plant)
    gauge(label + " Compliance", q, [{"color":"semi-dark-red","value":None},{"color":"semi-dark-orange","value":70},{"color":"semi-dark-green","value":85}], y, i*3)
y += 5

# ===== ROW 7: FLOW + ENERGY =====
section("Process & Energy", y); y += 2

add_ts("Flow Rate (MLD)", 'from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="flow_mld")|>aggregateWindow(every:1m,fn:mean,createEmpty:false)|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")',
      12, 5, 0, y, "none")
add_ts("Energy Consumption (kWh)", 'from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="energy_kwh")|>aggregateWindow(every:1m,fn:mean,createEmpty:false)|>pivot(rowKey:["_time"],columnKey:["plant_id"],valueColumn:"_value")',
      12, 5, 12, y, "none")
y += 5

# ===== ROW 8: ALERTS =====
section("Alerts & Status", y); y += 2

# State timeline
q_state = ('from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>keep(columns:["_time","_value","plant_id","status"])')
panels.append({
    "id": nxt(), "type": "state-timeline",
    "title": "Plant Status Timeline",
    "datasource": {"type": "influxdb", "uid": DS_UID},
    "gridPos": {"h": 5, "w": 12, "x": 0, "y": y},
    "fieldConfig": {"defaults": {"color": {"mode": "thresholds"},
        "thresholds": {"mode": "absolute", "steps": [{"color":"#e53935","value":None},{"color":"#fb8c00","value":0},{"color":"#43a047","value":80}]}
    }, "overrides": []},
    "options": {"alignMode": "center", "mergeValues": True, "rowHeight": 0.9, "showLegend": True},
    "targets": [{"refId": "A", "rawQuery": True, "query": q_state,
                  "datasource": {"type": "influxdb", "uid": DS_UID}}]
})

# Alert count
q_alerts = ('from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp_alert")|>group(columns:["plant_id","severity","parameter"])|>count()|>group()|>sum()|>map(fn:(r)=>({r with _value:float(v:r._value)}))')
add("Alerts (2h)", q_alerts, "none", 0, 4, 5, 12, y, "background", False,
    [{"color":"semi-dark-green","value":None},{"color":"semi-dark-orange","value":1},{"color":"semi-dark-red","value":10}])

# Threshold reference card
alert_html = (
    '<div style="padding:8px;height:100%;display:flex;flex-direction:column;">'
    '<h4 style="margin:0 0 8px;color:#f44336;font-size:14px;">⚙ CPCB Thresholds</h4>'
    '<div style="font-size:12px;color:#888;flex:1;display:flex;flex-direction:column;gap:4px;">'
    '<div><span style="color:#ff5252;">●</span> BOD &gt; 30 mg/L</div>'
    '<div><span style="color:#ff5252;">●</span> COD &gt; 250 mg/L</div>'
    '<div><span style="color:#ff9800;">●</span> TSS &gt; 50 mg/L</div>'
    '<div><span style="color:#ff9800;">●</span> pH ∉ [6.0, 9.0]</div>'
    '<div><span style="color:#4caf50;">●</span> DO &lt; 2.0 mg/L</div>'
    '<div><span style="color:#4caf50;">●</span> Efficiency &lt; 60%</div>'
    '<hr style="border-color:#333;margin:4px 0;">'
    '<div style="display:flex;gap:8px;font-size:11px;">'
    '<a href="http://localhost:8090/report?hours=24" target="_blank" '
    'style="color:#4fc3f7;text-decoration:none;">📋 24h Compliance Report</a>'
    '<a href="http://localhost:8090/export" target="_blank" '
    'style="color:#81c784;text-decoration:none;">📥 Export CSV</a></div></div></div>'
)
panels.append({
    "id": nxt(), "type": "text", "title": "",
    "gridPos": {"h": 5, "w": 8, "x": 16, "y": y},
    "mode": "html", "content": alert_html, "transparent": False
})
y += 5

# ===== FOOTER =====
footer(
    '<div style="display:flex;justify-content:space-between;padding:4px 8px;'
    'border-top:1px solid #333;margin-top:4px;font-size:12px;color:#888;">'
    '<div><span style="color:#4caf50;">●</span> MQTT → Node-RED → InfluxDB → Grafana</div>'
    '<div><span style="color:#4fc3f7;">●</span> <a href="http://localhost:8090/" target="_blank" '
    'style="color:#4fc3f7;text-decoration:none;">CSV Export & Compliance Report</a></div>'
    '<div><span style="color:#4fc3f7;">●</span> 5 STP Plants</div>'
    '<div>STP Monitoring v2.0</div></div>', y)

# ===== BUILD FINAL DASHBOARD =====
dashboard = {
    "__inputs": [],
    "__requires": [{"type": "grafana", "id": "grafana", "name": "Grafana", "version": "10.0.0"}],
    "annotations": {"list": [{
        "name": "STP Alerts", "type": "query",
        "datasource": {"type": "influxdb", "uid": DS_UID},
        "query": ('from(bucket:"sensor_data")|>range(start:$timeRange.from,stop:$timeRange.to)'
                  '|>filter(fn:(r)=>r._measurement=="stp_alert")|>filter(fn:(r)=>r._field=="value")'
                  '|>group(columns:["plant_id","severity","parameter"])'),
        "iconColor": "red", "enable": True, "showIn": 0, "showLine": False
    }]},
    "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1,
    "links": [],
    "panels": panels,
    "refresh": "10s", "schemaVersion": 38, "style": "dark",
    "tags": ["stp", "iot", "water-treatment", "compliance"],
    "templating": {"list": []},
    "time": {"from": "now-2h", "to": "now"},
    "timepicker": {}, "timezone": "browser",
    "title": "STP Water Quality Monitoring",
    "description": "Real-time Sewage Treatment Plant monitoring",
    "version": 0
}

with open('/home/radxa/stp-dashboard-v2.json', 'w') as f:
    json.dump({"dashboard": dashboard}, f, indent=2)

print(f"Generated: {len(panels)} panels, {len(panels)} total")
for p in panels:
    gp = p['gridPos']
    print(f"  [{p.get('type','?'):15s}] x={gp['x']:2d} y={gp['y']:2d} w={gp['w']:2d} h={gp['h']:2d}  {p.get('title','')[:50]}")

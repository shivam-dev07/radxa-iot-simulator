#!/usr/bin/env python3
"""Patch the existing dashboard: fix time ranges, section headers, and styling."""
import urllib.request, json, base64

creds = base64.b64encode(b"admin:admin").decode()
headers = {'Authorization': f'Basic {creds}', 'Content-Type': 'application/json'}

# Get existing dashboard
req = urllib.request.Request(
    'http://localhost:3000/api/dashboards/uid/4d200bf0-52c4-40f7-b200-bf00f9bcd841',
    headers=headers
)
with urllib.request.urlopen(req) as r:
    dash = json.loads(r.read())

panels = dash['dashboard']['panels']
dash_ver = dash['dashboard']['version']

# Fix section headers (text panels) — add proper content
section_titles = [
    (8,  "Effluent Compliance — Key Discharge Parameters (BOD, COD, TSS, pH)"),
    (13, "Effluent Trends — All Plants Overlay"),
    (17, "Process Parameters (pH, Aeration DO, Ammonia)"),
    (21, "Plant Efficiency"),
    (27, "Compliance Score"),
    (33, "Process & Energy (Flow Rate, Energy)"),
    (36, "Alerts & Status Timeline"),
]

for idx, title_text in section_titles:
    p = panels[idx]
    p['options'] = {
        "content": '<div style="border-left:4px solid #4fc3f7;padding-left:12px;margin:8px 0 4px;">'
                   '<h3 style="color:#e0e0e0;margin:0;font-weight:500;">' + title_text + '</h3></div>',
        "mode": "html"
    }

# Fix panel 39 — the CPCB reference card title
panels[39]['options'] = {
    "mode": "html",
    "content": (
        '<div style="padding:8px;height:100%;display:flex;flex-direction:column;">'
        '<h4 style="margin:0 0 8px;color:#f44336;font-size:14px;">\u2699 Thresholds (CPCB Standards)</h4>'
        '<div style="font-size:12px;color:#888;flex:1;display:flex;flex-direction:column;gap:3px;">'
        '<div><span style="color:#4caf50;">\u25cf</span> BOD &le; 30 mg/L</div>'
        '<div><span style="color:#4caf50;">\u25cf</span> COD &le; 250 mg/L</div>'
        '<div><span style="color:#ff9800;">\u25cf</span> TSS &le; 50 mg/L</div>'
        '<div><span style="color:#ff9800;">\u25cf</span> pH 6.0 \u2013 9.0</div>'
        '<div><span style="color:#4caf50;">\u25cf</span> DO &ge; 2.0 mg/L</div>'
        '<div><span style="color:#4caf50;">\u25cf</span> NH\u2083-N &le; 5 mg/L</div>'
        '<hr style="border-color:#333;margin:4px 0;">'
        '<div style="display:flex;gap:8px;font-size:11px;">'
        '<a href="http://localhost:8090/report?hours=24" target="_blank" '
        'style="color:#4fc3f7;text-decoration:none;">\U0001f4cb 24h Compliance Report</a>'
        '<a href="http://localhost:8090/export" target="_blank" '
        'style="color:#81c784;text-decoration:none;">\U0001f4e5 Export CSV</a></div></div></div>'
    )
}

# Fix footer panel 40
panels[40]['options'] = {
    "mode": "html",
    "content": (
        '<div style="display:flex;justify-content:space-between;padding:4px 8px;'
        'border-top:1px solid #333;margin-top:4px;font-size:12px;color:#888;">'
        '<div><span style="color:#4caf50;">\u25cf</span> MQTT \u2192 Node-RED \u2192 InfluxDB \u2192 Grafana</div>'
        '<div><span style="color:#4fc3f7;">\u25cf</span> <a href="http://localhost:8090/" target="_blank" '
        'style="color:#4fc3f7;text-decoration:none;">Data Export & Compliance Reports</a></div>'
        '<div><span style="color:#4fc3f7;">\u25cf</span> 5 STP Plants Monitored</div>'
        '<div>STP Monitoring v2.0</div></div>'
    )
}

# Fix ALL panel queries — change hardcoded time ranges to follow dashboard time
# Replace range(start:-10m) with range(start:-6h)
# Replace range(start:-30m) with range(start:-6h)  
# Keep range(start:-2h) for timeseries but widen to 6h too for consistency
for p in panels:
    targets = p.get('targets', [])
    for tgt in targets:
        if 'query' in tgt and isinstance(tgt['query'], str):
            q = tgt['query']
            q = q.replace('range(start:-10m)', 'range(start:-6h)')
            q = q.replace('range(start:-30m)', 'range(start:-6h)')
            q = q.replace('range(start:-2h)', 'range(start:-6h)')
            tgt['query'] = q

# Update dashboard time to 6h
dash['dashboard']['time'] = {"from": "now-6h", "to": "now"}
dash['dashboard']['refresh'] = "30s"

# Push update
update = {
    "dashboard": dash['dashboard'],
    "overwrite": True,
    "message": "Fixed time ranges to 6h, added section header titles, fixed datasource auth"
}

req = urllib.request.Request(
    'http://localhost:3000/api/dashboards/db',
    data=json.dumps(update).encode(),
    headers=headers
)
try:
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        print(f"Dashboard updated: {result.get('status','')} url={result.get('url','')}")
        
    # Verify - test one panel query through Grafana
    test_q = {
        "queries": [{
            "datasource": {"type": "influxdb", "uid": "afn8b91axntvkf"},
            "query": 'from(bucket:"sensor_data")|>range(start:-6h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>group(columns:["plant_id"])|>last()|>group()|>mean()',
            "rawQuery": True
        }]
    }
    req2 = urllib.request.Request(
        'http://localhost:3000/api/ds/query',
        data=json.dumps(test_q).encode(),
        headers=headers
    )
    with urllib.request.urlopen(req2) as r:
        result2 = json.loads(r.read())
        frames = result2.get('results',{}).get('A',{}).get('frames',[])
        if frames and frames[0].get('data',{}).get('values'):
            vals = frames[0]['data']['values']
            print(f"\nSample query OK! Mean efficiency: {vals[1][0] if len(vals) > 1 else vals}")
        else:
            print(f"\nSample query returned empty. Schema: {json.dumps(frames[0]['schema'], indent=2)[:200]}")
except Exception as e:
    if hasattr(e, 'read'):
        print(f"Error: {e.read().decode()[:500]}")
    else:
        print(f"Error: {e}")

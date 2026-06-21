import json

with open('/home/radxa/iot-dashboard.json', 'r') as f:
    dashboard = json.loads(f.read())

panels = dashboard['dashboard']['panels']

# Machine definitions
machines = [
    ("cnc-mill-01",  "CNC Mill #1",     0),
    ("cnc-mill-02",  "CNC Mill #2",     4),
    ("compressor-01","Compressor #1",   8),
    ("injection-molder-01", "Injection Molder #1", 12),
    ("pump-station-01",     "Pump Station #1",    16),
]

metrics = [
    ("temperature", "Temp",  "celsius", [("green",0),("orange",60),("red",80)]),
    ("vibration",   "Vib",   "mms",     [("green",0),("orange",3),("red",6)]),
    ("rpm",         "RPM",   "rpm",     [("green",0),("orange",8000),("red",10000)]),
    ("power_kw",    "Power", "kw",      [("green",0),("orange",30),("red",50)]),
]

# Step 1: Identify old downstream panels (y >= 19) and shift them FIRST
for p in panels:
    g = p.get('gridPos', {})
    if g.get('y', 0) >= 19:
        g['y'] = 23 + (g['y'] - 19)

# Step 2: Remove old machine card panels (ids 9-13)
old_ids = {9, 10, 11, 12, 13}
panels[:] = [p for p in panels if p['id'] not in old_ids]

# Step 3: Find insertion point (after timeline panel 8)
insert_idx = len(panels)
for i, p in enumerate(panels):
    if p.get('id') == 8:
        insert_idx = i + 1
        break

# Step 4: Build new per-metric panels
new_id = 100
new_panels = []
for mi, (field, label, unit, thresholds) in enumerate(metrics):
    for mid_slug, mtitle, mx in machines:
        new_id += 1
        target_query = (
            'from(bucket: "sensor_data")\n'
            '  |> range(start: -5m)\n'
            '  |> filter(fn: (r) => r._measurement == "machine")\n'
            f'  |> filter(fn: (r) => r.machine_id == "{mid_slug}" and r._field == "{field}")\n'
            '  |> last()\n'
            '  |> keep(columns: ["_value", "_field"])'
        )
        panel = {
            "id": new_id,
            "type": "stat",
            "title": f"{mtitle} - {label}",
            "datasource": {"type": "influxdb", "uid": "afn8b91axntvkf"},
            "gridPos": {
                "h": 3,
                "w": 4,
                "x": mx,
                "y": 11 + mi * 3
            },
            "fieldConfig": {
                "defaults": {
                    "unit": unit,
                    "color": {"mode": "thresholds"},
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [{"color": c, "value": v} for c, v in thresholds]
                    },
                    "mappings": []
                },
                "overrides": []
            },
            "targets": [{
                "refId": "A",
                "rawQuery": True,
                "query": target_query
            }],
            "options": {
                "colorMode": "value",
                "graphMode": "none",
                "justifyMode": "auto",
                "orientation": "auto",
                "reduceOptions": {
                    "calcs": ["lastNotNull"],
                    "values": False,
                    "fields": ""
                },
                "textMode": "auto"
            }
        }
        new_panels.append(panel)

# Insert new panels (reverse order so they end up in correct sequence)
for p in reversed(new_panels):
    panels.insert(insert_idx, p)

# Step 5: Renumber all panel IDs sequentially
for i, p in enumerate(panels):
    p['id'] = i + 1

# Write output
output = json.dumps(dashboard, indent=2)
with open('/home/radxa/iot-dashboard.json', 'w') as f:
    f.write(output)

print(f"Written {len(output)} bytes, {len(panels)} panels")

# Verify layout
for p in panels:
    g = p.get('gridPos', {})
    print(f"  Panel {p['id']:3d}: \"{p.get('title',''):35s}\" x={g.get('x'):2d} y={g.get('y'):2d} w={g.get('w'):2d} h={g.get('h'):2d}")

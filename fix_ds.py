#!/usr/bin/env python3
import urllib.request, json, base64

token_hex = "REPLACE_WITH_YOUR_INFLUXDB_TOKEN_HEX"  # TODO: replace with your token
token = bytes.fromhex(token_hex).decode() if token_hex != "REPLACE_WITH_YOUR_INFLUXDB_TOKEN_HEX" else "your-token-here"
creds = base64.b64encode(b"admin:admin").decode()
headers = {'Authorization': f'Basic {creds}', 'Content-Type': 'application/json'}

# First get existing datasource to get its id
req = urllib.request.Request(
    'http://localhost:3000/api/datasources/uid/afn8b91axntvkf',
    headers=headers
)
with urllib.request.urlopen(req) as r:
    existing = json.loads(r.read())
    ds_id = existing['id']
    print(f"Existing DS id={ds_id}, uid={existing['uid']}")

# Update with proper token via secureJsonData
update = {
    "id": ds_id,
    "uid": "afn8b91axntvkf",
    "name": "InfluxDB IoT",
    "type": "influxdb",
    "access": "proxy",
    "url": "http://localhost:8086",
    "isDefault": True,
    "jsonData": {
        "defaultBucket": "sensor_data",
        "organization": "iot",
        "version": "Flux"
    },
    "secureJsonData": {
        "token": token
    }
}

req = urllib.request.Request(
    f'http://localhost:3000/api/datasources/{ds_id}',
    data=json.dumps(update).encode(),
    headers=headers,
    method='PUT'
)
try:
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        print(f"Updated: {json.dumps(result.get('datasource',{}), indent=2)[:200]}")
    
    # Test query
    test_q = {
        "queries": [{
            "datasource": {"type": "influxdb", "uid": "afn8b91axntvkf"},
            "query": 'from(bucket:"sensor_data")|>range(start:-2h)|>filter(fn:(r)=>r._measurement=="stp" and r._field=="efficiency_pct")|>last()',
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
            print(f"Query OK! Values: {vals}")
        else:
            print(f"Still empty: {json.dumps(frames[0] if frames else 'no frames', indent=2)[:400]}")
except Exception as e:
    if hasattr(e, 'read'):
        print(f"Error: {e.read().decode()[:500]}")
    else:
        print(f"Error: {e}")

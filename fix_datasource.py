#!/usr/bin/env python3
import urllib.request, json, base64

token_hex = "REPLACE_WITH_YOUR_INFLUXDB_TOKEN_HEX"  # TODO: replace with your token
token = bytes.fromhex(token_hex).decode() if token_hex != "REPLACE_WITH_YOUR_INFLUXDB_TOKEN_HEX" else "your-token-here"
creds = base64.b64encode(b"admin:admin").decode()
headers = {'Authorization': f'Basic {creds}', 'Content-Type': 'application/json'}

# Delete old datasource
req = urllib.request.Request(
    'http://localhost:3000/api/datasources/uid/afn8b91axntvkf',
    headers=headers,
    method='DELETE'
)
try:
    with urllib.request.urlopen(req) as r:
        print(f"Deleted old: {r.read().decode()[:200]}")
except Exception as e:
    print(f"Delete warning: {e}")

# Create new datasource with proper InfluxDB v2 config
ds = {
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
    'http://localhost:3000/api/datasources',
    data=json.dumps(ds).encode(),
    headers=headers
)
try:
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        print(f"Created: uid={result.get('datasource',{}).get('uid')}")
except Exception as e:
    if hasattr(e, 'read'):
        print(f"Error: {e.read().decode()[:500]}")
    else:
        print(f"Error: {e}")
